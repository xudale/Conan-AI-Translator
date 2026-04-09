#include "voice_map.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "esp_log.h"

static const char *TAG = "voice_map";

static void str_trim_inplace(char *s)
{
    if (s == NULL) return;
    size_t len = strlen(s);
    while (len > 0 && (s[len - 1] == '\r' || s[len - 1] == '\n' || s[len - 1] == ' ' || s[len - 1] == '\t')) {
        s[len - 1] = '\0';
        len--;
    }
    size_t start = 0;
    while (s[start] == ' ' || s[start] == '\t') start++;
    if (start > 0) memmove(s, s + start, strlen(s + start) + 1);
}

static bool csv_split3(char *line, char **a, char **b, char **c)
{
    *a = NULL;
    *b = NULL;
    *c = NULL;

    char *p1 = strchr(line, ',');
    if (!p1) return false;
    *p1 = '\0';
    char *p2 = strchr(p1 + 1, ',');
    if (!p2) return false;
    *p2 = '\0';

    *a = line;
    *b = p1 + 1;
    *c = p2 + 1;
    return true;
}

esp_err_t voice_map_init(voice_map_t *map, int capacity)
{
    if (!map || capacity <= 0) return ESP_ERR_INVALID_ARG;
    memset(map, 0, sizeof(*map));
    map->entries = (voice_map_entry_t *)calloc((size_t)capacity, sizeof(voice_map_entry_t));
    if (!map->entries) return ESP_ERR_NO_MEM;
    map->capacity = capacity;
    map->count = 0;
    return ESP_OK;
}

void voice_map_deinit(voice_map_t *map)
{
    if (!map) return;
    free(map->entries);
    memset(map, 0, sizeof(*map));
}

static esp_err_t voice_map_add(voice_map_t *map, uint16_t id, const char *path, const char *text)
{
    if (map->count >= map->capacity) return ESP_ERR_NO_MEM;
    voice_map_entry_t *e = &map->entries[map->count++];
    e->id = id;
    if (path) {
        strncpy(e->path, path, sizeof(e->path) - 1);
        e->path[sizeof(e->path) - 1] = '\0';
    }
    if (text) {
        strncpy(e->text, text, sizeof(e->text) - 1);
        e->text[sizeof(e->text) - 1] = '\0';
    }
    return ESP_OK;
}

esp_err_t voice_map_load_csv(voice_map_t *map, const char *csv_path)
{
    if (!map || !csv_path) return ESP_ERR_INVALID_ARG;

    FILE *fp = fopen(csv_path, "rb");
    if (!fp) {
        ESP_LOGW(TAG, "csv missing: %s errno=%d", csv_path, errno);
        return ESP_ERR_NOT_FOUND;
    }

    map->count = 0;
    char line[256];
    while (fgets(line, sizeof(line), fp)) {
        str_trim_inplace(line);
        if (line[0] == '\0') continue;
        if (line[0] == '#') continue;

        char *a = NULL;
        char *b = NULL;
        char *c = NULL;
        if (!csv_split3(line, &a, &b, &c)) continue;
        str_trim_inplace(a);
        str_trim_inplace(b);
        str_trim_inplace(c);

        long id_long = strtol(a, NULL, 10);
        if (id_long <= 0 || id_long > 65535) continue;
        esp_err_t err = voice_map_add(map, (uint16_t)id_long, b, c);
        if (err != ESP_OK) {
            fclose(fp);
            return err;
        }
    }

    fclose(fp);
    ESP_LOGI(TAG, "loaded %d entries", map->count);
    return map->count > 0 ? ESP_OK : ESP_ERR_INVALID_SIZE;
}

const voice_map_entry_t *voice_map_find(const voice_map_t *map, uint16_t id)
{
    if (!map) return NULL;
    for (int i = 0; i < map->count; i++) {
        if (map->entries[i].id == id) return &map->entries[i];
    }
    return NULL;
}

esp_err_t voice_map_load_defaults(voice_map_t *map)
{
    if (!map) return ESP_ERR_INVALID_ARG;
    map->count = 0;
    ESP_LOGW(TAG, "using built-in defaults");
    esp_err_t err = voice_map_add(map, 1, "/spiffs/std_01.wav", "各位评委好");
    if (err != ESP_OK) return err;
    err = voice_map_add(map, 2, "/spiffs/std_02.wav", "我是李朋程");
    if (err != ESP_OK) return err;
    return ESP_OK;
}
