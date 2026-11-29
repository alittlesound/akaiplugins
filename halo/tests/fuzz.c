/* Hammers the plugin through its VST2 interface the way an unlucky session would: random knobs and options,
 * dense MIDI (any note, velocity, bend and controller), odd block sizes, transport starts, stops, jumps and
 * tempo changes, saved states restored and damaged ones loaded, and a second instance alongside.
 *   fuzz <seed> <blocks> */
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

static void midi(AEffect *a, int block) {
    ME m[8];
    EV ev;
    memset(m, 0, sizeof m);
    ev.n = 1 + rnd(8);
    ev.r = 0;
    for (int i = 0; i < ev.n; i++) {
        m[i].type = 1;
        m[i].byteSize = sizeof(ME);
        m[i].deltaFrames = rnd(block);
        int k = rnd(20);
        int status = k < 12 ? 0x90 : (k < 14 ? 0x80 : (k < 16 ? 0xE0 : (k < 18 ? 0xB0 : 0x80 + rnd(112))));
        m[i].m[0] = (unsigned char)(status | (status < 0xF0 ? rnd(16) : 0));
        m[i].m[1] = (unsigned char)(rnd(10) ? rnd(128) : (rnd(2) ? 0 : 127));
        m[i].m[2] = (unsigned char)(rnd(10) ? rnd(128) : (rnd(2) ? 0 : 127));
        if (status == 0xB0 && rnd(8) == 0) m[i].m[1] = 120 + rnd(8);
        ev.ev[i] = &m[i];
    }
    a->d(a, 25, 0, 0, &ev, 0);
}

/* Every model and voice count with the five main knobs at each combination of their ends, the other knobs at
 * theirs, the lowest and highest notes, full bend either way, and audio-rate square LFOs on every destination.
 * Parameter order (tools/gen_params.py): knobs 0..13, model 14, voices 15, then six per LFO from 16. */
static void note_on(AEffect *a, int status, int d1, int d2) {
    ME m;
    EV ev;
    memset(&m, 0, sizeof m);
    m.type = 1;
    m.byteSize = sizeof(ME);
    m.m[0] = (unsigned char)status;
    m.m[1] = (unsigned char)d1;
    m.m[2] = (unsigned char)d2;
    ev.n = 1;
    ev.r = 0;
    ev.ev[0] = &m;
    a->d(a, 25, 0, 0, &ev, 0);
}

static int corners(void) {
    AEffect *a = VSTPluginMain(host);
    a->d(a, 0, 0, 0, 0, 0);
    a->d(a, 12, 0, 1, 0, 0);
    static float L[128], R[128];
    float *out[2] = { L, R };
    long cases = 0, nonfinite = 0;
    for (int model = 0; model < 6; model++)
        for (int voices = 0; voices < 3; voices++)
            for (int ends = 0; ends < 32; ends++)
                for (int rest = 0; rest < 4; rest++) {
                    a->setP(a, 14, model / 5.0f);
                    a->setP(a, 15, voices / 2.0f);
                    for (int k = 0; k < 5; k++) a->setP(a, k, (ends >> k) & 1);
                    for (int k = 5; k < 14; k++) a->setP(a, k, (rest >> (k & 1)) & 1);
                    for (int l = 0; l < 8; l++) {
                        int base = 16 + 6 * l;
                        a->setP(a, base + 0, (1 + l % 5) / 5.0f);                  /* destination */
                        a->setP(a, base + 1, rest & 1 ? 0.5f : (l % 5) / 4.0f);    /* shape */
                        a->setP(a, base + 2, 1.0f);                                /* audio rate */
                        a->setP(a, base + 3, l & 1);                               /* pitch follow */
                        a->setP(a, base + 4, ends & 1);
                        a->setP(a, base + 5, 1.0f);
                    }
                    note_on(a, 0xE0, rest & 2 ? 127 : 0, rest & 2 ? 127 : 0);
                    for (int n = 0; n < 5; n++) {
                        static const int notes[5] = { 0, 127, 0, 127, 60 };
                        note_on(a, 0x90, notes[n], n & 1 ? 1 : 127);
                        for (int b = 0; b < 6; b++) {
                            a->pr(a, 0, out, 128);
                            for (int i = 0; i < 128; i++) nonfinite += !isfinite(L[i]) || !isfinite(R[i]);
                        }
                    }
                    cases++;
                }
    a->d(a, 12, 0, 0, 0, 0);
    a->d(a, 1, 0, 0, 0, 0);
    printf("corners: %ld settings, non-finite %ld\n", cases, nonfinite);
    return nonfinite != 0;
}

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "corners")) return corners();
    unsigned seed = argc > 1 ? (unsigned)atoi(argv[1]) : 1;
    long total = argc > 2 ? atol(argv[2]) : 20000;
    srand(seed);
    AEffect *x[2] = { VSTPluginMain(host), VSTPluginMain(host) };
    for (int i = 0; i < 2; i++) { x[i]->d(x[i], 0, 0, 0, 0, 0); x[i]->d(x[i], 10, 0, 0, 0, 44100); x[i]->d(x[i], 12, 0, 1, 0, 0); }
    static float L[8192], R[8192];
    float *out[2] = { L, R };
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
        for (int c = 0; c < changes; c++) a->setP(a, rnd(a->npar), rndf());
        if (rnd(300) == 0) for (int p = 0; p < a->npar; p++) a->setP(a, p, rnd(2) ? 1.0f : 0.0f);   /* everything at an end */
        int block = rnd(10) ? 128 : (rnd(2) ? 1 + rnd(64) : 1 + rnd(4096));
        if (rnd(5) == 0) midi(a, block);
        if (rnd(400) == 0) ti_flags = (rnd(2) ? 2 : 0) | (rnd(8) ? 1 << 9 : 0) | (rnd(8) ? 1 << 10 : 0);
        if (rnd(500) == 0) tempo = rnd(10) ? 20 + rnd(300) : (rnd(2) ? 0 : 999);
        if (rnd(500) == 0) ppq = rnd(10) ? rnd(100000) / 7.0 : (rnd(2) ? -4.0 : 1e7);
        ti[3] = ppq;
        ti[4] = tempo;
        a->pr(a, 0, out, block);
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
                static const char *bad = "halo1;model=999;voices=-5;frequency=nan;structure=inf;damping=-inf;"
                    "position=1e39;lfo1_dest=1e30;lfo9_dest=1;lfo0_speed=5;lfo2_speed=nan;lfo3_amount=1e20;"
                    "lfo4_shape=-1;lfo5_mode=77;;=;x=;=3;lfo;lfo1_;volume=99999;velocity=-1e9;";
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
