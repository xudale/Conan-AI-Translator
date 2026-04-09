#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "driver/i2s.h"
#include "esp_err.h"
#include "esp_heap_caps.h"
#include "esp_log.h"

#include "sdkconfig.h"

#include "audio_player_wav.h"
#include "asr_mock.h"
#include "spiffs_storage.h"
#include "voice_map.h"

static const char *TAG = "butterfly";

typedef enum {
    APP_LISTENING = 0,
    APP_PROCESSING = 1,
    APP_PLAYING = 2,
} app_state_t;

static int frame_samples(void)
{
    return (CONFIG_BUTTERFLY_SAMPLE_RATE_HZ * CONFIG_BUTTERFLY_FRAME_MS) / 1000;
}

static int ms_to_frames(int ms)
{
    if (CONFIG_BUTTERFLY_FRAME_MS <= 0) return 0;
    int f = ms / CONFIG_BUTTERFLY_FRAME_MS;
    return f <= 0 ? 1 : f;
}

static int ms_to_samples(int ms)
{
    return (CONFIG_BUTTERFLY_SAMPLE_RATE_HZ * ms) / 1000;
}

static uint32_t vad_energy_abs_mean(const int16_t *pcm, int samples)
{
    uint64_t sum = 0;
    for (int i = 0; i < samples; i++) {
        int32_t v = pcm[i];
        sum += (uint32_t)(v < 0 ? -v : v);
    }
    return (uint32_t)(sum / (uint32_t)samples);
}

static esp_err_t i2s_init_default(void)
{
    i2s_config_t i2s_config = {
        .mode = I2S_MODE_MASTER | I2S_MODE_RX | I2S_MODE_TX,
        .sample_rate = CONFIG_BUTTERFLY_SAMPLE_RATE_HZ,
        .bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT,
        .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,
        .communication_format = I2S_COMM_FORMAT_I2S_MSB,
        .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
        .dma_buf_count = 8,
        .dma_buf_len = 320,
        .use_apll = false,
        .tx_desc_auto_clear = true,
        .fixed_mclk = 0,
    };

    i2s_pin_config_t pin_config = {
        .bck_io_num = CONFIG_BUTTERFLY_I2S_BCK_PIN,
        .ws_io_num = CONFIG_BUTTERFLY_I2S_WS_PIN,
        .data_out_num = CONFIG_BUTTERFLY_I2S_DOUT_PIN,
        .data_in_num = CONFIG_BUTTERFLY_I2S_DIN_PIN,
        .mck_io_num = I2S_PIN_NO_CHANGE,
    };

    esp_err_t err = i2s_driver_install(I2S_NUM_0, &i2s_config, 0, NULL);
    if (err != ESP_OK) return err;
    err = i2s_set_pin(I2S_NUM_0, &pin_config);
    if (err != ESP_OK) return err;
    err = i2s_set_clk(I2S_NUM_0, CONFIG_BUTTERFLY_SAMPLE_RATE_HZ, I2S_BITS_PER_SAMPLE_16BIT, I2S_CHANNEL_MONO);
    if (err != ESP_OK) return err;
    return ESP_OK;
}

void app_main(void)
{
    ESP_LOGI(TAG, "boot");

    ESP_ERROR_CHECK(spiffs_storage_init());
    ESP_ERROR_CHECK(i2s_init_default());
    ESP_ERROR_CHECK(audio_player_wav_init(I2S_NUM_0, CONFIG_BUTTERFLY_SAMPLE_RATE_HZ));

    voice_map_t map;
    ESP_ERROR_CHECK(voice_map_init(&map, CONFIG_BUTTERFLY_VOICE_MAP_MAX_ENTRIES));
    esp_err_t map_err = voice_map_load_csv(&map, "/spiffs/voice_map.csv");
    if (map_err != ESP_OK) {
        ESP_ERROR_CHECK(voice_map_load_defaults(&map));
    }

    asr_engine_t asr;
    ESP_ERROR_CHECK(asr_engine_init(&asr) == 0 ? ESP_OK : ESP_FAIL);

    const int fs = frame_samples();
    const int silence_frames_needed = ms_to_frames(CONFIG_BUTTERFLY_VAD_SILENCE_MS);
    const int min_samples = ms_to_samples(CONFIG_BUTTERFLY_MIN_UTTER_MS);
    const int max_samples = ms_to_samples(CONFIG_BUTTERFLY_UTTER_MAX_MS);

    int16_t *utter = (int16_t *)heap_caps_malloc((size_t)max_samples * sizeof(int16_t), MALLOC_CAP_8BIT);
    if (!utter) {
        ESP_LOGE(TAG, "no mem for utter buffer");
        abort();
    }

    int utter_samples = 0;
    int silent_frames = 0;
    bool in_speech = false;
    app_state_t state = APP_LISTENING;

    int16_t *frame = (int16_t *)heap_caps_malloc((size_t)fs * sizeof(int16_t), MALLOC_CAP_8BIT);
    if (!frame) {
        ESP_LOGE(TAG, "no mem for frame");
        abort();
    }

    while (true) {
        if (state == APP_LISTENING) {
            size_t bytes_read = 0;
            esp_err_t err = i2s_read(I2S_NUM_0, frame, (size_t)fs * sizeof(int16_t), &bytes_read, portMAX_DELAY);
            if (err != ESP_OK || bytes_read == 0) {
                vTaskDelay(pdMS_TO_TICKS(10));
                continue;
            }

            int got_samples = (int)(bytes_read / sizeof(int16_t));
            uint32_t e = vad_energy_abs_mean(frame, got_samples);
            bool speech = e >= (uint32_t)CONFIG_BUTTERFLY_VAD_THRESHOLD;

            if (!in_speech) {
                if (speech) {
                    in_speech = true;
                    utter_samples = 0;
                    silent_frames = 0;
                }
            }

            if (in_speech) {
                if (utter_samples + got_samples <= max_samples) {
                    memcpy(&utter[utter_samples], frame, (size_t)got_samples * sizeof(int16_t));
                    utter_samples += got_samples;
                }

                if (speech) {
                    silent_frames = 0;
                } else {
                    silent_frames++;
                    if (silent_frames >= silence_frames_needed) {
                        in_speech = false;
                        if (utter_samples >= min_samples) {
                            state = APP_PROCESSING;
                        } else {
                            utter_samples = 0;
                        }
                    }
                }
            }
        }

        if (state == APP_PROCESSING) {
            int id = 0;
            float conf = 0.0f;
            int rc = asr_engine_infer(&asr, utter, utter_samples, &id, &conf);
            utter_samples = 0;

            if (rc != 0 || id <= 0) {
                state = APP_LISTENING;
                continue;
            }

            const voice_map_entry_t *entry = voice_map_find(&map, (uint16_t)id);
            if (!entry) {
                ESP_LOGW(TAG, "no mapping for id=%d conf=%.2f", id, (double)conf);
                state = APP_LISTENING;
                continue;
            }

            ESP_LOGI(TAG, "id=%d conf=%.2f path=%s", id, (double)conf, entry->path);
            state = APP_PLAYING;

            esp_err_t play_err = audio_player_wav_play_file(entry->path);
            if (play_err != ESP_OK) {
                ESP_LOGE(TAG, "play failed err=0x%x", (unsigned)play_err);
            }
            state = APP_LISTENING;
        }

        if (state == APP_PLAYING) {
            vTaskDelay(pdMS_TO_TICKS(10));
        }
    }
}
