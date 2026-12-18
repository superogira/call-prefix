#ifndef CALLSIGN_LOOKUP_H
#define CALLSIGN_LOOKUP_H

#include <stdint.h>

/* Nonnegative results are offsets into the packed string asset. */
enum {
    CALLSIGN_NONE = -1,
    CALLSIGN_AMBIGUOUS = -2,
    CALLSIGN_EMPTY = -3,
    CALLSIGN_INVALID = -4,
};

int callsign_lookup(const char *prefix);

#endif
