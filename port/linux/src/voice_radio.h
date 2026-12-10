/* Short radio cues, generated locally; never encoded into microphone packets. */
#ifndef VOICE_RADIO_H
#define VOICE_RADIO_H
#include <stdint.h>
#include <math.h>
#define VOICE_RADIO_RATE 48000
#define VOICE_RADIO_START_SAMPLES 2400
#define VOICE_RADIO_END_SAMPLES 4320
#define VOICE_RADIO_IDLE_MS 250
struct voice_radio {
    int transmitting, start_remaining, end_remaining;
    uint32_t random;
    float previous_noise;
};
static inline void voice_radio_set(struct voice_radio *radio, int transmitting)
{
    transmitting = !!transmitting;
    if (radio->transmitting == transmitting) return;
    radio->transmitting = transmitting;
    radio->start_remaining = transmitting ? VOICE_RADIO_START_SAMPLES : 0;
    radio->end_remaining = transmitting ? 0 : VOICE_RADIO_END_SAMPLES;
}
static inline float voice_radio_fade(int position, int remaining)
{
    float fade = position / 240.0f, tail = remaining / 240.0f;
    if (fade > tail) fade = tail;
    return fade > 1.0f ? 1.0f : fade;
}
static inline float voice_radio_sample(struct voice_radio *radio)
{
    if (radio->start_remaining) {
        int position = VOICE_RADIO_START_SAMPLES - radio->start_remaining;
        float fade = voice_radio_fade(position, radio->start_remaining);
        radio->start_remaining--;
        return .06f * fade * sinf(6.28318530718f * 1450.0f * position / VOICE_RADIO_RATE);
    }
    if (radio->end_remaining) {
        int position = VOICE_RADIO_END_SAMPLES - radio->end_remaining;
        float fade = voice_radio_fade(position, radio->end_remaining);
        float noise, high;
        uint32_t x = radio->random ? radio->random : UINT32_C(0x6d2b79f5);
        x ^= x << 13; x ^= x >> 17; x ^= x << 5; radio->random = x;
        noise = (float)(x >> 8) / 8388607.5f - 1.0f;
        high = noise - .85f * radio->previous_noise; radio->previous_noise = noise;
        radio->end_remaining--;
        return .035f * fade * high;
    }
    return 0.0f;
}
#endif
