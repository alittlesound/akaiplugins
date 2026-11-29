// Test hook: the DSP draws its random numbers from one shared generator; tests that compare runs reseed it.
#include "stmlib/utils/random.h"
extern "C" __attribute__((visibility("default"))) void test_seed(uint32_t seed) { stmlib::Random::Seed(seed); }
