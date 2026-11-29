// One line of settings per case; both programs read the same lines.
//   quality mono seed_mode  raw[19] (pot readings of the 8 controls, their 8 attenuverters; the rest unused)
//   lfos, then per LFO: dest shape mode follow speed amount
//   moves, then per move: block control raw
//   freeze_on freeze_off tap1 tap2 (block numbers, -1: never)  seed
#include <stdint.h>
#include <stdio.h>
struct LfoCase { int dest, shape, mode, follow, speed, amount; };
struct Move { int block, control, raw; };
struct Case {
  int quality, mono, seed_mode, raw[16];
  int lfos; LfoCase lfo[4];
  int moves; Move move[4];
  int freeze_on, freeze_off, tap1, tap2;
  unsigned seed;
};
static bool ReadCase(FILE* f, Case* c) {
  if (fscanf(f, "%d %d %d", &c->quality, &c->mono, &c->seed_mode) != 3) return false;
  for (int i = 0; i < 16; ++i) if (fscanf(f, "%d", &c->raw[i]) != 1) return false;
  if (fscanf(f, "%d", &c->lfos) != 1) return false;
  for (int i = 0; i < c->lfos; ++i) {
    LfoCase& l = c->lfo[i];
    if (fscanf(f, "%d %d %d %d %d %d", &l.dest, &l.shape, &l.mode, &l.follow, &l.speed, &l.amount) != 6) return false;
  }
  if (fscanf(f, "%d", &c->moves) != 1) return false;
  for (int i = 0; i < c->moves; ++i)
    if (fscanf(f, "%d %d %d", &c->move[i].block, &c->move[i].control, &c->move[i].raw) != 3) return false;
  return fscanf(f, "%d %d %d %d %u", &c->freeze_on, &c->freeze_off, &c->tap1, &c->tap2, &c->seed) == 5;
}
static const int kBlocks = 24000;               // six seconds
static const int kTap = 600;
static const unsigned kLfoSeed = 0x1111u;
// the same input for both: two tones and a little noise
static void Input(int64_t t, float rate, float* l, float* r) {
  const double s = t / static_cast<double>(rate);
  uint32_t h = static_cast<uint32_t>(t) * 2654435761u;
  h ^= h >> 13;
  const float noise = static_cast<float>(h >> 16) / 65536.0f - 0.5f;
  *l = static_cast<float>(0.45 * sin(6.283185307179586 * 220.0 * s)) + 0.1f * noise;
  *r = static_cast<float>(0.4 * sin(6.283185307179586 * 331.0 * s)) - 0.1f * noise;
}
static float Stage(float x) {             // the plugin's make-up gain and soft knee on the module's clipped output
  float y = (x < -1.0f ? -1.0f : (x > 0.999999f ? 0.999999f : x)) * (1.0f / 0.75f);
  const float a = fabsf(y);
  return a <= 0.8f ? y : copysignf(0.8f + (1.0f - 0.8f) * tanhf((a - 0.8f) / (1.0f - 0.8f)), y);
}
