#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "app_api.h"

void app_main(const app_api_t *api);

#define IDLE APP_KEY_INVALID
#define MENU APP_KEY_MENU
#define UP APP_KEY_UP
#define DOWN APP_KEY_DOWN
#define ERASE APP_KEY_STAR
#define EXIT APP_KEY_EXIT
#define TAP(k) APP_KEY_##k, IDLE
#define TEN(k) k, k, k, k, k, k, k, k, k, k
#define HOLD(k) TEN(APP_KEY_##k), TEN(APP_KEY_##k), APP_KEY_##k, APP_KEY_##k, IDLE
#define SETTLE TEN(IDLE), TEN(IDLE), TEN(IDLE), TEN(IDLE)

static uint8_t assets[3840];
static unsigned asset_size;
static const uint8_t *keys;
static unsigned key_count, reads, frames, seen_at;
static const char *const *expected;
static char result[64], slots[12];
static const char *const *expected_slots;
static unsigned slot_at;
static uint32_t clock_ms;

static uint16_t asset_read(uint16_t offset, void *buf, uint16_t len)
{
    assert(offset < asset_size);
    if (len > asset_size - offset)
        len = (uint16_t)(asset_size - offset);
    memcpy(buf, assets + offset, len);
    return len;
}

static void noop(void) {}
static void clear(void) { result[0] = 0; }

static void line(app_fb_t fb, int16_t x, int16_t y, int16_t x2, int16_t y2, bool color)
{
    (void)fb;
    assert(x >= 0 && x2 < 128 && y >= 0 && y2 < 56 && color);
}

static void bold(const char *text, uint8_t start, uint8_t end, uint8_t row)
{
    assert(start <= end && end < 128 && row < 7 && strlen(text) * 7 <= end - start + 1u);
    if (row == 0)
        assert(strcmp(text, "CALLSIGN PREFIX") == 0);
    if (row == 2) {
        assert(strlen(text) == 11);
        slots[0] = text[1];
        slots[1] = text[5];
        slots[2] = text[9];
        slots[3] = text[0] == '[' ? '0' : text[4] == '[' ? '1' : '2';
        slots[4] = '\0';
    }
    if (row == 3)
        strcpy(result, text);
    if (row == 4) {
        if (result[0])
            strcat(result, "|");
        strcat(result, text);
    }
}

static void tiny(const char *text, uint8_t x, uint8_t y, bool status, bool color)
{
    assert(x + 4 * strlen(text) <= 128 && y + 6 <= 56 && !status && color);
    assert(y == 43 || y == 50);  /* Only control hints may use the tiny font. */
}

static void blit(void)
{
    ++frames;
    if (expected[seen_at] && strcmp(result, expected[seen_at]) == 0)
        ++seen_at;
    if (expected_slots && expected_slots[slot_at] && strcmp(slots, expected_slots[slot_at]) == 0)
        ++slot_at;
}

static uint8_t get_key(void)
{
    assert(reads < key_count);
    return keys[reads++];
}

static uint32_t ticks(void) { return clock_ms; }
static void delay(uint32_t ms) { assert(ms == 20); clock_ms += ms; }

static int8_t nav(uint8_t raw)
{
    return raw == UP ? 1 : raw == DOWN ? -1 : 0;
}

