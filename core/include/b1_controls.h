#ifndef B1_CONTROLS_H
#define B1_CONTROLS_H
#include <stdint.h>
#include <stdbool.h>
enum { B1_PLAIN_SYNC = 1, B1_AUTO = 2, B1_SECOND = 1000, B1_BLINK_MS = 150 };
enum b1_phase {
    B1_IDLE, B1_HOLD_ESC, B1_HOLD_L,
    B1_WAIT_CTRL_DOWN, B1_WAIT_CTRL_UP, B1_WAIT_ESC, B1_WAIT_LANG
};
typedef struct {
    enum b1_phase phase;
    int target;
    uint32_t generation;
    int64_t due;
} b1_alarm;

static inline bool b1_blocking(enum b1_phase p) {
    return p == B1_WAIT_CTRL_DOWN || p == B1_WAIT_CTRL_UP ||
           p == B1_WAIT_ESC || p == B1_WAIT_LANG;
}

/* Anchor each interval to completion of the previous report. Late work
 * must never shorten the Ctrl tap or the gap before Escape. */
static inline int64_t b1_deadline(enum b1_phase phase, int64_t now) {
    switch (phase) {
    case B1_WAIT_CTRL_DOWN:
    case B1_WAIT_ESC:     return now + 50;
    case B1_WAIT_CTRL_UP: return now + 30;
    case B1_IDLE:         return now;
    default:              return now + B1_SECOND;
    }
}
static inline bool b1_due(b1_alarm a, int target, uint32_t generation, int64_t now) {
    return a.phase != B1_IDLE && a.target == target &&
           a.generation == generation && now >= a.due;
}
static inline void b1_encode(uint8_t value, uint8_t record[3]) {
    record[0] = 1;
    record[1] = value;
    record[2] = value ^ 0xff;
}
static inline uint8_t b1_decode(const uint8_t record[3], int size) {
    if (size != 3 || record[0] != 1 || record[1] > 3 ||
        (record[1] ^ record[2]) != 0xff) return 0;
    return record[1];
}

enum b1_color { B1_DARK, B1_RED, B1_GREEN, B1_BLUE, B1_RESTORE };
static inline enum b1_color b1_frame(enum b1_color color, unsigned frame) {
    if (frame >= (color == B1_BLUE ? 7u : 5u)) return B1_RESTORE;
    return (frame & 1) ? color : B1_DARK;
}
#endif
