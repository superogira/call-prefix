#include "lookup.h"

struct callsign_range {
    uint16_t first;
    uint16_t last;
    uint16_t label;
};

#include "ranges.inc"

static int rank(char ch)
{
    if (ch >= 'a' && ch <= 'z')
        ch = (char)(ch - 'a' + 'A');
    if (ch >= 'A' && ch <= 'Z')
        return ch - 'A';
    if (ch >= '0' && ch <= '9')
        return ch - '0' + 26;
    return -1;
}

int callsign_lookup(const char *prefix)
{
    if (!prefix)
        return CALLSIGN_INVALID;
    if (!*prefix)
        return CALLSIGN_EMPTY;

    /* A short query spans all completions in Appendix 42 series notation. */
    const int a = rank(prefix[0]);
    if (a < 0)
        return CALLSIGN_INVALID;
    unsigned low = (unsigned)a * (36u * 26u);
    unsigned high = low + (36u * 26u - 1u);
    if (prefix[1]) {
        const int b = rank(prefix[1]);
        if (b < 0)
            return CALLSIGN_INVALID;
        low += (unsigned)b * 26u;
        high = low + 25u;
        if (prefix[2]) {
            const int c = rank(prefix[2]);
            if (c < 0 || c >= 26 || prefix[3])
                return CALLSIGN_INVALID;
            low += (unsigned)c;
            high = low;
        }
    }

    /* Find the first interval with an end at or beyond the query. */
    unsigned left = 0;
    unsigned right = sizeof(ranges) / sizeof(*ranges);
    while (left < right) {
        const unsigned mid = left + ((right - left) >> 1);
        if (ranges[mid].last < low)
            left = mid + 1;
        else
            right = mid;
    }

    int result = CALLSIGN_NONE;
    for (; left < sizeof(ranges) / sizeof(*ranges) && ranges[left].first <= high; ++left) {
        const int label = ranges[left].label;
        if (result >= 0 && result != label)
            return CALLSIGN_AMBIGUOUS;
        result = label;
    }
    return result;
}
