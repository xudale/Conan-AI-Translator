#pragma once

#include "esp_err.h"

esp_err_t audio_player_wav_init(int i2s_port, int default_sample_rate_hz);
esp_err_t audio_player_wav_play_file(const char *path);

