// Mist's engine (../src/mist_engine.cc) playing random sessions: an input of tones, noise and silence, random
// changes to every knob, mode, quality, FREEZE, TRIG and LFO, song positions, uneven block sizes. Every call it makes
// on its granular processor is written out, with the audio in and out, for compare_module.cc to replay through the
// module's original code.  Usage: engine [sessions]
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string>
#include "clouds/dsp/granular_processor.h"
#include "compare_common.h"

static void Put(int32_t v) { fwrite(&v, sizeof v, 1, stdout); }

namespace clouds {
// The engine's processor, telling what is done to it.
class RecordedProcessor : public GranularProcessor {
 public:
  void Init(void* a, size_t a_size, void* b, size_t b_size) {
    Put(EV_INIT);
    GranularProcessor::Init(a, a_size, b, b_size);
  }
  void Prepare() {
    Put(EV_PREPARE);
    GranularProcessor::Prepare();
  }
  void set_playback_mode(PlaybackMode mode) {
    Put(EV_MODE); Put(mode);
    GranularProcessor::set_playback_mode(mode);
  }
  void set_quality(int32_t quality) {
    Put(EV_QUALITY); Put(quality);
    GranularProcessor::set_quality(quality);
  }
  void Process(ShortFrame* input, ShortFrame* output, size_t size) {
    Put(EV_PROCESS); Put(static_cast<int32_t>(size));
    fwrite(&parameters(), sizeof(Parameters), 1, stdout);
    fwrite(input, sizeof(ShortFrame), size, stdout);
    GranularProcessor::Process(input, output, size);
    fwrite(output, sizeof(ShortFrame), size, stdout);
  }
};
}  // namespace clouds

#define GranularProcessor RecordedProcessor
#include "mist_engine.cc"
#undef GranularProcessor

static uint32_t g_rand = 1;
static uint32_t Rand() { g_rand = g_rand * 1103515245u + 12345u; return g_rand >> 8; }
static float Uniform(float lo, float hi) { return lo + (hi - lo) * (Rand() % 100001) / 100000.0f; }

static void RandomParam(std::string* key, std::string* val) {
  char buf[64];
  const int pick = Rand() % 6;
  if (pick <= 1) {
    const KnobSpec& k = kKnobs[Rand() % K_LAST];
    *key = k.key;
    snprintf(buf, sizeof buf, "%g", Uniform(k.min, k.max));
  } else if (pick == 2) {
    static const char* const keys[] = { "mode", "quality", "freeze", "trig" };
    static const int counts[] = { kNumModes, kNumQualities, 2, 2 };
    const int i = Rand() % 4;
    if (i < 2 && Rand() % 3) { *key = "freeze"; snprintf(buf, sizeof buf, "%d", (int)(Rand() % 2)); *val = buf; return; }
    *key = keys[i];
    snprintf(buf, sizeof buf, "%d", static_cast<int>(Rand() % counts[i]));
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

static float Input(long n, int ch) {
  const double t = n / 44100.0;
  const int part = static_cast<int>(t * 2) % 4;
  double x = 0;
  if (part == 0) x = 0.5 * sin(2 * M_PI * (220 + 40 * ch) * t);
  else if (part == 1) x = 0.3 * sin(2 * M_PI * 330 * t) + 0.2 * sin(2 * M_PI * 1250 * t + ch);
  else if (part == 2) x = ((n * 2654435761u + ch * 97) % 2001) / 1000.0 - 1.0, x *= 0.25;
  return static_cast<float>(x);
}

int main(int argc, char** argv) {
  const int sessions = argc > 1 ? atoi(argv[1]) : 16;
  for (int s = 0; s < sessions; ++s) {
    g_rand = 7919u * (s + 1);
    const int32_t seed = 1 + Rand();
    Put(EV_CASE); Put(seed);
    stmlib::Random::Seed(seed);
    void* e = Create(NULL);
    const double bpm = 80.0 + Rand() % 100;
    double ppq = 0.0;
    long pos = 0;
    static char st[8192];
    for (int block = 0; block < 2000; ++block) {
      const int frames = 1 + Rand() % 128;
      if (Rand() % 4 == 0) {
        std::string k, v;
        RandomParam(&k, &v);
        SetParam(e, k.c_str(), v.c_str());
      }
      if (block == 900) { GetParam(e, "state", st, sizeof st); SetParam(e, "state", st); }
      const int playing = (block / 300) % 2;
      SongPos(e, playing ? ppq : -1.0, bpm, playing, frames);
      ppq += frames * bpm / 60.0 / 44100.0;
      int16_t in[256], out[256];
      for (int i = 0; i < frames; ++i) {
        in[2 * i] = static_cast<int16_t>(lrintf(Input(pos + i, 0) * 32767.0f));
        in[2 * i + 1] = static_cast<int16_t>(lrintf(Input(pos + i, 1) * 32767.0f));
      }
      pos += frames;
      Process(e, in, out, frames);
    }
    Destroy(e);
  }
}
