/* What the screen needs from the wrapper and the engine together, through the VST2 interface. */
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
static float told[256];     /* the value last reported with audioMasterAutomate, + 1 (0: nothing) */
static intptr_t host(AEffect *e, int32_t op, int32_t i, intptr_t v, void *p, float o) {
    (void)e; (void)v; (void)p;
    if (op == 0 && i >= 0 && i < 256) told[i] = o + 1;
    if (op == 7) { ((int32_t *)&ti[8])[5] = ti_flags; return (intptr_t)ti; }
    return 0;
}


static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static float L[8192], R[8192];
static double loud;
static void run(AEffect *a, int blocks) {
    float *out[2] = { L, R };
    loud = 0;
    while (blocks--) {
        a->pr(a, 0, out, 128);
        for (int i = 0; i < 128; i++) if (fabs(L[i]) > loud) loud = fabs(L[i]);
    }
}
static void midi(AEffect *a, int status, int d1, int d2) {
    static ME e;
    static EV v;
    memset(&e, 0, sizeof e);
    e.type = 1;
    e.byteSize = 32;
    e.m[0] = status; e.m[1] = d1; e.m[2] = d2;
    v.n = 1;
    v.ev[0] = &e;
    a->d(a, 25, 0, 0, &v, 0);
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

/* What the screen needs from the wrapper and the engine together. */
int main(void) {
    AEffect *a = VSTPluginMain(host);
    a->d(a, 0, 0, 0, 0, 0);
    a->d(a, 12, 0, 1, 0, 0);
    CHECK(a->npar == NPARAMS && a->no == 2 && a->uid == PLUG_UID, "the right plugin: %d params", a->npar);
    CHECK(a->d(a, 35, 0, 0, 0, 0) == 2, "category: instrument");
    int play = find(a, "Play"), hold = find(a, "Hold"), lfo = find(a, "LFO 16 Mode");
    run(a, 100);
    CHECK(loud == 0, "silent before the first note");
    midi(a, 0x90, 60, 100); run(a, 40);
    CHECK(loud > 0.02, "a MIDI note is heard (%g)", loud);
    midi(a, 0x80, 60, 0); run(a, 40);
    /* the PLAY button plays and springs back */
    memset(told, 0, sizeof told);
    a->setP(a, play, 1);
    CHECK(a->getP(a, play) == 1, "play lit");
    run(a, 10);
    CHECK(loud > 0.02, "PLAY is heard (%g)", loud);
    run(a, 300);
    CHECK(a->getP(a, play) == 0 && told[play] == 1, "play released and reported (%g %g)", a->getP(a, play), told[play]);
    /* HOLD stays until All Sound Off, which the screen hears about */
    a->setP(a, hold, 1); run(a, 400);
    CHECK(a->getP(a, hold) == 1, "hold stays");
    memset(told, 0, sizeof told);
    midi(a, 0xB0, 120, 0); run(a, 20);
    CHECK(a->getP(a, hold) == 0 && told[hold] == 1, "HOLD released and reported (%g %g)", a->getP(a, hold), told[hold]);
    run(a, 20);
    CHECK(loud == 0, "silent after All Sound Off (%g)", loud);
    /* captions follow the mode buttons */
    char s[64] = "";
    a->setP(a, lfo, 0.5f); run(a, 4);
    a->d(a, 7, find(a, "LFO 16 Speed Mode"), 0, s, 0);
    CHECK(!strcmp(s, "DIVISION"), "caption '%s'", s);
    /* an odd host block size */
    float *out[2] = { L, R };
    midi(a, 0x90, 48, 90);
    for (int i = 0; i < 1000; i++) a->pr(a, 0, out, 1 + i % 127);
    a->d(a, 12, 0, 0, 0, 0);
    a->d(a, 1, 0, 0, 0, 0);
    printf("host_extra: %s\n", fails ? "FAILED" : "passed");
    return fails != 0;
}
