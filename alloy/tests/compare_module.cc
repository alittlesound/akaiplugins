// The module's voice (elements::Part), unchanged, in zeroed memory, given every call the engine made on its own
// (read from compare_engine.cc), in order and with the same input. Prints how its output compares with the
// engine's. A session in which the original reads past the end of a table (see compare.py) is counted apart.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <algorithm>
#include <new>
#include "elements/dsp/part.h"
#include "stmlib/utils/random.h"
#include "compare_common.h"

using namespace elements;

bool compare_past_table = false;    // set by the as-run copy of string.cc
static uint16_t reverb_buffer[32768];
alignas(16) static char part_memory[sizeof(Part)];

static int32_t Get() {
  int32_t v;
  if (fread(&v, sizeof v, 1, stdin) != 1) return -1;
  return v;
}

int main() {
  Part* p = reinterpret_cast<Part*>(part_memory);
  int cases = 0, bad = 0, past = 0;
  long blocks = 0, differ = 0, case_differ = 0, first = -1, sample = 0;
  float worst = 0.0f, peak = 0.0f;
  auto end_case = [&]() {
    if (cases && case_differ) {
      if (compare_past_table) {
        ++past;
      } else {
        ++bad;
        if (bad <= 10) printf("  case %d: %ld samples differ, first at %ld, largest %.3g\n", cases - 1, case_differ,
                              first, worst);
      }
    }
    if (!compare_past_table) differ += case_differ;
    compare_past_table = false;
    case_differ = 0; first = -1; sample = 0; worst = 0.0f;
  };
  for (int32_t type; (type = Get()) >= 0; ) {
    if (type == EV_CASE) {
      end_case();
      stmlib::Random::Seed(Get());
      ++cases;
    } else if (type == EV_INIT) {
      memset(part_memory, 0, sizeof part_memory);
      memset(reverb_buffer, 0, sizeof reverb_buffer);
      p = new (part_memory) Part;
      p->Init(reverb_buffer);
    } else if (type == EV_EASTER_EGG) {
      p->set_easter_egg(Get() != 0);
    } else if (type == EV_MODEL) {
      p->set_resonator_model(static_cast<ResonatorModel>(Get()));
    } else if (type == EV_PROCESS) {
      const int32_t size = Get();
      PerformanceState state;
      float blow[64], strike[64], main[64], aux[64], want_main[64], want_aux[64];
      if (size <= 0 || size > 64 || fread(&state, sizeof state, 1, stdin) != 1
          || fread(p->mutable_patch(), sizeof(Patch), 1, stdin) != 1
          || fread(blow, sizeof(float), size, stdin) != static_cast<size_t>(size)
          || fread(strike, sizeof(float), size, stdin) != static_cast<size_t>(size)
          || fread(want_main, sizeof(float), size, stdin) != static_cast<size_t>(size)
          || fread(want_aux, sizeof(float), size, stdin) != static_cast<size_t>(size)) {
        printf("FAIL: bad input\n");
        return 1;
      }
      p->Process(state, blow, strike, main, aux, size);
      for (int i = 0; i < size; ++i, ++sample) {
        peak = std::max(peak, std::max(fabsf(main[i]), fabsf(aux[i])));
        if (main[i] != want_main[i] || aux[i] != want_aux[i]) {
          if (first < 0) first = sample;
          ++case_differ;
          worst = std::max(worst, std::max(fabsf(main[i] - want_main[i]), fabsf(aux[i] - want_aux[i])));
        }
      }
      ++blocks;
    } else {
      printf("FAIL: unknown event %d\n", type);
      return 1;
    }
  }
  end_case();
  printf("compare_original: %d sessions, %ld blocks: %d sessions differ unexpectedly (%ld samples), %d where the "
         "original reads past a table; peak %.3f\n", cases, blocks, bad, differ, past, peak);
  return bad || cases == 0 || peak < 0.01f ? 1 : 0;
}
