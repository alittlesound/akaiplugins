// Unit tests for the LFO: shapes, rates in each mode, song lock, sample and hold.
#include <stdio.h>
#include <math.h>
#include <string.h>
#include <initializer_list>
#include "lfo.h"
using namespace knots;

static int checks = 0, failed = 0;
#define CHECK(c, ...) do { ++checks; if (!(c)) { ++failed; printf("FAIL %s:%d ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
const float dt = 24.0f / 96000.0f;

// cycles per second measured from rising zero crossings over `secs`
static double Measure(Lfo& l, float note_hz, float bpm, double secs) {
  int n = 0; double first = -1, last = 0; float prev = 0;
  for (int i = 0; i < secs / dt; ++i) {
    l.Step(dt, note_hz, bpm, -1.0);
    if (i && prev < 0 && l.value >= 0) { double t = i * dt + dt * (-prev / (l.value - prev) - 1); if (first < 0) first = t; else ++n; last = t; }
    prev = l.value;
  }
  return n ? n / (last - first) : 0;
}

int main() {
  Lfo l;
  // shapes: range, start and midpoint values
  for (int s = 0; s < SHAPE_LAST; ++s) {
    l.Init(1); l.shape = s;
    float lo = 9, hi = -9, mean = 0;
    for (int i = 0; i < 1000; ++i) { float v = l.Shape01(i / 1000.0f); lo = fminf(lo, v); hi = fmaxf(hi, v); mean += v / 1000; }
    CHECK(lo >= -1.0001f && hi <= 1.0001f, "shape %d range %f %f", s, lo, hi);
    if (s != SHAPE_SH) CHECK(hi > 0.99f && lo < -0.99f && fabsf(mean) < 0.01f, "shape %d %f %f %f", s, lo, hi, mean);
  }
  // free mode rates
  const float speeds[] = { 40, 53.5f, 70, 85, 100 };
  for (float sp : speeds) {
    l.Init(2); l.speed = sp;
    const double want = FreeHz(sp / 100), got = Measure(l, 440, 120, 60 / want < 600 ? 80 / want : 600);
    CHECK(fabs(got / want - 1) < 0.002, "free %f want %f got %f", sp, want, got);
  }
  CHECK(fabs(FreeHz(0.5f) - 0.775f) < 0.01f, "default speed, got %f", FreeHz(0.5f));
  CHECK(DivisionIndex(0.5f) == 8 && kRatios[RatioIndex(0.5f)] == 2.0f, "default division and ratio");
  // sync mode without transport follows the tempo
  for (int d = 0; d < kNumDivisions; ++d) {
    l.Init(3); l.mode = MODE_SYNC; l.speed = 100.0f * d / (kNumDivisions - 1);
    CHECK(DivisionIndex(l.speed / 100) == d, "division index %d", d);
    const double want = 140.0 / 60.0 / kDivisions[d].beats, got = Measure(l, 440, 140, 20 / want);
    CHECK(fabs(got / want - 1) < 0.003, "sync %s want %f got %f", kDivisions[d].name, want, got);
  }
  // sync mode locked to the song position
  l.Init(4); l.mode = MODE_SYNC; l.shape = SHAPE_SAW; l.speed = 100.0f * 8 / (kNumDivisions - 1);  // 1/4
  for (double beats = 0; beats < 20; beats += 0.0137) {
    l.Step(dt, 440, 120, beats);
    const double p = beats - floor(beats);
    CHECK(fabs(l.value - (2 * p - 1)) < 1e-4, "locked saw at %f: %f", beats, l.value);
  }
  // sample and hold: one new value per cycle, locked and free
  for (int locked = 0; locked < 2; ++locked) {
    l.Init(5); l.shape = SHAPE_SH; l.mode = locked ? MODE_SYNC : MODE_FREE;
    l.speed = locked ? 100.0f * 8 / (kNumDivisions - 1) : 100;
    int changes = 0; float prev = 0; double secs = 10;
    for (int i = 0; i < secs / dt; ++i) { l.Step(dt, 440, 120, locked ? i * dt * 2.0 : -1.0); if (i && l.value != prev) ++changes; prev = l.value; }
    const double want = locked ? 20 : 300;
    CHECK(fabs(changes - want) <= 1.5, "s&h %d changes %d want %f", locked, changes, want);
  }
  // audio mode
  for (float sp : { 0.0f, 25.0f, 50.0f, 70.0f, 90.0f }) {
    l.Init(6); l.mode = MODE_AUDIO; l.speed = sp;
    const double want = AudioHz(sp / 100), got = Measure(l, 440, 120, 5);
    CHECK(fabs(got / want - 1) < 0.01, "audio %f want %f got %f", sp, want, got);
  }
  CHECK(fabs(AudioHz(0) - 20) < 0.01 && fabs(AudioHz(1) - 1000) < 0.5, "audio range");
  // pitch follow: ratio x note, ignores speed Hz
  for (int r = 0; r < kNumRatios; ++r) {
    l.Init(7); l.mode = MODE_AUDIO; l.follow = 1; l.speed = 100.0f * r / (kNumRatios - 1);
    CHECK(RatioIndex(l.speed / 100) == r, "ratio index %d", r);
    const double want = 110.0 * kRatios[r];
    if (want > 900) continue;   // the control rate is 2 kHz; faster waves fold
    const double got = Measure(l, 110, 120, 4);
    CHECK(fabs(got / want - 1) < 0.01, "follow x%f want %f got %f", kRatios[r], want, got);
  }
  // follow has no effect outside audio mode
  l.Init(8); l.follow = 1; CHECK(fabs(Measure(l, 440, 120, 30) - FreeHz(0.5f)) < 0.01, "follow in free mode");
  printf("lfo_test: %d checks, %d failed\n", checks, failed);
  return failed != 0;
}
