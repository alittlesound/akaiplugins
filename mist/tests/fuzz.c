/* Hammers the effect through its VST2 interface the way an unlucky session would: random knobs and options,
 * all kinds of input, odd block sizes, transport starts, stops, jumps and tempo changes, saved states restored
 * and damaged ones loaded, and a second instance alongside.
 *   fuzz <seed> <blocks>     or     fuzz corners */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "params.h"

typedef struct AEffect AEffect;
typedef intptr_t (*cb)(AEffect *, int32_t, int32_t, intptr_t, void *, float);
struct AEffect {
    int32_t magic;
    intptr_t (*d)(AEffect *, int32_t, int32_t, intptr_t, void *, float);
    void *p;
    void (*setP)(AEffect *, int32_t, float);
    float (*getP)(AEffect *, int32_t);
    int32_t np, npar, ni, no, flags;
    intptr_t r1, r2;
    int32_t a, b, c;
    float io;
    void *obj, *user;
    int32_t uid, ver;
    void (*pr)(AEffect *, float **, float **, int32_t);
    void *pdr;
    char f[56];
};
typedef struct { int32_t type, byteSize, deltaFrames, flags, noteLength, noteOffset; unsigned char m[4]; char x[4]; } ME;
typedef struct { int32_t n; intptr_t r; void *ev[8]; } EV;
extern AEffect *VSTPluginMain(cb);

static double ti[16];
static int ti_flags;
static intptr_t host(AEffect *e, int32_t op, int32_t i, intptr_t v, void *p, float o) {
    (void)e; (void)i; (void)v; (void)p; (void)o;
    if (op == 7) { ((int32_t *)&ti[8])[5] = ti_flags; return (intptr_t)ti; }
    return 0;
}

static int rnd(int n) { return rand() % n; }
static float rndf(void) {
    int k = rnd(10);
    return k == 0 ? 0.0f : (k == 1 ? 1.0f : (k == 2 ? 0.5f : rnd(10001) / 10000.0f));
}

/* Input: noise, silence, a full-scale square, an impulse train or DC, changing now and then. */
static float IL[8192], IR[8192];
static void input(int kind, int n) {
    static long t;
    for (int i = 0; i < n; i++, t++) {
        float v = 0;
        switch (kind) {
            case 0: v = (rnd(20001) - 10000) / 10000.0f; break;
            case 1: v = 0; break;
            case 2: v = (t / 50) & 1 ? 1.0f : -1.0f; break;
            case 3: v = t % 977 ? 0 : 4.0f; break;
            case 4: v = 1.0f; break;
            default: v = 0.3f * sinf(t * 0.047f); break;
        }
        IL[i] = v;
        IR[i] = kind == 0 ? (rnd(20001) - 10000) / 10000.0f : -v;
    }
}

/* Every mode and quality with the five main controls at each combination of their ends, the other knobs at
 * theirs, and audio-rate LFOs on every destination.
 * Parameter order (tools/gen_params.py): knobs 0..19, mode 20, quality 21, freeze 22, trig 23, then six per
 * LFO from 24. */
