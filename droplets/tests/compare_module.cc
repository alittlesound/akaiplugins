// The module's own sound code and its own knob handling, unchanged, driven as beads.cc drives them.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <new>
#include <algorithm>
#include "beads/dsp/processor.h"
#include "stmlib/dsp/hysteresis_filter.h"
#include "stmlib/dsp/units.h"
#include "stmlib/utils/gate_flags.h"
#include "stmlib/utils/random.h"
#include "stmlib/dsp/dsp.h"
#include "lfo.h"
#include "compare_common.h"
#define private public
#include "pot_channel.h"          // the module's PotChannel class, cut from its cv_reader.h by compare.py
#undef private
using namespace beads;

static uint8_t bank[3][256 * 1024];
static uint16_t reverb_buffer[32768];

int main() {
  Case c;
  while (ReadCase(stdin, &c)) {
    memset(bank, 0, sizeof bank);
    memset(reverb_buffer, 0, sizeof reverb_buffer);
    void* mem = calloc(1, sizeof(Processor));
    Processor* processor = new (mem) Processor;
    uint8_t* buffers[3] = { bank[0], bank[1], bank[2] };
    const Processor::Media media = Processor::Media(3 - c.quality);
    processor->Init(buffers, reverb_buffer);
    processor->Configure(media, c.mono != 0);
    const int n = int(processor->sample_rate()) / 4000;
    const float rate = processor->sample_rate();

    // control order here: density time pitch size shape feedback drywet reverb, then the attenuverters
    PotChannel pot[16];
    for (int i = 0; i < 16; ++i) {
      const PotChannel::Law law = i >= 8 ? PotChannel::LAW_ATTENUVERTER
          : (i == 2 ? PotChannel::LAW_DETUNE : PotChannel::LAW_NORMAL);
      pot[i].Init(law, 1.0f, i == 1 ? 0.001f : 0.0f);
      pot[i].Process(uint16_t(c.raw[i]));
      pot[i].lp_coefficient_ = 0.05f;
    }
    // control inputs, with the smoothing and ranges set up in cv_reader.cc
    const float coef[8] = { 1.0f, 0.5f, 1.0f, 0.5f, 0.5f, 0.1f, 0.1f, 0.1f };
    const float range[8] = { 1.0f, 1.6f, 60.0f, 1.6f, 1.6f, 1.0f, 1.0f, 1.0f };
    float cv_lp[8] = { 0 };
    droplets::Lfo lfo[4];
    for (int i = 0; i < c.lfos; ++i) {
      lfo[i].Init(kLfoSeed * (i + 1));
      lfo[i].dest = c.lfo[i].dest; lfo[i].shape = c.lfo[i].shape; lfo[i].mode = c.lfo[i].mode;
      lfo[i].follow = c.lfo[i].follow; lfo[i].speed = c.lfo[i].speed; lfo[i].amount = c.lfo[i].amount;
    }
    stmlib::Random::Seed(c.seed);
    bool locked = c.seed_mode == 0, freeze_button = false;
    int tap_left = 0;
    bool seed_events[10][12] = { { 0 } };
    int at = 0;
    stmlib::GateFlags previous_seed = stmlib::GATE_FLAG_LOW;
    int64_t t = 0;
    for (int b = 0; b < kBlocks; ++b) {
      for (int i = 0; i < c.moves; ++i) if (c.move[i].block == b) c.raw[c.move[i].control] = c.move[i].raw;
      if (b == c.freeze_on) freeze_button = true;
      if (b == c.freeze_off) freeze_button = false;
      if (b == c.tap1 || b == c.tap2) { locked = false; tap_left = kTap; }
      for (int i = 0; i < 16; ++i) pot[i].Process(uint16_t(c.raw[i]));

      float sum[12] = { 0 }, seed_sum[12] = { 0 };
      bool patched[12] = { 0 };
      for (int i = 0; i < c.lfos; ++i) {
        patched[lfo[i].dest] = true;
        if (lfo[i].dest == droplets::DEST_SEED) {
          for (int j = 0; j < n; ++j) { lfo[i].Step(1.0f / rate, 440.0f * powf(2.0f, (60.0f - 69.0f) / 12.0f), 120.0f, -1.0); seed_sum[j] += lfo[i].value * lfo[i].amount * 0.01f; }
        } else {
          lfo[i].Step(1.0f / 4000, 440.0f * powf(2.0f, (60.0f - 69.0f) / 12.0f), 120.0f, -1.0); sum[lfo[i].dest] += lfo[i].value * lfo[i].amount * 0.01f;
        }
      }
      float cv[8];
      for (int k = 0; k < 8; ++k) {
        const float in = std::max(-1.0f, std::min(1.0f, sum[1 + k])) * range[k];
        cv_lp[k] += coef[k] * (in - cv_lp[k]);
        cv[k] = patched[1 + k] ? cv_lp[k] : 0.0f;
      }

      Parameters p;
      RandomizedParameter* q[4] = { &p.time, &p.pitch, &p.size, &p.shape };
      const int knob[4] = { 1, 2, 3, 4 };
      for (int i = 0; i < 4; ++i) {
        const int k = knob[i];
        q[i]->base = pot[k].value();
        float a = pot[8 + k].value(); CONSTRAIN(a, -1.0f, 1.0f);
        q[i]->attenuverter = a; q[i]->cv = cv[k]; q[i]->has_cv = patched[1 + k];
      }
      p.monophonic_mode = false;
      ModulatedParameter d;
      float da = pot[8].value(); CONSTRAIN(da, -1.0f, 1.0f);
      d.base = pot[0].value(); d.cv = cv[0] * da;
      float mix[3];
      for (int i = 0; i < 3; ++i) {
        float a = pot[13 + i].value(); CONSTRAIN(a, -1.0f, 1.0f);
        mix[i] = pot[5 + i].value() * 1.005f + cv[5 + i] * a;
        CONSTRAIN(mix[i], 0.0f, 1.0f);
      }
      Processor::MixParameters m = { mix[0], mix[1], mix[2], false };

      bool freeze[12];
      for (int i = 0; i < n; ++i) freeze[i] = freeze_button || sum[droplets::DEST_FREEZE] > 0.0f;
      stmlib::GateFlags seed[12];
      stmlib::GateFlags* seed_input = NULL;
      if (patched[droplets::DEST_SEED]) {
        for (int i = 0; i < n; ++i) {
          const bool delayed = seed_events[at][i];          // ten blocks old
          seed_events[at][i] = seed_sum[i] > 0.0f;
          previous_seed = seed[i] = stmlib::ExtractGateFlags(previous_seed, delayed);
        }
        at = (at + 1) % 10;
        seed_input = seed;
      } else {
        previous_seed = stmlib::GATE_FLAG_LOW;
      }
      SeedButtonState button = locked ? SEED_BUTTON_STATE_LOCKED : SEED_BUTTON_STATE_OFF;
      if (tap_left > 0) { button = SEED_BUTTON_STATE_ON; --tap_left; }

      FloatFrame in[12], out[12];
      for (int i = 0; i < n; ++i, ++t) Input(t, rate, &in[i].l, &in[i].r);
      processor->Process(button, seed_input, freeze, d, p, m, in, out, n);
      float s[24];
      for (int i = 0; i < n; ++i) { s[2 * i] = Stage(out[i].l); s[2 * i + 1] = Stage(out[i].r); }
      fwrite(s, sizeof(float), 2 * n, stdout);
    }
    free(mem);
  }
}
