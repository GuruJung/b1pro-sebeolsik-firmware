#ifndef B1_SEBEOL_H
#define B1_SEBEOL_H
#include <stdint.h>
#include <stdbool.h>

enum sebeol_mode { NATIVE, CONVERT_KO, CONVERT_EN };
enum sebeol_action { TYPE_KEY, TOGGLE_MODE, CORRECT_LANGUAGE, CHANGE_HOST };
enum { B1_SHIFT=0x22, B1_CAPS=57, B1_SPACE=44, B1_BSPC=42, B1_BATCH=4 };

typedef struct {
    uint8_t usage, mods;
    bool down;
    enum sebeol_action action;
    int64_t timestamp;
} sebeol_input;

typedef struct { uint8_t usage; bool shift; } sebeol_tap;
typedef struct {
    sebeol_tap taps[B1_BATCH];
    uint8_t count;
    bool consume, error;
} sebeol_output;

enum sebeol_phase { B1_EMPTY, B1_LEAD, B1_VOWEL, B1_TAIL, B1_OTHER };
typedef struct {
    enum sebeol_mode mode;
    enum sebeol_phase phase;
    char pending;
    uint8_t consumed[32];
    int64_t last_input;
} sebeol_state;

void sebeol_init(sebeol_state *s);
void sebeol_reset(sebeol_state *s);
void sebeol_set_mode(sebeol_state *s, enum sebeol_mode mode);
sebeol_output sebeol_flush(sebeol_state *s);
sebeol_output sebeol_process(sebeol_state *s, sebeol_input event);
char sebeol_ascii(uint8_t usage, bool shift);
sebeol_tap sebeol_key(char ascii);
#endif
