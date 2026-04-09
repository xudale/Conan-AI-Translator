#include "asr_mock.h"

#include "sdkconfig.h"

int asr_engine_init(asr_engine_t *engine)
{
    (void)engine;
    return 0;
}

int asr_engine_infer(asr_engine_t *engine, const int16_t *pcm, int samples, int *out_id, float *out_conf)
{
    (void)engine;
    (void)pcm;
    (void)samples;

    if (out_id) *out_id = CONFIG_BUTTERFLY_MOCK_FIXED_ID;
    if (out_conf) *out_conf = ((float)CONFIG_BUTTERFLY_MOCK_FIXED_CONF) / 100.0f;
    return 0;
}

