// Mist: what the engine side hands the module side. A stream of events, each an int32 type then its data: every call
// the engine made on its granular processor, in order, with the audio that went in and came out.
#ifndef MIST_COMPARE_COMMON_H_
#define MIST_COMPARE_COMMON_H_
#include <stdint.h>

enum EventType {
  EV_CASE = 1,        // int32 seed: a new case. The random generator is seeded, then the processor is made.
  EV_INIT,            // GranularProcessor::Init with the module's memory sizes
  EV_PREPARE,
  EV_MODE,            // int32 playback mode
  EV_QUALITY,         // int32 quality
  EV_PROCESS,         // int32 size, the Parameters as they were, size input frames, size output frames
};

#ifdef _WIN32   // Windows: standard input and output carry raw bytes, as elsewhere (no \r\n translation)
#include <fcntl.h>
#include <io.h>
#include <stdio.h>
static const int kBinaryStdio = _setmode(_fileno(stdin), _O_BINARY) + _setmode(_fileno(stdout), _O_BINARY);
#endif

#endif
