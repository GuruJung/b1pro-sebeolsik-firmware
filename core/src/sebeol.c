#include "sebeol.h"
#include <string.h>

/* Notes still showed stray Escape input around 1 s on iPadOS 26.7.3.
 * Allow another 500 ms only for consecutive bare Esc after KO -> EN. */
enum { ESC_REPEAT_GUARD_MS = 1500 };

/* ANSI keyboard page, usages 4..56. 50 is the non-US # key. */


static const char ansi[] = "abcdefghijklmnopqrstuvwxyz1234567890     -=[]\\ ;'`,./";
static const char shifted[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ!@#$%^&*()     _+{}| :\"~<>?";

char sebeol_ascii(uint8_t u, bool shift) {
    if (u < 4 || u > 56 || (u >= 40 && u < 44) || u == 50) return 0;
    return (shift ? shifted : ansi)[u - 4];
}

sebeol_tap sebeol_key(char ch) {
    if (ch == ' ') return (sebeol_tap){B1_SPACE, false};
    for (int i=4; i<=56 && ch; ++i) {
        if (sebeol_ascii(i, false) == ch) return (sebeol_tap){i, false};
        if (sebeol_ascii(i, true) == ch) return (sebeol_tap){i, true};
    }
    return (sebeol_tap){0};
}

void sebeol_init(sebeol_state *s) { memset(s, 0, sizeof(*s)); }

/* Keep ownership until key-up, even when changing modes mid-chord. */
void sebeol_set_mode(sebeol_state *s, enum sebeol_mode mode) {
    if (mode != NATIVE) s->korean = mode == CONVERT_KO;
    s->mode = mode;
    s->esc_repeat_until = 0;
    s->sync_on_esc_up = false;
    s->phase = B1_EMPTY;
    s->pending = 0;
}
void sebeol_reset(sebeol_state *s) {
    sebeol_set_mode(s, NATIVE);
    s->korean = false;
    s->native_caps_down = false;
    s->esc_down = false;
}

void sebeol_toggle_mode(sebeol_state *s) {
    enum sebeol_mode language = s->korean ? CONVERT_KO : CONVERT_EN;
    sebeol_set_mode(s, s->mode == NATIVE ? language : NATIVE);
}

static void append(sebeol_output *o, sebeol_tap key) {
    if (!key.usage || o->count == B1_BATCH) { o->error = true; return; }
    o->taps[o->count++] = key;
}
static void emit(sebeol_output *o, char ch) { append(o, sebeol_key(ch)); }
static void drain(sebeol_state *s, sebeol_output *o) {
    if (s->pending) emit(o, s->pending);
    s->pending = 0;
}
sebeol_output sebeol_flush(sebeol_state *s) {
    sebeol_output o = {0};
    drain(s, &o);
    s->phase = B1_EMPTY;
    return o;
}

/* jamo role and target key are independent: initial k and final x
 * both become r, but only another initial k may form the next ㄲ. */
struct map { char input, first, second; enum sebeol_phase role; };
#define L(k,v) {k,v,0,B1_LEAD}
#define V(k,v) {k,v,0,B1_VOWEL}
#define T(k,v) {k,v,0,B1_TAIL}
#define P(k,v) {k,v,0,B1_OTHER}
static const struct map positions[] = {
    L('k','r'),L('h','s'),L('u','e'),L('y','f'),L('i','a'),L(';','q'),L('n','t'),
    L('j','d'),L('l','w'),L('o','c'),L('0','z'),L('\'','x'),L('p','v'),L('m','g'),
    V('f','k'),V('r','o'),V('6','i'),V('R','O'),V('t','j'),V('c','p'),V('e','u'),
    V('7','P'),V('v','h'),V('/','h'),V('4','y'),V('b','n'),V('9','n'),V('5','b'),
    V('g','m'),{'8','m','l',B1_VOWEL},V('d','l'),
    T('x','r'),T('F','R'),T('s','s'),{'S','s','g',B1_TAIL},T('A','e'),T('w','f'),
    {'D','f','r',B1_TAIL},{'C','f','a',B1_TAIL},{'V','f','g',B1_TAIL},T('z','a'),T('3','q'),
    {'X','q','t',B1_TAIL},T('q','t'),T('2','T'),T('a','d'),T('!','w'),T('Z','c'),
    T('E','z'),T('W','x'),T('Q','v'),T('1','g'),
    P('N','0'),P('M','1'),P('<','2'),P('>','3'),P('J','4'),P('K','5'),P('L','6'),
    P('U','7'),P('I','8'),P('O','9'),P('B','!'),P('G','/'),P('H','\''),
    P('P','>'),P('T',';'),P('Y','<')
};
static void decode(sebeol_state *s, char ch, sebeol_output *out) {
    struct map m = P(ch,ch);
    for (unsigned i=0; i<sizeof(positions)/sizeof(*positions); i++)
        if (positions[i].input == ch) { m=positions[i]; break; }

    if (s->pending && s->phase == m.role && s->pending == m.first && !m.second) {
        emit(out, m.first - 'a' + 'A');
        s->pending = 0;
        return;
    }
    drain(s, out);
    /* A trailing ㅅ in ㅄ or ㄳ must not eat the next syllable's initial. */
    bool may_double = (m.role==B1_LEAD && strchr("reqtw",m.first)) ||
                      (m.role==B1_TAIL && s->phase!=B1_TAIL && strchr("rt",m.first));
    if (may_double && !m.second) s->pending=m.first;
    else {
        emit(out,m.first);
        if (m.second) emit(out,m.second);
    }
    s->phase = m.role;
}

sebeol_output sebeol_process(sebeol_state *s, sebeol_input e) {
    sebeol_output o = {0};
    uint8_t *slot = &s->consumed[e.usage/8], bit = 1u << (e.usage%8);
    s->last_input = e.timestamp;
    if (e.action == CHANGE_HOST) { sebeol_reset(s); return o; }
    bool esc = e.action == TYPE_KEY && e.usage == B1_ESC;
    if (e.down && !esc) {
        s->sync_on_esc_up = false;
        s->esc_repeat_until = 0;
    }
    if (*slot & bit) {
        o.consume = true;
        if (!e.down) *slot &= (uint8_t)~bit;
        return o;
    }
    /* Keep Esc in the original language. The adapter sends the release
     * through stock HID before emitting the tap returned on key-up. */
    if (esc) {
        if (!e.down) {
            bool sync = s->sync_on_esc_up && !e.mods && s->mode != NATIVE;
            s->esc_down = s->sync_on_esc_up = false;
            if (sync) {
                bool from_korean = s->mode == CONVERT_KO;
                append(&o, (sebeol_tap){B1_LANG2,false});
                sebeol_set_mode(s, CONVERT_EN);
                /* Notes may insert the literal escape name during an IME
                 * switch. Bound the window to the first release only. */
                if (from_korean) s->esc_repeat_until = (uint64_t)e.timestamp + ESC_REPEAT_GUARD_MS;
            }
            return o;
        }
        if (s->esc_down) return o;
        s->esc_down = true;
        if (s->mode == NATIVE) return o;
        o = sebeol_flush(s);
        if (e.mods) return o;
        for (unsigned i=0; i<sizeof(s->consumed); i++)
            if (s->consumed[i]) return o;
        if (s->mode == CONVERT_EN && (uint64_t)e.timestamp < s->esc_repeat_until) {
            /* Keep ownership through release even across the deadline. */
            s->esc_down = false;
            *slot |= bit;
            o.consume = true;
            return o;
        }
        s->sync_on_esc_up = true;
        return o;
    }
    /* Native Caps passes through unchanged. Count one unmodified press,
     * even when a key repeats or Fn+H occurs before its release. */
    if (e.action == TYPE_KEY && e.usage == B1_CAPS &&
        (s->mode == NATIVE || s->native_caps_down)) {
        if (e.down && !s->native_caps_down && !e.mods) s->korean = !s->korean;
        s->native_caps_down = e.down;
        return o;
    }
    if (!e.down) return o;
    if (e.action == TOGGLE_MODE) {
        o=sebeol_flush(s);
        sebeol_toggle_mode(s);
    } else if (s->mode == NATIVE) return o;
    else if (e.action == CORRECT_LANGUAGE) {
        o=sebeol_flush(s);
        sebeol_set_mode(s, s->mode==CONVERT_KO ? CONVERT_EN : CONVERT_KO);
    } else if (e.usage==0xe1 || e.usage==0xe5) return o;
    else if (e.mods & ~B1_SHIFT || e.usage>=0xe0) return sebeol_flush(s);
    else if ((e.usage==B1_CAPS && !e.mods) || (e.usage==B1_SPACE && e.mods)) {
        o=sebeol_flush(s);
        append(&o,(sebeol_tap){B1_CAPS,false});
        sebeol_set_mode(s, s->mode==CONVERT_KO ? CONVERT_EN : CONVERT_KO);
    } else if (s->mode==CONVERT_EN) return o;
    else if (e.usage==B1_BSPC && s->pending) {
        s->pending=0;
        s->phase=B1_EMPTY;
    } else {
        char ch = sebeol_ascii(e.usage, (e.mods & B1_SHIFT)!=0);
        if (!ch || ch==' ') return sebeol_flush(s);
        decode(s,ch,&o);
    }
    *slot |= bit;
    o.consume=true;
    if (o.error) { o.count=0; sebeol_reset(s); }
    return o;
}
