#include "audio_player_wav.h"

#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "driver/i2s.h"
#include "esp_err.h"
#include "esp_log.h"

static const char *TAG = "audio_wav";

static int s_i2s_port = I2S_NUM_0;
static int s_default_rate_hz = 16000;

typedef struct {
    uint16_t audio_format;
    uint16_t num_channels;
    uint32_t sample_rate;
    uint16_t bits_per_sample;
    uint32_t data_bytes;
    long data_offset;
} wav_info_t;

static esp_err_t read_exact(FILE *fp, void *buf, size_t len)
{
    if (fread(buf, 1, len, fp) != len) {
        return ESP_FAIL;
    }
    return ESP_OK;
}

static bool fourcc_eq(const char a[4], const char b[4])
{
    return memcmp(a, b, 4) == 0;
}

static esp_err_t wav_parse(FILE *fp, wav_info_t *out)
{
    memset(out, 0, sizeof(*out));

    char riff[4];
    uint32_t riff_size = 0;
    char wave[4];

    if (read_exact(fp, riff, 4) != ESP_OK) return ESP_FAIL;
    if (read_exact(fp, &riff_size, 4) != ESP_OK) return ESP_FAIL;
    if (read_exact(fp, wave, 4) != ESP_OK) return ESP_FAIL;

    if (!fourcc_eq(riff, "RIFF") || !fourcc_eq(wave, "WAVE")) {
        return ESP_ERR_INVALID_ARG;
    }

    bool have_fmt = false;
    bool have_data = false;

    while (!have_data) {
        char chunk_id[4];
        uint32_t chunk_size = 0;
        if (fread(chunk_id, 1, 4, fp) != 4) break;
        if (read_exact(fp, &chunk_size, 4) != ESP_OK) break;

        long chunk_start = ftell(fp);

        if (fourcc_eq(chunk_id, "fmt ")) {
            uint16_t audio_format = 0;
            uint16_t num_channels = 0;
            uint32_t sample_rate = 0;
            uint32_t byte_rate = 0;
            uint16_t block_align = 0;
            uint16_t bits_per_sample = 0;
            if (chunk_size < 16) return ESP_ERR_INVALID_SIZE;
            if (read_exact(fp, &audio_format, 2) != ESP_OK) return ESP_FAIL;
            if (read_exact(fp, &num_channels, 2) != ESP_OK) return ESP_FAIL;
            if (read_exact(fp, &sample_rate, 4) != ESP_OK) return ESP_FAIL;
            if (read_exact(fp, &byte_rate, 4) != ESP_OK) return ESP_FAIL;
            if (read_exact(fp, &block_align, 2) != ESP_OK) return ESP_FAIL;
            if (read_exact(fp, &bits_per_sample, 2) != ESP_OK) return ESP_FAIL;

            out->audio_format = audio_format;
            out->num_channels = num_channels;
            out->sample_rate = sample_rate;
            out->bits_per_sample = bits_per_sample;
            have_fmt = true;
        } else if (fourcc_eq(chunk_id, "data")) {
            out->data_bytes = chunk_size;
            out->data_offset = ftell(fp);
            have_data = true;
        }

        long next = chunk_start + (long)chunk_size;
        if (fseek(fp, next, SEEK_SET) != 0) {
            return ESP_FAIL;
        }

        if (chunk_size & 1) {
            fseek(fp, 1, SEEK_CUR);
        }
    }

    if (!have_fmt || !have_data) {
        return ESP_ERR_INVALID_RESPONSE;
    }

    if (out->audio_format != 1) return ESP_ERR_NOT_SUPPORTED;
    if (out->num_channels != 1) return ESP_ERR_NOT_SUPPORTED;
    if (out->bits_per_sample != 16) return ESP_ERR_NOT_SUPPORTED;
    if (out->data_bytes == 0) return ESP_ERR_INVALID_SIZE;

    return ESP_OK;
}

esp_err_t audio_player_wav_init(int i2s_port, int default_sample_rate_hz)
{
    s_i2s_port = i2s_port;
    s_default_rate_hz = default_sample_rate_hz;
    return ESP_OK;
}

esp_err_t audio_player_wav_play_file(const char *path)
{
    if (path == NULL || path[0] == '\0') return ESP_ERR_INVALID_ARG;

    FILE *fp = fopen(path, "rb");
    if (!fp) {
        ESP_LOGE(TAG, "open failed: %s errno=%d", path, errno);
        return ESP_FAIL;
    }

    wav_info_t info;
    esp_err_t err = wav_parse(fp, &info);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "wav parse failed: %s err=0x%x", path, (unsigned)err);
        fclose(fp);
        return err;
    }

    int rate_hz = (int)info.sample_rate;
    if (rate_hz <= 0) rate_hz = s_default_rate_hz;

    i2s_set_clk(s_i2s_port, rate_hz, I2S_BITS_PER_SAMPLE_16BIT, I2S_CHANNEL_MONO);
    i2s_zero_dma_buffer(s_i2s_port);

    if (fseek(fp, info.data_offset, SEEK_SET) != 0) {
        fclose(fp);
        return ESP_FAIL;
    }

    static uint8_t buf[2048];
    uint32_t remaining = info.data_bytes;
    while (remaining > 0) {
        size_t to_read = remaining > sizeof(buf) ? sizeof(buf) : remaining;
        size_t rd = fread(buf, 1, to_read, fp);
        if (rd == 0) break;
        remaining -= (uint32_t)rd;

        size_t written = 0;
        err = i2s_write(s_i2s_port, buf, rd, &written, portMAX_DELAY);
        if (err != ESP_OK) {
            ESP_LOGE(TAG, "i2s_write failed err=0x%x", (unsigned)err);
            fclose(fp);
            return err;
        }
    }

    i2s_set_clk(s_i2s_port, s_default_rate_hz, I2S_BITS_PER_SAMPLE_16BIT, I2S_CHANNEL_MONO);
    fclose(fp);
    return ESP_OK;
}

