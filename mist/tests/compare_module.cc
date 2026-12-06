// The module's granular processor, unchanged, in zeroed memory of the module's sizes (clouds.cc), given every call
// the engine made on its own (read from compare_engine.cc), in order and with the same input. Prints how its output
// compares with the engine's.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <new>
#include "clouds/dsp/granular_processor.h"
#include "stmlib/utils/random.h"
#include "compare_common.h"

using namespace clouds;

static uint8_t block_mem[118784];
static uint8_t block_ccm[65536 - 128];
alignas(16) static char processor_memory[sizeof(GranularProcessor)];

static int32_t Get() {
  int32_t v;
  if (fread(&v, sizeof v, 1, stdin) != 1) return -1;
  return v;
}

int main() {
  GranularProcessor* p = NULL;
  int cases = 0, bad = 0, case_bad = 0;
  long blocks = 0, differ = 0, case_differ = 0, first = -1, sample = 0;
  int worst = 0, peak = 0;
  auto end_case = [&]() {
    if (cases && case_differ) {
      ++bad;
      if (bad <= 10) printf("  case %d: %ld samples differ, first at %ld, largest %d\n", cases - 1, case_differ, first, worst);
    }
    differ += case_differ;
    case_differ = 0; first = -1; sample = 0; worst = 0;
  };
  for (int32_t type; (type = Get()) >= 0; ) {
    if (type == EV_CASE) {
      end_case();
      stmlib::Random::Seed(Get());
      memset(block_mem, 0, sizeof block_mem);
      memset(block_ccm, 0, sizeof block_ccm);
      memset(processor_memory, 0, sizeof processor_memory);
      p = new (processor_memory) GranularProcessor;
      ++cases;
    } else if (type == EV_INIT) {
      p->Init(block_mem, sizeof block_mem, block_ccm, sizeof block_ccm);
    } else if (type == EV_PREPARE) {
      p->Prepare();
    } else if (type == EV_MODE) {
      p->set_playback_mode(static_cast<PlaybackMode>(Get()));
    } else if (type == EV_QUALITY) {
      p->set_quality(Get());
    } else if (type == EV_PROCESS) {
      const int32_t size = Get();
      ShortFrame in[64], out[64], want[64];
      if (size <= 0 || size > 64 || fread(p->mutable_parameters(), sizeof(Parameters), 1, stdin) != 1
          || fread(in, sizeof(ShortFrame), size, stdin) != static_cast<size_t>(size)
          || fread(want, sizeof(ShortFrame), size, stdin) != static_cast<size_t>(size)) {
        printf("FAIL: bad input\n");
        return 1;
      }
      p->Process(in, out, size);
      for (int i = 0; i < size; ++i, ++sample) {
        peak = std::max(peak, std::max(abs(out[i].l), abs(out[i].r)));
        if (out[i].l != want[i].l || out[i].r != want[i].r) {
          if (first < 0) first = sample;
          ++case_differ;
          worst = std::max(worst, std::max(abs(out[i].l - want[i].l), abs(out[i].r - want[i].r)));
        }
      }
      ++blocks;
    } else {
      printf("FAIL: unknown event %d\n", type);
      return 1;
    }
  }
  end_case();
  printf("compare_original: %d sessions, %ld blocks: %d sessions differ (%ld samples); peak %d\n", cases, blocks, bad,
         differ, peak);
  return bad || cases == 0 || peak < 1000 ? 1 : 0;
}
