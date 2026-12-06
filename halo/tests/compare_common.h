// Halo: what the engine side hands the module side, block by block.
#ifndef HALO_COMPARE_COMMON_H_
#define HALO_COMPARE_COMMON_H_
#include <stdint.h>

const int kRecBlock = 24;

struct CaseHeader {      // one per case, then `blocks` records
  int32_t model, polyphony, seed, blocks;
};

struct Record {          // one block, as the engine passed it to the resonator, and what came out
  int32_t strum, internal_exciter, internal_strum, internal_note, chord;
  float tonic, note, fm;
  float structure, brightness, damping, position;
  float out[kRecBlock], aux[kRecBlock];
};

#ifdef _WIN32   // Windows: standard input and output carry raw bytes, as elsewhere (no \r\n translation)
#include <fcntl.h>
#include <io.h>
#include <stdio.h>
static const int kBinaryStdio = _setmode(_fileno(stdin), _O_BINARY) + _setmode(_fileno(stdout), _O_BINARY);
#endif

#endif
