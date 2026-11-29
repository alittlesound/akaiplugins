/* Hammers the instrument through its VST2 interface the way an unlucky session would: random knobs and options,
 * all kinds of MIDI, odd block sizes, transport starts, stops, jumps and tempo changes, saved states restored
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

/* up to eight MIDI events at once */
static void send(AEffect *a, int n, unsigned char (*m)[3], int frames) {
    static ME e[8];
    static EV v;
    int at = 0;
    for (int i = 0; i < n; i++) {
        memset(&e[i], 0, sizeof e[i]);
        e[i].type = 1;
        e[i].byteSize = 32;
        at += rnd(4) ? 0 : rnd(frames);
        e[i].deltaFrames = rnd(50) ? (at < frames ? at : frames - 1) : (rnd(2) ? -5 : 100000);
        memcpy(e[i].m, m[i], 3);
        v.ev[i] = &e[i];
    }
    v.n = n;
    a->d(a, 25, 0, 0, &v, 0);
}

static void note(AEffect *a, int status, int d1, int d2) {
    unsigned char m[1][3] = { { (unsigned char)status, (unsigned char)d1, (unsigned char)d2 } };
    send(a, 1, m, 1);
}

/* Parameter order (tools/gen_params.py): knobs 0..12, choices 13..29 (model 13, voices 14, ... range 28,
 * flatten 29), play 30, hold 31, shown 32, then six per LFO from 33 (dest, shape, mode, follow, speed, amount). */
enum { KNOBS = 13, MODEL = 13, CHOICES = 17, PLAYP = 30, HOLDP = 31, LFO0 = 33, LFOS = 8 };

/* Every model with Timbre, Color and pitch at each combination of their ends and the settings at theirs, audio-rate
 * LFOs on every destination, and notes from the bottom to the top. */
static int corners(void) {
    AEffect *a = VSTPluginMain(host);
    a->d(a, 0, 0, 0, 0, 0);
    a->d(a, 12, 0, 1, 0, 0);
    static float L[128], R[128];
    float *out[2] = { L, R };
    long cases = 0, nonfinite = 0;
    double peak = 0;
    static const int notes[] = { 0, 127, 60, 24, 96, 12, 115 };
    for (int model = 0; model < 48; model++) {
        for (int ends = 0; ends < 256; ends++)
            for (int rest = 0; rest < 3; rest++) {
                a->setP(a, MODEL, model / 47.0f);
                for (int k = 0; k < KNOBS; k++) a->setP(a, k, (ends >> (k % 8)) & 1);
                a->setP(a, 9, 1.0f);                                     /* volume */
                for (int c = 1; c < CHOICES; c++) a->setP(a, MODEL + c, rest == 2 ? rnd(2) : (float)(((ends * 5 + rest) >> (c % 8)) & 1));
                for (int l = 0; l < LFOS; l++) {
                    int base = LFO0 + 6 * l;
                    a->setP(a, base + 0, rest == 1 ? ((ends + 1) % 6) / 5.0f : (1 + (l % 5)) / 5.0f);
                    a->setP(a, base + 1, rest == 0 ? 0.5f : (l % 5) / 4.0f);      /* square, or all shapes */
                    a->setP(a, base + 2, rest < 2 ? 1.0f : 0.5f);                 /* audio rate, or synced */
                    a->setP(a, base + 3, l & 1);
                    a->setP(a, base + 4, (ends >> 3) & 1);
                    a->setP(a, base + 5, rest == 1 && l ? 0.0f : 1.0f);
                }
                int n = notes[(ends + rest) % 7];
                note(a, 0x90, n, rest == 2 ? 1 : 127);
                if (rest) { note(a, 0x90, (n + 7) % 128, 100); note(a, 0x90, (n + 12) % 128, 100); note(a, 0x90, (n + 115) % 128, 1); }
                note(a, 0xE0, ends & 1 ? 127 : 0, ends & 1 ? 127 : 0);
                int blocks = ends % 64 == 0 ? 300 : 10;
                for (int b = 0; b < blocks; b++) {
                    if (b == blocks / 2) note(a, 0x80, n, 0);
                    a->pr(a, 0, out, 128);
                    for (int i = 0; i < 128; i++) {
                        nonfinite += !isfinite(L[i]) || !isfinite(R[i]);
                        if (fabs(L[i]) > peak) peak = fabs(L[i]);
                    }
                }
                note(a, 0xB0, 123, 0);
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
        for (int c = 0; c < changes; c++) {
            int p = rnd(a->npar);
            if (p == MODEL && rnd(4)) continue;
            a->setP(a, p, rndf());
        }
        if (rnd(300) == 0) for (int p = 0; p < a->npar; p++) a->setP(a, p, rnd(2) ? 1.0f : 0.0f);   /* everything at an end */
        int block = rnd(10) ? 128 : (rnd(2) ? 1 + rnd(64) : 1 + rnd(4096));
        if (rnd(5) == 0) {
            unsigned char m[8][3];
            int n = 1 + (rnd(10) ? 0 : rnd(8));
            for (int i = 0; i < n; i++) {
                static const int status[] = { 0x90, 0x90, 0x90, 0x80, 0x80, 0x80, 0xB0, 0xE0 };
                int s = status[rnd(8)];
                m[i][0] = rnd(100) ? s | (rnd(8) ? 0 : rnd(16)) : rnd(256);
                m[i][1] = s == 0xB0 ? (rnd(4) ? 64 : (rnd(2) ? 120 + rnd(8) : rnd(128))) : (rnd(3) ? 36 + rnd(60) : rnd(128));
                m[i][2] = rnd(10) ? rnd(128) : (rnd(2) ? 0 : 127);
                if (!rnd(200)) { m[i][1] = rnd(256); m[i][2] = rnd(256); }
            }
            send(a, n, m, block);
        }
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
                static const char *bad = "knots1;model=999;voices=-5;timbre=nan;color=inf;coarse=-inf;coarse=nan;scale=1e30;"
                    "bits=-1e30;lfo8_dest=1e30;lfo9_dest=1;velocity=1e39;lfo1_dest=1e30;lfo99_dest=1;lfo0_speed=5;"
                    "lfo2_speed=nan;lfo3_amount=1e20;lfo4_shape=-1;lfo5_mode=77;;=;x=;=3;lfo;lfo1_;volume=99999;fine=-1e9;"
                    "attack=99;decay=nan;root=44;rate=nan;hold=1;play=1;";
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
