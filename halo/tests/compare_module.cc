// The module's resonator, unchanged, driven as its firmware (rings.cc) drives it: zeroed memory, Part::Init, the
// polyphony and model the settings hold, then every 24-sample block the strummer and Part::Process with the
// performance state and patch the engine used (read from compare_engine.cc), the audio input silent and the
// internal exciter on. Prints how its output compares with the engine's.
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <new>
#include "rings/dsp/part.h"
#include "rings/dsp/strummer.h"
#include "stmlib/utils/random.h"
#include "compare_common.h"

using namespace rings;

static uint16_t reverb_buffer[32768];
alignas(16) static char part_memory[sizeof(Part)];

int main() {
  CaseHeader head;
  int index = 0, bad = 0;
  long blocks = 0, samples_differ = 0;
  float peak = 0.0f;
  while (fread(&head, sizeof head, 1, stdin) == 1) {
    memset(part_memory, 0, sizeof part_memory);
    memset(reverb_buffer, 0, sizeof reverb_buffer);
    Part* part = new (part_memory) Part;
    part->Init(reverb_buffer);
    Strummer strummer;
    strummer.Init(0.01f, kSampleRate / kMaxBlockSize);
    part->set_polyphony(head.polyphony);
    part->set_model(static_cast<ResonatorModel>(head.model));
    stmlib::Random::Seed(head.seed);
    long differ = 0, first = -1;
    float worst = 0.0f;
    for (int b = 0; b < head.blocks; ++b) {
      Record r;
      if (fread(&r, sizeof r, 1, stdin) != 1) { printf("FAIL: short input\n"); return 1; }
      PerformanceState ps;
      ps.strum = r.strum; ps.internal_exciter = r.internal_exciter; ps.internal_strum = r.internal_strum;
      ps.internal_note = r.internal_note; ps.chord = r.chord;
      ps.tonic = r.tonic; ps.note = r.note; ps.fm = r.fm;
      Patch patch;
      patch.structure = r.structure; patch.brightness = r.brightness; patch.damping = r.damping;
      patch.position = r.position;
      float in[kRecBlock] = { 0.0f }, out[kRecBlock], aux[kRecBlock];
      strummer.Process(in, kRecBlock, &ps);
      part->Process(ps, patch, in, out, aux, kRecBlock);
      for (int i = 0; i < kRecBlock; ++i) {
        peak = fmaxf(peak, fmaxf(fabsf(out[i]), fabsf(aux[i])));
        if (out[i] != r.out[i] || aux[i] != r.aux[i]) {
          if (first < 0) first = b * kRecBlock + i;
          ++differ;
          worst = fmaxf(worst, fmaxf(fabsf(out[i] - r.out[i]), fabsf(aux[i] - r.aux[i])));
        }
      }
    }
    blocks += head.blocks;
    samples_differ += differ;
    if (differ) {
      ++bad;
      if (bad <= 10) printf("  case %d (model %d, %d voices): %ld samples differ, first at %ld, largest %.3g\n",
                            index, head.model, head.polyphony, differ, first, worst);
    }
    ++index;
  }
  printf("compare_original: %d cases, %ld blocks of %d samples: %d cases differ (%ld samples); peak %.3f\n", index,
         blocks, kRecBlock, bad, samples_differ, peak);
  return bad || index == 0 || peak < 0.01f ? 1 : 0;
}
