// The same cases through the plugin's voice.
#include <new>
#include "../src/knots_engine.cc"
#include "stmlib/utils/random.h"
#include "compare_common.h"

int main() {
  Case c;
  while (ReadCase(stdin, &c)) {
    Knots* m = static_cast<Knots*>(Create(NULL));
    auto set = [m](const char* k, int v) { char s[16]; snprintf(s, sizeof s, "%d", v); SetOne(m, k, s); };
    set("model", c.model); set("coarse", c.coarse); set("fine", c.fine);
    set("attack", c.attack); set("decay", c.decay); set("level", c.vca); set("trig_delay", 0);
    set("env_timbre", c.env_t); set("env_color", c.env_c); set("env_fm", c.env_fm); set("bits", c.bits);
    set("rate", c.rate); set("drift", c.drift); set("signature", c.sig); set("flatten", c.flatten);
    set("scale", c.scale); set("root", c.root); set("octave", c.octave);
    SnapKnobs(m);
    stmlib::Random::Seed(c.seed);
    Voice* v = &m->voice[0];
    v->note = c.note;
    v->key_down = true;
    v->active = true;
    if (!c.vca) { v->level = 1.0f; v->gain_lp = 65520; }
    for (int b = 0; b < kBlocks; ++b) {
      v->note = c.note + (b >= kMove ? 7 : 0);
      if (b == 0 || b == kStrike2) { v->strike_in = 0; v->sync_pending = true; }
      float mix[24] = { 0.0f };
      int16_t out[24];
      RunVoice(m, v, 0, c.model, 0, static_cast<float>(c.timbre), static_cast<float>(c.color), out, mix);
      fwrite(out, 2, 24, stdout);
    }
    Destroy(m);
  }
}