static void run(const uint8_t *keys_in, unsigned n, const char *const *wanted,
                const char *const *wanted_slots)
{
    const app_api_t api = {
        .display_clear = clear, .draw_line = line, .print_bold = bold,
        .print_tiny = tiny, .blit_full = blit, .get_key = get_key,
        .delay_ms = delay, .nav_dir = nav, .backlight_on = noop,
        .backlight_update = noop, .asset_read = asset_read, .ticks_ms = ticks,
    };
    keys = keys_in;
    key_count = n;
    reads = frames = seen_at = slot_at = 0;
    clock_ms = UINT32_MAX - 100u;  /* Exercise wraparound in timed sequences. */
    expected = wanted;
    expected_slots = wanted_slots;
    app_main(&api);
    assert(reads == key_count);
    if (expected[seen_at]) {
        fprintf(stderr, "Did not see UI result: %s (last result: %s)\n", expected[seen_at], result);
        assert(!expected[seen_at]);
    }
    if (expected_slots && expected_slots[slot_at]) {
        fprintf(stderr, "Did not see UI slots: %s (last slots: %s)\n", expected_slots[slot_at], slots);
        assert(!expected_slots[slot_at]);
    }
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    FILE *file = fopen(argv[1], "rb");
    assert(file);
    asset_size = (unsigned)fread(assets, 1, sizeof assets, file);
    assert(asset_size && !ferror(file) && fclose(file) == 0);

    const char *const empty[] = {"Enter 1-3 chars", NULL};
    const char *const thai[] = {"Enter 1-3 chars", "Thailand", NULL};

    /* Repeat 4 for H, then switch directly to 7 and cycle through PQRS. */
    const uint8_t hs[] = {MENU, MENU, IDLE, TAP(4), TAP(4), TAP(7), TAP(7), TAP(7), TAP(7), EXIT};
    run(hs, sizeof hs, thai, (const char *const[]){"___0", "G__0", "H__0", "HP_1", "HS_1", NULL});

    const uint8_t e2[] = {IDLE, TAP(3), TAP(3), HOLD(2), EXIT};
    run(e2, sizeof e2, thai, (const char *const[]){"E__0", "E2_2", NULL});
    assert(frames == 4);  /* No D/A on release of the long press or digit repeat. */

    const uint8_t e2_taps[] = {IDLE, TAP(3), TAP(3), TAP(2), TAP(2), TAP(2), TAP(2), SETTLE, EXIT};
    run(e2_taps, sizeof e2_taps, thai,
        (const char *const[]){"E__0", "EA_1", "EB_1", "EC_1", "E2_1", "E2_2", NULL});
    assert(frames == 8);

    /* Every letter group cycles through its own digit in the first slot. */
    const char *const groups[] = {"ABC2", "DEF3", "GHI4", "JKL5", "MNO6", "PQRS7", "TUV8", "WXYZ9"};
    for (unsigned k = 0; k < sizeof groups / sizeof *groups; ++k) {
        uint8_t presses[14] = {IDLE};
        char states[6][5];
        const char *wanted[7];
        unsigned len = (unsigned)strlen(groups[k]);
        for (unsigned i = 0; i <= len; ++i) {
            presses[1 + 2 * i] = (uint8_t)(APP_KEY_2 + k);
            presses[2 + 2 * i] = IDLE;
            memcpy(states[i], "___0", 5);
            states[i][0] = groups[k][i == len ? 0 : i];
            wanted[i] = states[i];
        }
        wanted[len + 1] = NULL;
        presses[2 * len + 3] = EXIT;
        run(presses, 2 * len + 4, empty, wanted);
        assert(frames == len + 2);
    }

    const uint8_t e7[] = {IDLE, TAP(3), TAP(3), HOLD(7), EXIT};
    run(e7, sizeof e7, (const char *const[]){"Bosnia and|Herzegovina", NULL}, NULL);

    const uint8_t a6[] = {IDLE, TAP(2), HOLD(6), EXIT};
    run(a6, sizeof a6, (const char *const[]){"United Arab|Emirates", NULL}, NULL);

    const uint8_t j8[] = {IDLE, TAP(5), HOLD(8), EXIT};
    run(j8, sizeof j8, (const char *const[]){"St Vincent and the|Grenadines", NULL}, NULL);

    /* Same key after timeout types a new character. Before timeout it cycles. */
    const uint8_t same[] = {IDLE, TAP(2), TAP(2), SETTLE, TAP(2), TAP(2), EXIT};
    run(same, sizeof same, empty, (const char *const[]){"A__0", "B__0", "B__1", "BA_1", "BB_1", NULL});

    /* A repeat started at 780 ms still cycles, even if released after 800 ms. */
    const uint8_t late_repeat[] = {IDLE, TAP(2), TEN(IDLE), TEN(IDLE), TEN(IDLE),
                                   IDLE, IDLE, IDLE, IDLE, IDLE, IDLE, IDLE, IDLE,
                                   APP_KEY_2, APP_KEY_2, IDLE, EXIT};
    run(late_repeat, sizeof late_repeat, empty, (const char *const[]){"A__0", "B__0", NULL});
    assert(frames == 3);

    /* MENU arriving exactly at expiry moves once, not to the third slot. */
    const uint8_t menu_edge[] = {IDLE, TAP(2), TEN(IDLE), TEN(IDLE), TEN(IDLE),
                                 IDLE, IDLE, IDLE, IDLE, IDLE, IDLE, IDLE, IDLE, IDLE,
                                 MENU, EXIT};
    run(menu_edge, sizeof menu_edge, empty, (const char *const[]){"A__0", "A__1", NULL});
    assert(frames == 3);

    const uint8_t split[] = {IDLE, HOLD(3), TAP(3), TAP(2), HOLD(7), APP_KEY_0,
                             ERASE, IDLE, ERASE, IDLE, ERASE, EXIT};
    run(split, sizeof split, (const char *const[]){"Add another char", "Eswatini",
                                                 "Add another char", "Enter 1-3 chars", NULL},
        (const char *const[]){"3__1", "3D_1", "3DA2", "3D_2", "3__1", "___0", NULL});
    assert(frames == 7);  /* Held 7 and direct 0 must not change slot 3. */

    const uint8_t manual[] = {IDLE, TAP(4), UP, MENU, TAP(7), ERASE, APP_KEY_1,
                              APP_KEY_0, TAP(9), TAP(9), TAP(9), TAP(9), TAP(9), EXIT};
    run(manual, sizeof manual, empty, (const char *const[]){"G__0", "H__0", "H__1", "HP_1",
                      "H__1", "H1_2", "H1W2", "H1X2", "H1Y2", "H1Z2", "H1W2", NULL});

    const uint8_t blank[] = {EXIT, EXIT, APP_KEY_PTT, APP_KEY_2, APP_KEY_3, IDLE, EXIT};
    run(blank, sizeof blank, empty, (const char *const[]){"___0", "D__0", NULL});
    assert(frames == 2);  /* No synthetic 2 tap from a raw key change. */

    /* Holding an arrow does not change slots; the first repeat is after 360 ms. */
    uint8_t held[22];
    held[0] = IDLE;
    for (unsigned i = 1; i < sizeof held - 1; ++i)
        held[i] = DOWN;
    held[sizeof held - 1] = EXIT;
    run(held, sizeof held, empty, (const char *const[]){"___0", "9__0", "8__0", NULL});
    assert(frames == 3);
    puts("UI: held launch key, digit and arrow editing, ambiguity, erase, repeat, PTT ignored, and EXIT passed");
    return 0;
}
