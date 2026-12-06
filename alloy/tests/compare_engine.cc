// Alloy's engine (../src/alloy_engine.cc) playing random sessions: every parameter and model, notes, pedal,
// pitch bend, PLAY and HOLD, All Notes/Sound Off, LFOs on every destination, a saved state loaded back, song
// positions, uneven block sizes. Every call it makes on its voice is written out, with what went in and came out,
// for compare_module.cc to replay through the module's original code.  Usage: engine [sessions]
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string>
#include "elements/dsp/part.h"
#include "compare_common.h"

static void Put(int32_t v) { fwrite(&v, sizeof v, 1, stdout); }

namespace elements {
// The engine's voice, telling what is done to it.
class RecordedPart : public Part {
 public:
  void Init(uint16_t* reverb_buffer) {
    Put(EV_INIT);
    Part::Init(reverb_buffer);
  }
  void set_easter_egg(bool on) {
    Put(EV_EASTER_EGG); Put(on);
    Part::set_easter_egg(on);
  }
  void set_resonator_model(ResonatorModel model) {
    Put(EV_MODEL); Put(model);
    Part::set_resonator_model(model);
  }
  void Process(const PerformanceState& state, const float* blow_in, const float* strike_in, float* main, float* aux,
               size_t size) {
    Put(EV_PROCESS); Put(static_cast<int32_t>(size));
    fwrite(&state, sizeof state, 1, stdout);
    fwrite(mutable_patch(), sizeof(Patch), 1, stdout);
    fwrite(blow_in, sizeof(float), size, stdout);
    fwrite(strike_in, sizeof(float), size, stdout);
    Part::Process(state, blow_in, strike_in, main, aux, size);
    fwrite(main, sizeof(float), size, stdout);
    fwrite(aux, sizeof(float), size, stdout);
  }
};
}  // namespace elements

#define Part RecordedPart
#include "alloy_engine.cc"
#undef Part

static uint32_t g_rand = 1;
static uint32_t Rand() { g_rand = g_rand * 1103515245u + 12345u; return g_rand >> 8; }
static float Uniform(float lo, float hi) { return lo + (hi - lo) * (Rand() % 100001) / 100000.0f; }

static void RandomParam(std::string* key, std::string* val) {
  char buf[64];
  const int pick = Rand() % 6;
  if (pick == 0 || pick == 1) {
    const KnobSpec& k = kKnobs[Rand() % K_LAST];
    *key = k.key;
    snprintf(buf, sizeof buf, "%g", Uniform(k.min, k.max));
  } else if (pick == 2) {
    const bool model = Rand() % 2;
    *key = model ? "model" : "newnote";
    snprintf(buf, sizeof buf, "%d", static_cast<int>(Rand() % (model ? kNumModels : 2)));
  } else if (pick == 3 && Rand() % 3 == 0) {
    *key = Rand() % 2 ? "play" : "hold";
    snprintf(buf, sizeof buf, "%d", static_cast<int>(Rand() % 2));
  } else {
    static const char* const fields[] = { "dest", "shape", "mode", "follow", "speed", "amount" };
    static const int counts[] = { DEST_LAST, SHAPE_LAST, MODE_LAST, 2, 0, 0 };
    const int f = Rand() % 6;
    snprintf(buf, sizeof buf, "lfo%d_%s", static_cast<int>(Rand() % kNumLfos) + 1, fields[f]);
    *key = buf;
    if (counts[f]) snprintf(buf, sizeof buf, "%d", static_cast<int>(Rand() % counts[f]));
    else snprintf(buf, sizeof buf, "%g", Uniform(0, 100));
  }
  *val = buf;
}

int main(int argc, char** argv) {
  const int sessions = argc > 1 ? atoi(argv[1]) : 16;
  for (int s = 0; s < sessions; ++s) {
    g_rand = 7919u * (s + 1);
    const int32_t seed = 1 + Rand();
    Put(EV_CASE); Put(seed);
    stmlib::Random::Seed(seed);
    void* e = Create(NULL);
    char model[8];
    snprintf(model, sizeof model, "%d", s % kNumModels);   // every model, then random changes
    SetParam(e, "model", model);
    const double bpm = 80.0 + Rand() % 100;
    double ppq = 0.0;
    static char st[8192];
    for (int block = 0; block < 2500; ++block) {
      const int frames = 1 + Rand() % 128;
      if (Rand() % 6 == 0) {
        std::string k, v;
        RandomParam(&k, &v);
        SetParam(e, k.c_str(), v.c_str());
      }
      if (Rand() % 6 == 0) {
        uint8_t msg[3];
        const int kind = Rand() % 20;
        if (kind < 10) { msg[0] = 0x90; msg[1] = 30 + Rand() % 60; msg[2] = 1 + Rand() % 127; }
        else if (kind < 16) { msg[0] = 0x80; msg[1] = 30 + Rand() % 60; msg[2] = 0; }
        else if (kind < 18) { msg[0] = 0xE0; msg[1] = Rand() % 128; msg[2] = Rand() % 128; }
        else if (kind < 19) { msg[0] = 0xB0; msg[1] = 64; msg[2] = Rand() % 2 ? 127 : 0; }
        else { msg[0] = 0xB0; msg[1] = Rand() % 2 ? 123 : 120; msg[2] = 0; }
        Midi(e, msg, 3);
      }
      if (block == 1200) { GetParam(e, "state", st, sizeof st); SetParam(e, "state", st); }
      const int playing = (block / 400) % 2;
      SongPos(e, playing ? ppq : -1.0, bpm, playing, frames);
      ppq += frames * bpm / 60.0 / 44100.0;
      int16_t out[256];
      Render(e, out, frames);
    }
    Destroy(e);
  }
}
