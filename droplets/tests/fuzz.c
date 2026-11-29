/* Hammers the effect through its VST2 interface the way an unlucky session would: random knobs and options, any
 * input, odd block sizes, transport starts, stops, jumps and tempo changes, saved states restored and damaged ones
 * loaded, and a second instance alongside.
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

static int find(AEffect *a, const char *name) {
    for (int i = 0; i < a->npar; i++) {
        char s[64] = "";
        a->d(a, 8, i, 0, s, 0);
        if (!strcmp(s, name)) return i;
    }
    printf("FAIL no parameter %s\n", name);
    exit(1);
}

/* Every quality and buffer setting with the eight knobs at each combination of their ends, the attenuverters at
 * theirs, LFOs (audio rate among them) on every destination, Freeze and SEED, and input at full scale. */
static int corners(void) {
    AEffect *a = VSTPluginMain(host);
    a->d(a, 0, 0, 0, 0, 0);
    a->d(a, 12, 0, 1, 0, 0);
    static float L[128], R[128], IL[128], IR[128];
    float *in[2] = { IL, IR }, *out[2] = { L, R };
    static const char *knob[8] = { "Density", "Time", "Pitch", "Size", "Shape", "Feedback", "Dry Wet", "Reverb" };
    int k[8], att[8], lfo[12][6];
    for (int i = 0; i < 8; i++) {
        char s[64];
        k[i] = find(a, knob[i]);
        snprintf(s, sizeof s, "%s Atten", knob[i]);
        att[i] = find(a, s);
    }
    static const char *field[6] = { "Destination", "Shape", "Mode", "Pitch Follow", "Speed", "Amount" };
    for (int l = 0; l < 12; l++)
        for (int f = 0; f < 6; f++) {
            char s[64];
            snprintf(s, sizeof s, "LFO %d %s", l + 1, field[f]);
            lfo[l][f] = find(a, s);
        }
    int quality = find(a, "Quality"), buffer = find(a, "Buffer"), freeze = find(a, "Freeze"), seed = find(a, "Seed");
    int mode = find(a, "Seed Mode"), input = find(a, "Input Level"), output = find(a, "Output Level");
    int root = find(a, "Root Note");
    long cases = 0, nonfinite = 0, frame = 0;
    double peak = 0;
    for (int q = 0; q < 8; q++) {
        a->setP(a, quality, (q / 2) / 3.0f);
        a->setP(a, buffer, q & 1);
        for (int ends = 0; ends < 256; ends++)
            for (int rest = 0; rest < 3; rest++) {
                for (int i = 0; i < 8; i++) a->setP(a, k[i], (ends >> i) & 1);
                if (rest == 2) for (int i = 0; i < 8; i++) if (rnd(3) == 0) a->setP(a, k[i], rndf());
                for (int i = 0; i < 8; i++) a->setP(a, att[i], rest == 0 ? 1.0f : (rest == 1 ? (float)((ends >> (7 - i)) & 1) : rndf()));
                for (int l = 0; l < 12; l++) {
                    a->setP(a, lfo[l][0], rest == 1 && l >= 10 ? 0.0f : (1 + (l + ends) % 10) / 10.0f);
                    a->setP(a, lfo[l][1], rest == 0 ? 0.5f : ((l + ends) % 5) / 4.0f);
                    a->setP(a, lfo[l][2], rest == 0 ? 1.0f : (rest == 1 ? 0.5f : rnd(3) / 2.0f));
                    a->setP(a, lfo[l][3], l & 1);
                    a->setP(a, lfo[l][4], rest == 2 ? rndf() : ((ends >> 2) & 1));
                    a->setP(a, lfo[l][5], 1.0f);
                }
                a->setP(a, root, (ends >> 4) & 1);
                a->setP(a, input, ends % 5 == 0 ? 1.0f : 0.77f);
                a->setP(a, output, ends % 7 == 0 ? 1.0f : 0.833f);
                a->setP(a, mode, (ends + rest) & 1);
                a->setP(a, freeze, rest == 1 && (ends & 1));
                int blocks = ends % 64 == 0 ? 900 : 24;
                for (int b = 0; b < blocks; b++) {
                    if (b % 9 == 3) a->setP(a, seed, 1);
                    if (rest == 2 && b == blocks / 2) a->setP(a, freeze, rnd(2));
                    for (int i = 0; i < 128; i++, frame++) {
                        IL[i] = (frame / 50) & 1 ? 1.0f : -1.0f;
                        IR[i] = rest == 2 ? rnd(2001) / 1000.0f - 1.0f : IL[i] * 0.7f;
                    }
                    a->pr(a, in, out, 128);
                    for (int i = 0; i < 128; i++) {
                        nonfinite += !isfinite(L[i]) || !isfinite(R[i]);
                        if (fabs(L[i]) > peak) peak = fabs(L[i]);
                        if (fabs(R[i]) > peak) peak = fabs(R[i]);
                    }
                }
                cases++;
            }
        printf("corners: quality %d done\n", q);
        fflush(stdout);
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
    static float L[8192], R[8192], IL[8192], IR[8192];
    float *in[2] = { IL, IR }, *out[2] = { L, R };
    int kind = 0;
    int size = find(x[0], "Size"), quality = find(x[0], "Quality"), buffer = find(x[0], "Buffer");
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
            if ((p == quality || p == buffer) && rnd(4)) continue;
            a->setP(a, p, p == size && rnd(3) == 0 ? 1.0f : rndf());
        }
        if (rnd(300) == 0) for (int p = 0; p < a->npar; p++) a->setP(a, p, rnd(2) ? 1.0f : 0.0f);   /* everything at an end */
        int block = rnd(10) ? 128 : (rnd(2) ? 1 + rnd(64) : 1 + rnd(4096));
        if (rnd(300) == 0) kind = rnd(5);     /* silence, noise, full-scale square, huge, tiny */
        for (int i = 0; i < block; i++) {
            IL[i] = kind == 0 ? 0.0f : kind == 1 ? rnd(2001) / 1000.0f - 1.0f : kind == 2 ? (i & 32 ? 1.0f : -1.0f)
                  : kind == 3 ? (rnd(2) ? 8.0f : -8.0f) : 1e-30f;
            IR[i] = rnd(3) ? IL[i] : -IL[i];
        }
        if (rnd(400) == 0) ti_flags = (rnd(2) ? 2 : 0) | (rnd(8) ? 1 << 9 : 0) | (rnd(8) ? 1 << 10 : 0);
        if (rnd(500) == 0) tempo = rnd(10) ? 20 + rnd(300) : (rnd(2) ? 0 : 999);
        if (rnd(500) == 0) ppq = rnd(10) ? rnd(100000) / 7.0 : (rnd(2) ? -4.0 : 1e7);
        ti[3] = ppq;
        ti[4] = tempo;
        a->pr(a, in, out, block);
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
                static const char *bad = "drop1;quality=999;channels=-5;density=nan;time=inf;pitch=-inf;pitch=nan;size=1e30;"
                    "shape=-1e30;lfo12_dest=1e30;lfo13_dest=1;att_pitch=1e39;lfo1_dest=1e30;lfo99_dest=1;lfo0_speed=5;"
                    "lfo2_speed=nan;lfo3_amount=1e20;lfo4_shape=-1;lfo5_mode=77;;=;x=;=3;lfo;lfo1_;input=99999;output=-1e9;"
                    "feedback=99;reverb=nan;root=1e12;seed=1;freeze=1;seed_mode=7;view=3;";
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
