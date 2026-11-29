// The plugin's engine, block by block, at the DSP's own sample rate (without the sample-rate conversion).
#include <math.h>
#include <stdio.h>
#include "../src/droplets_engine.cc"
#include "stmlib/utils/random.h"
#include "compare_common.h"

// the knob setting whose reading is exactly the pot value raw / 65536
static float KnobFor(int control, int raw) {
  const float want = raw / 65536.0f;
  float knob = control >= 8 ? (want - 0.5f) * 200.0f : want / kPotMax * 100.0f;
  for (int i = 0; i < 64; ++i) {
    const float got = control >= 8 ? 0.5f + knob * 0.005f : Pot(knob);
    if (got == want) return knob;
    knob = nextafterf(knob, got < want ? 1000.0f : -1000.0f);
  }
  return knob;
}

int main() {
  Case c;
  while (ReadCase(stdin, &c)) {
    Droplets* d = static_cast<Droplets*>(Create(NULL));
    d->quality = c.quality;
    d->mono = c.mono;
    d->seed_mode = c.seed_mode;
    static const int kOrder[16] = { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15 };
    for (int i = 0; i < 16; ++i) d->knob[kOrder[i]] = KnobFor(i, c.raw[i]);
    SnapKnobs(d);
    d->time_pot = d->lp[K_TIME] > 0.001f ? d->lp[K_TIME] - 0.001f : 0.0f;     // as if turned up from zero
    for (int i = 0; i < kNumLfos; ++i) d->lfo[i].Init(kLfoSeed * (i + 1));
    for (int i = 0; i < c.lfos; ++i) {
      Lfo& l = d->lfo[i];
      l.dest = c.lfo[i].dest; l.shape = c.lfo[i].shape; l.mode = c.lfo[i].mode;
      l.follow = c.lfo[i].follow; l.speed = c.lfo[i].speed; l.amount = c.lfo[i].amount;
    }
    Configure(d);
    d->fade_left = 0;
    stmlib::Random::Seed(c.seed);
    const float rate = kRate[c.quality];
    const int n = static_cast<int>(rate) / kControlRate;
    int64_t t = 0;
    for (int b = 0; b < kBlocks; ++b) {
      for (int i = 0; i < c.moves; ++i) if (c.move[i].block == b) d->knob[c.move[i].control] = KnobFor(c.move[i].control, c.move[i].raw);
      if (b == c.freeze_on) SetParam(d, "freeze", "1");
      if (b == c.freeze_off) SetParam(d, "freeze", "0");
      if (b == c.tap1 || b == c.tap2) SetParam(d, "seed", "1");
      float l[12], r[12];
      for (int i = 0; i < n; ++i, ++t) Input(t, rate, &l[i], &r[i]);
      rs_t* out = &d->rs_out[c.quality];
      out->len = 0; out->pos = 0;
      RunBlock(d, l, r, n);
      float s[24];
      for (int i = 0; i < n; ++i) { s[2 * i] = out->buf[0][i]; s[2 * i + 1] = out->buf[1][i]; }
      fwrite(s, sizeof(float), 2 * n, stdout);
    }
    Destroy(d);
  }
}
