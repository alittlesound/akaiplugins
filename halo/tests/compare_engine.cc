// Halo's engine (../src/halo_engine.cc) playing random cases: notes, pitch bends, knob moves and LFOs. Every
// block it gives the resonator is written out with what came back, for compare_module.cc to play through the
// module's original code.  Usage: engine [cases]
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <vector>
#include "rings/dsp/part.h"
#include "compare_common.h"

static std::vector<Record> g_recs;

// Called right after each part.Process() in the engine.
static void Record_(const rings::PerformanceState& ps, const rings::Patch& patch, const float*, const float* out,
                    const float* aux, size_t n) {
  Record r;
  r.strum = ps.strum; r.internal_exciter = ps.internal_exciter; r.internal_strum = ps.internal_strum;
  r.internal_note = ps.internal_note; r.chord = ps.chord;
  r.tonic = ps.tonic; r.note = ps.note; r.fm = ps.fm;
  r.structure = patch.structure; r.brightness = patch.brightness; r.damping = patch.damping;
  r.position = patch.position;
  for (size_t i = 0; i < n; ++i) { r.out[i] = out[i]; r.aux[i] = aux[i]; }
  g_recs.push_back(r);
}

#include "lfo.h"
#define Process(...) Process(__VA_ARGS__); Record_(__VA_ARGS__)
#include "halo_engine.cc"
#undef Process

static uint32_t g_rand = 1;
static uint32_t Rand() { g_rand = g_rand * 1103515245u + 12345u; return g_rand >> 8; }
static float Uniform(float lo, float hi) { return lo + (hi - lo) * (Rand() % 100001) / 100000.0f; }

static void Set(Halo* h, const char* key, float v) { char s[32]; snprintf(s, sizeof s, "%g", v); SetOne(h, key, s); }

int main(int argc, char** argv) {
  const int cases = argc > 1 ? atoi(argv[1]) : 36;
  const int kBlocks = 8000;                            // 4 s
  for (int c = 0; c < cases; ++c) {
    g_rand = 7919u * (c + 1);
    Halo* h = static_cast<Halo*>(Create(NULL));
    CaseHeader head;
    head.model = c % kNumModels;
    head.polyphony = kVoiceCounts[(c / kNumModels) % kNumVoiceOptions];
    head.seed = 1 + Rand();
    head.blocks = 0;
    Set(h, "model", head.model);
    Set(h, "voices", (c / kNumModels) % kNumVoiceOptions);
    // Knobs anywhere, but strike at its original strength (100, full velocity or no velocity response) and the
    // pitch inside the range the module's inputs cover.
    Set(h, "frequency", static_cast<int>(Rand() % 25) - 12);
    for (int k = K_STRUCTURE; k <= K_POSITION; ++k) Set(h, kKnobs[k].key, Uniform(0, 100));
    Set(h, "att_frequency", Uniform(-70, 70));
    for (int k = K_ATT_STRUCTURE; k <= K_ATT_POSITION; ++k) Set(h, kKnobs[k].key, Uniform(-100, 100));
    Set(h, "fine", Uniform(-100, 100));
    const bool velocity = Rand() % 2;
    Set(h, "velocity", velocity ? Uniform(1, 100) : 0);
    Set(h, "strike", 100);
    const int lfos = Rand() % 5;
    for (int i = 0; i < lfos; ++i) {
      char k[32];
      static const char* const fields[] = { "dest", "shape", "mode", "follow" };
      const int counts[] = { DEST_LAST - 1, SHAPE_LAST, MODE_LAST, 2 };
      for (int f = 0; f < 4; ++f) {
        snprintf(k, sizeof k, "lfo%d_%s", i + 1, fields[f]);
        Set(h, k, (Rand() % counts[f]) + (f == 0));
      }
      snprintf(k, sizeof k, "lfo%d_speed", i + 1); Set(h, k, Uniform(0, 100));
      snprintf(k, sizeof k, "lfo%d_amount", i + 1); Set(h, k, Uniform(10, 100));
    }
    SnapKnobs(h);
    h->playing = Rand() % 2;
    h->song_beats = h->playing ? 0.0 : -1.0;
    h->bpm = 80.0f + Rand() % 100;
    stmlib::Random::Seed(head.seed);
    g_recs.clear();
    int next_note = 10 + Rand() % 200;
    for (int b = 0; b < kBlocks; ++b) {
      if (b == next_note) {
        const uint8_t on[3] = { 0x90, static_cast<uint8_t>(36 + Rand() % 49),
                                static_cast<uint8_t>(velocity ? 127 : 1 + Rand() % 127) };
        Midi(h, on, 3);
        next_note += 25 + Rand() % (Rand() % 4 ? 400 : 3000);   // the module lets a strike through every 10 ms
      }
      if (Rand() % 300 == 0) {
        const int v = Rand() % 16384;
        const uint8_t bend[3] = { 0xE0, static_cast<uint8_t>(v & 127), static_cast<uint8_t>(v >> 7) };
        Midi(h, bend, 3);
      }
      if (Rand() % 200 == 0) {
        const int k = K_STRUCTURE + Rand() % 4;
        Set(h, kKnobs[k].key, Uniform(0, 100));
      }
      RenderBlock(h);
    }
    head.blocks = static_cast<int32_t>(g_recs.size());
    fwrite(&head, sizeof head, 1, stdout);
    if (!g_recs.empty()) fwrite(g_recs.data(), sizeof(Record), g_recs.size(), stdout);
    Destroy(h);
  }
}
