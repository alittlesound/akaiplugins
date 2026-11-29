// One line of settings per case; both programs read the same lines.
struct Case {
  int model, note, coarse, fine, timbre, color, attack, decay, vca, env_t, env_c, env_fm, bits, rate, drift, sig,
      flatten, scale, root, octave;
  unsigned seed;
};
static bool ReadCase(FILE* f, Case* c) {
  return fscanf(f, "%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %u", &c->model, &c->note, &c->coarse,
                &c->fine, &c->timbre, &c->color, &c->attack, &c->decay, &c->vca, &c->env_t, &c->env_c, &c->env_fm,
                &c->bits, &c->rate, &c->drift, &c->sig, &c->flatten, &c->scale, &c->root, &c->octave, &c->seed) == 21;
}
static const int kBlocks = 2000;               // half a second
static const int kStrike2 = 800;               // a second strike
static const int kMove = 1400;                 // the pitch moves, without a strike
static const unsigned kSerial = 0x2b7e1516u;
