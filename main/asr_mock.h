#pragma once

#include <stdint.h>

typedef struct {
    int dummy;
} asr_engine_t;

int asr_engine_init(asr_engine_t *engine);
int asr_engine_infer(asr_engine_t *engine, const int16_t *pcm, int samples, int *out_id, float *out_conf);