static int corners(void) {
    AEffect *a = VSTPluginMain(host);
    a->d(a, 0, 0, 0, 0, 0);
    a->d(a, 12, 0, 1, 0, 0);
    static float L[128], R[128];
    float *out[2] = { L, R }, *in[2] = { IL, IR };
    long cases = 0, nonfinite = 0;
    double peak = 0;
    for (int mode = 0; mode < 4; mode++)
        for (int quality = 0; quality < 4; quality++) {
            a->setP(a, 20, mode / 3.0f);
            a->setP(a, 21, quality / 3.0f);
            for (int ends = 0; ends < 32; ends++)
                for (int rest = 0; rest < 8; rest++) {
                    for (int k = 0; k < 5; k++) a->setP(a, k, (ends >> k) & 1);
                    for (int k = 5; k < 20; k++) a->setP(a, k, (rest >> (k % 3)) & 1);
                    a->setP(a, 22, (ends + rest) % 5 == 0);
                    a->setP(a, 23, (ends ^ rest) & 1);
                    for (int l = 0; l < 12; l++) {
                        int base = 24 + 6 * l;
                        a->setP(a, base + 0, rest == 7 ? ((ends + 1) % 12) / 11.0f : (1 + (l % 11)) / 11.0f);  /* destination */
                        a->setP(a, base + 1, rest & 1 ? 0.5f : (l % 5) / 4.0f);    /* shape: square or all */
                        a->setP(a, base + 2, rest < 6 ? 1.0f : 0.5f);              /* audio rate, or synced */
                        a->setP(a, base + 3, l & 1);                               /* pitch follow */
                        a->setP(a, base + 4, ends & 1);
                        a->setP(a, base + 5, 1.0f);
                    }
                    int blocks = ends == 0 && rest == 0 ? 3500 : 24;   /* first fill the longest buffer */
                    for (int b = 0; b < blocks; b++) {
                        input((ends + b / 8) % 6, 128);
                        a->pr(a, in, out, 128);
                        for (int i = 0; i < 128; i++) {
                            nonfinite += !isfinite(L[i]) || !isfinite(R[i]);
                            if (fabs(L[i]) > peak) peak = fabs(L[i]);
                        }
                    }
                    cases++;
                }
        }
    a->d(a, 12, 0, 0, 0, 0);
    a->d(a, 1, 0, 0, 0, 0);
    printf("corners: %ld settings, peak %.3f, non-finite %ld\n", cases, peak, nonfinite);
    return nonfinite != 0 || peak > 1.0001;
}

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "corners")) return corners();
    unsigned seed = argc > 1 ? (unsigned)atoi(argv[1]) : 1;
    long total = argc > 2 ? atol(argv[2]) : 20000;
    srand(seed);
    AEffect *x[2] = { VSTPluginMain(host), VSTPluginMain(host) };
    for (int i = 0; i < 2; i++) { x[i]->d(x[i], 0, 0, 0, 0, 0); x[i]->d(x[i], 10, 0, 0, 0, 44100); x[i]->d(x[i], 12, 0, 1, 0, 0); }
    static float L[8192], R[8192];
    float *out[2] = { L, R }, *in[2] = { IL, IR };
    int kind = 0;
    double ppq = 0, tempo = 120, peak = 0, sq = 0;
    long frames = 0, nonfinite = 0, loads = 0;
    char *saved = 0;
    long saved_len = 0;
    int flurry = 0;
    for (long it = 0; it < total; it++) {
        AEffect *a = x[rnd(2)];
        if (rnd(200) == 0) flurry = rnd(60);
        int changes = flurry ? 6 : (rnd(4) == 0);
        if (flurry) flurry--;
        for (int c = 0; c < changes; c++) {
            int p = rnd(a->npar);
            if ((p == 20 || p == 21) && rnd(4)) continue;   /* mode and quality empty the buffer: change them less */
            a->setP(a, p, rndf());
        }
        if (rnd(300) == 0) for (int p = 0; p < a->npar; p++) a->setP(a, p, rnd(2) ? 1.0f : 0.0f);   /* everything at an end */
        int block = rnd(10) ? 128 : (rnd(2) ? 1 + rnd(64) : 1 + rnd(4096));
        if (rnd(100) == 0) kind = rnd(6);
        input(kind, block);
        if (rnd(40) == 0) { a->setP(a, 23, 1.0f); }
        if (rnd(400) == 0) ti_flags = (rnd(2) ? 2 : 0) | (rnd(8) ? 1 << 9 : 0) | (rnd(8) ? 1 << 10 : 0);
        if (rnd(500) == 0) tempo = rnd(10) ? 20 + rnd(300) : (rnd(2) ? 0 : 999);
        if (rnd(500) == 0) ppq = rnd(10) ? rnd(100000) / 7.0 : (rnd(2) ? -4.0 : 1e7);
        ti[3] = ppq;
        ti[4] = tempo;
        a->pr(a, rnd(200) ? in : 0, out, block);
        if (ti_flags & 2) ppq += block / 44100.0 * tempo / 60.0;
        for (int i = 0; i < block; i++) {
            if (!isfinite(L[i]) || !isfinite(R[i])) { nonfinite++; continue; }
            double p = fabs(L[i]) > fabs(R[i]) ? fabs(L[i]) : fabs(R[i]);
            if (p > peak) peak = p;
            sq += (double)L[i] * L[i];
        }
        frames += block;
        if (rnd(50) == 0) {
            char s[256];
            int p = rnd(a->npar);
            a->d(a, 7, p, 0, s, 0);
            a->d(a, 8, p, 0, s, 0);
            a->getP(a, p);
        }
        if (rnd(700) == 0) {
            void *c = 0;
            long n = a->d(a, 23, 0, 0, &c, 0);
            free(saved);
            saved = malloc(n + 1);
            memcpy(saved, c, n);
            saved[n] = 0;
            saved_len = n;
        }
        if (saved && rnd(700) == 0) {
            long n = saved_len;
            char *k = malloc(n + 1);
            memcpy(k, saved, n);
            int how = rnd(4);   /* 0: as saved; 1: truncated; 2: damaged bytes; 3: hostile values */
            if (how == 1) n = 1 + rnd((int)n);
            if (how == 2) for (int d = 0; d < 1 + rnd(40); d++) k[rnd((int)n)] = rnd(2) ? (char)rnd(256) : "=;-9e.n"[rnd(7)];
            AEffect *to = x[rnd(2)];
            if (how == 3) {
                static const char *bad = "mist1;mode=999;quality=-5;position=nan;size=inf;pitch=-inf;lfo12_dest=1e30;lfo13_dest=1;"
                    "density=1e39;lfo1_dest=1e30;lfo99_dest=1;lfo0_speed=5;lfo2_speed=nan;lfo3_amount=1e20;"
                    "lfo4_shape=-1;lfo5_mode=77;;=;x=;=3;lfo;lfo1_;input=99999;root=-1e9;freeze=1;trig=1;";
                to->d(to, 24, 0, (intptr_t)strlen(bad), (void *)bad, 0);
            } else {
                to->d(to, 24, 0, n, k, 0);
            }
            free(k);
            loads++;
        }
    }
    free(saved);
    for (int i = 0; i < 2; i++) { x[i]->d(x[i], 12, 0, 0, 0, 0); x[i]->d(x[i], 1, 0, 0, 0, 0); }
    printf("seed %u: %ld blocks, %.0f s of audio, %ld state loads, peak %.3f, rms %.4f, non-finite %ld\n",
           seed, total, frames / 44100.0, loads, peak, sqrt(sq / frames), nonfinite);
    return nonfinite || peak > 1.0001;
}
