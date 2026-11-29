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
static float IL[128], IR[128], L[128], R[128];
static void run(AEffect *a, int blocks) {
    float *in[2] = { IL, IR }, *out[2] = { L, R };
    while (blocks--) a->pr(a, in, out, 128);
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
    CHECK(a->npar == NPARAMS && a->ni == 2 && a->no == 2 && a->uid == PLUG_UID, "the right plugin: %d params %d in", a->npar, a->ni);
    CHECK(a->d(a, 35, 0, 0, 0, 0) == 1, "category: effect");
    int quality = find(a, "Quality"), buffer = find(a, "Buffer"), freeze = find(a, "Freeze"), seed = find(a, "Seed");
    int seed_mode = find(a, "Seed Mode"), size = find(a, "Size"), lfo = find(a, "LFO 12 Mode");
    run(a, 100);
    /* a quality or buffer change lets go of Freeze and tells the host */
    a->setP(a, freeze, 1); run(a, 20);
    memset(told, 0, sizeof told);
    a->setP(a, size, 0.2f); run(a, 20);       /* anything else keeps it */
    CHECK(a->getP(a, freeze) == 1 && told[freeze] == 0, "Freeze stays through a knob");
    a->setP(a, quality, 1.0f / 3); run(a, 20);
    CHECK(a->getP(a, freeze) == 0 && told[freeze] == 1, "Freeze released and reported (%g %g)", a->getP(a, freeze), told[freeze]);
    a->setP(a, freeze, 1); run(a, 20); memset(told, 0, sizeof told);
    a->setP(a, buffer, 1); run(a, 20);
    CHECK(a->getP(a, freeze) == 0 && told[freeze] == 1, "Freeze released going to Mono");
    /* the SEED button springs back, and tapping it lets go of the latch */
    CHECK(a->getP(a, seed_mode) == 0, "latched to start");
    memset(told, 0, sizeof told);
    a->setP(a, seed, 1);
    CHECK(a->getP(a, seed) == 1, "SEED lit");
    run(a, 120);
    CHECK(a->getP(a, seed) == 0 && told[seed] == 1, "SEED released and reported (%g %g)", a->getP(a, seed), told[seed]);
    CHECK(a->getP(a, seed_mode) == 1 && told[seed_mode] == 2, "Seed mode now Gated and reported (%g %g)",
          a->getP(a, seed_mode), told[seed_mode]);
    /* the labels follow Size into delay mode and back */
    int view = find(a, "View"), vd = find(a, "View Density");
    memset(told, 0, sizeof told);
    a->setP(a, size, 1.0f); run(a, 20);
    CHECK(a->getP(a, view) == 1 && told[view] == 2, "delay labels reported (%g %g)", a->getP(a, view), told[view]);
    CHECK(told[vd] != 0, "Density's label reported");
    a->setP(a, size, 0.5f); run(a, 20);
    CHECK(a->getP(a, view) == 0 && told[view] == 1, "and back (%g %g)", a->getP(a, view), told[view]);
    /* captions follow the mode buttons */
    char s[64] = "";
    a->setP(a, lfo, 0.5f); run(a, 4);
    a->d(a, 7, find(a, "LFO 12 Speed Mode"), 0, s, 0);
    CHECK(!strcmp(s, "DIVISION"), "caption '%s'", s);
    /* an odd host block size */
    float *in[2] = { IL, IR }, *out[2] = { L, R };
    for (int i = 0; i < 1000; i++) a->pr(a, in, out, 1 + i % 127);
    a->d(a, 12, 0, 0, 0, 0);
    a->d(a, 1, 0, 0, 0, 0);
    printf("host_extra: %s\n", fails ? "FAILED" : "passed");
    return fails != 0;
}
