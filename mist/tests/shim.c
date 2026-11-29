#include "engine.h"
__attribute__((visibility("default"))) const mpc_engine_t *test_engine(void) { return mpc_engine(); }
__attribute__((visibility("default"))) int test_changed(void *i, char *key, int len) { return mpc_engine_changed(i, key, len); }
