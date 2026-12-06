// Alloy: what the engine side hands the module side. A stream of events, each an int32 type then its data: every
// call the engine made on its voice (elements::Part), in order, with what went in and came out.
#ifndef ALLOY_COMPARE_COMMON_H_
#define ALLOY_COMPARE_COMMON_H_
#include <stdint.h>

enum EventType {
  EV_CASE = 1,        // int32 seed: a new case. The random generator is seeded.
  EV_INIT,            // zeroed memory, then Part::Init
  EV_EASTER_EGG,      // int32 on
  EV_MODEL,           // int32 resonator model
  EV_PROCESS,         // int32 size, PerformanceState, Patch as they were, blow and strike input, main and aux output
};

#ifdef _WIN32   // Windows: standard input and output carry raw bytes, as elsewhere (no \r\n translation)
#include <fcntl.h>
#include <io.h>
#include <stdio.h>
static const int kBinaryStdio = _setmode(_fileno(stdin), _O_BINARY) + _setmode(_fileno(stdout), _O_BINARY);
#endif

#endif
