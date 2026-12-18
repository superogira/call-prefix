#include "app_api.h"
#include "lookup.h"

#define LABEL_LINE_MAX 20u
#define LABEL_BYTES (2u * LABEL_LINE_MAX + 2u)
#define BOLD_CHARS (128u / 7u)  /* Small bold font: six pixels plus spacing. */
#define TICK_MS 20u
#define HOLD_MS 400u
#define TAP_MS 800u

static const char keypad[8][6] = {
    "ABC2", "DEF3", "GHI4", "JKL5", "MNO6", "PQRS7", "TUV8", "WXYZ9",
};

static void draw(const app_api_t *api, const char *prefix, unsigned cursor)
{
    char slots[12];
    for (unsigned i = 0; i < 3; ++i) {
        const unsigned p = i * 4u;
        slots[p] = i == cursor ? '[' : ' ';
        slots[p + 1] = prefix[i] ? prefix[i] : '_';
        slots[p + 2] = i == cursor ? ']' : ' ';
        slots[p + 3] = ' ';
    }
    slots[11] = '\0';

    api->display_clear();
    api->print_bold("CALLSIGN PREFIX", 0, 127, 0);
    api->draw_line(api->fb, 4, 9, 123, 9, true);
    api->print_bold(slots, 0, 127, 2);

    const int result = callsign_lookup(prefix);
    if (result >= 0) {
        char label[LABEL_BYTES];
        const uint16_t size = api->asset_read((uint16_t)result, label, sizeof(label));
        unsigned len = 0, split = 0;
        for (; len < size && label[len]; ++len) {
            if (label[len] == '|')
                label[len] = ' ';
            if (len <= BOLD_CHARS && label[len] == ' ')
                split = len;
        }
        if (!len || len == size || (len > BOLD_CHARS && (!split || len - split - 1 > BOLD_CHARS))) {
            api->print_bold("Data read error", 0, 127, 4);
        } else if (len <= BOLD_CHARS) {
            api->print_bold(label, 0, 127, 4);
        } else {
            label[split] = '\0';
            api->print_bold(label, 0, 127, 3);
            api->print_bold(&label[split + 1], 0, 127, 4);
        }
    } else if (result == CALLSIGN_EMPTY) {
        api->print_bold("Enter 1-3 chars", 0, 127, 4);
    } else if (result == CALLSIGN_AMBIGUOUS) {
        api->print_bold("Add another char", 0, 127, 4);
    } else if (result == CALLSIGN_NONE) {
        api->print_bold("Not allocated", 0, 127, 4);
    } else {
        api->print_bold("Invalid series", 0, 127, 4);
    }

    api->print_tiny("Arrows/Tap   Hold: digit", 4, 43, false, true);
    api->print_tiny("MENU: next *: del EXIT: back", 4, 50, false, true);
    api->blit_full();
}

static char step_char(char ch, int direction, unsigned cursor)
{
    if (direction > 0) {
        if (!ch)
            return 'A';
        if (ch == 'Z')
            return cursor == 2 ? 'A' : '0';
        return ch == '9' ? 'A' : (char)(ch + 1);
    }
    if (!ch || ch == 'A')
        return cursor == 2 ? 'Z' : '9';
    return ch == '0' ? 'Z' : (char)(ch - 1);
}

__attribute__((section(".text.entry"), used))
void app_main(const app_api_t *api)
{
    char prefix[4] = {0};
    unsigned cursor = 0;
    unsigned repeat = 0;
    uint32_t pressed_at = 0, tapped_at = 0;
    uint8_t pending = APP_KEY_INVALID;
    unsigned cycle = 0;
    bool digit_down = false, redraw = true;

    api->backlight_on();
    uint8_t previous = api->get_key();  /* Ignore the key that opened the app. */
    for (;;) {
        if (redraw) {
            draw(api, prefix, cursor);
            redraw = false;
        }

        const uint8_t key = api->get_key();
        const uint32_t now = api->ticks_ms();
        const int direction = api->nav_dir(key);
        bool activate = key != previous;
        uint8_t tap = APP_KEY_INVALID, digit = APP_KEY_INVALID;

        /* A tap begun before expiry stays in the current group until release. */
        const bool manual = activate && (direction || key == APP_KEY_MENU || key == APP_KEY_STAR);
        if (pending != APP_KEY_INVALID && !digit_down && !manual && now - tapped_at >= TAP_MS) {
            pending = APP_KEY_INVALID;
            if (cursor < 2) {
                ++cursor;
                redraw = true;
            }
        }

        if (activate) {
            repeat = direction ? 18u : 0u;
            if (digit_down && key == APP_KEY_INVALID) {
                if (now - pressed_at >= HOLD_MS)
                    digit = previous;
                else
                    tap = previous;
            }
            digit_down = key >= APP_KEY_2 && key <= APP_KEY_9;
            if (digit_down)
                pressed_at = now;
        } else if (digit_down && now - pressed_at >= HOLD_MS) {
            digit = key;
            digit_down = false;  /* Do not repeat the digit or tap on release. */
        } else if (repeat && --repeat == 0) {
            activate = true;
            repeat = 5u;
        }
        previous = key;

        if (activate && key == APP_KEY_EXIT)
            return;
        if (activate && key <= APP_KEY_1)
            digit = key;

        if (tap != APP_KEY_INVALID) {
            const char *group = keypad[tap - APP_KEY_2];
            if (tap == pending) {
                const char next = group[++cycle];
                if (!next || (cursor == 2 && next < 'A'))
                    cycle = 0;
            } else {
                if (pending != APP_KEY_INVALID && cursor < 2)
                    ++cursor;
                cycle = 0;
            }
            prefix[cursor] = group[cycle];
            pending = tap;
            tapped_at = now;
            redraw = true;
        } else if (digit != APP_KEY_INVALID) {
            unsigned pos = cursor;
            if (pending != APP_KEY_INVALID && pos < 2)
                ++pos;
            if (pos < 2) {
                prefix[pos] = (char)('0' + digit);
                cursor = pos + 1;
                pending = APP_KEY_INVALID;
                redraw = true;
            }
        } else if (activate && direction) {
            pending = APP_KEY_INVALID;
            prefix[cursor] = step_char(prefix[cursor], direction, cursor);
            redraw = true;
        } else if (activate && key == APP_KEY_MENU) {
            pending = APP_KEY_INVALID;
            cursor = cursor < 2 && prefix[cursor] ? cursor + 1 : 0;
            redraw = true;
        } else if (activate && key == APP_KEY_STAR) {
            pending = APP_KEY_INVALID;
            if (!prefix[cursor] && cursor)
                --cursor;
            for (unsigned i = cursor; i < 3; ++i)
                prefix[i] = '\0';
            redraw = true;
        }

        if (redraw && (activate || digit != APP_KEY_INVALID))
            api->backlight_on();
        api->backlight_update();
        api->delay_ms(TICK_MS);
    }
}
