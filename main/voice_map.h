#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"

typedef struct {
    uint16_t id;
    char path[96];
    char text[96];
} voice_map_entry_t;

typedef struct {
    voice_map_entry_t *entries;
    int count;
    int capacity;
} voice_map_t;

esp_err_t voice_map_init(voice_map_t *map, int capacity);
void voice_map_deinit(voice_map_t *map);
esp_err_t voice_map_load_csv(voice_map_t *map, const char *csv_path);
esp_err_t voice_map_load_defaults(voice_map_t *map);
const voice_map_entry_t *voice_map_find(const voice_map_t *map, uint16_t id);
