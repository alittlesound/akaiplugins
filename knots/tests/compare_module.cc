// The module's own sound code, unchanged, driven as its main loop (braids.cc, RenderBlock) drives it.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <new>
#include "braids/envelope.h"
#include "braids/macro_oscillator.h"
#include "braids/quantizer.h"
#include "braids/quantizer_scales.h"
#include "braids/resources.h"
#include "braids/signature_waveshaper.h"
#include "braids/vco_jitter_source.h"
#include "stmlib/utils/dsp.h"
#include "stmlib/utils/random.h"
#include "compare_common.h"
using namespace braids;
using namespace stmlib;

template <class T> T* Zeroed() { void* p = calloc(1, sizeof(T)); return new (p) T; }

int main() {
  const uint16_t masks[] = { 0xc000, 0xe000, 0xf000, 0xf800, 0xff00, 0xfff0, 0xffff };
  const int decimations[] = { 24, 12, 6, 4, 3, 2, 1 };
  Case c;
  while (ReadCase(stdin, &c)) {
    MacroOscillator* osc = Zeroed<MacroOscillator>();
    Envelope* envelope = Zeroed<Envelope>();
    Quantizer* quantizer = Zeroed<Quantizer>();
    VcoJitterSource* jitter = Zeroed<VcoJitterSource>();
    SignatureWaveshaper* ws = Zeroed<SignatureWaveshaper>();
    Random::Seed(c.seed);
    osc->Init(); envelope->Init(); quantizer->Init(); jitter->Init(); ws->Init(kSerial);
    quantizer->Configure(scales[c.scale]);
    uint16_t gain_lp = c.vca ? 0 : 65520;
    for (int b = 0; b < kBlocks; ++b) {
      const int note = c.note + (b >= kMove ? 7 : 0);
      envelope->Update(c.attack * 8, c.decay * 8);
      const uint32_t ad = envelope->Render();
      osc->set_shape(static_cast<MacroOscillatorShape>(c.model));
      int32_t p[2] = { c.timbre, c.color };
      const int amount[2] = { c.env_t, c.env_c };
      for (int i = 0; i < 2; ++i) {
        p[i] += ad * amount[i] >> 5;
        CONSTRAIN(p[i], 0, 32767);
      }
      osc->set_parameters(p[0], p[1]);
      int32_t pitch = quantizer->Process((note + c.coarse) * 128, (60 + c.root) << 7);
      pitch += jitter->Render(c.drift);
      pitch += static_cast<int32_t>(lrintf(c.fine * 1.28f));
      pitch += ad * c.env_fm >> 7;
      CONSTRAIN(pitch, 0, 16383);
      if (c.flatten) pitch = Interpolate88(lut_vco_detune, pitch << 2);
      osc->set_pitch(pitch + (c.octave - 2) * 12 * 128);
      const bool strike = b == 0 || b == kStrike2;
      if (strike) {
        osc->Strike();
        envelope->Trigger(ENV_SEGMENT_ATTACK);
      }
      uint8_t sync[24] = { 0 };
      if (strike) sync[0] = 1;
      if (c.vca || c.env_t || c.env_c || c.env_fm) memset(sync, 0, sizeof sync);
      int16_t buffer[24];
      osc->Render(sync, buffer, 24);
      int16_t held = 0;
      const int32_t gain = c.vca ? ad : 65535;
      const uint16_t signature = c.sig * c.sig * 4095;
      for (int i = 0; i < 24; ++i) {
        if ((i % decimations[c.rate]) == 0) held = buffer[i] & masks[c.bits];
        const int16_t sample = held * gain_lp >> 16;
        gain_lp += (gain - gain_lp) >> 4;
        buffer[i] = Mix(sample, ws->Transform(sample), signature);
      }
      fwrite(buffer, 2, 24, stdout);
    }
  }
}
