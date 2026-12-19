// SPDX-License-Identifier: MIT
// Standalone 071A default layout. All input work runs on the system
// workqueue. Link changes can invalidate a pending hold from other threads.
#include <zephyr/kernel.h>
#include <zephyr/settings/settings.h>
#include <zmk/keymap.h>
#include "b1_controls.h"
#include "controls.h"

enum { MAC_ROW = 1, WIN_ROW = 2, WIN_LOCK = 4, HOLD_MS = 3000 };
#define RECORD "b1standalone/controls"
static uint8_t flags;
static atomic_t pending_control;
static int64_t due;
static void finish_hold(struct k_work *work);
static K_WORK_DELAYABLE_DEFINE(hold, finish_hold);
extern void b1_feedback(enum b1_color color);

struct request {
    void *dest;
    size_t size;
    int result;
};

static int read_exact(const char *suffix, size_t size, settings_read_cb read_value,
                      void *arg, void *context) {
    struct request *req = context;
    if (suffix && *suffix) return 0;
    req->result = -EIO;
    if (size == req->size && read_value(arg, req->dest, size) == size)
        req->result = 0;
    return 0;
}

int b1_read_setting(const char *key, void *dest, size_t size) {
    struct request req = {dest, size, -ENOENT};
    int err = settings_load_subtree_direct(key, read_exact, &req);
    return err ? err : req.result;
}

void b1_controls_load(void) {
    uint8_t data[3];
    flags = 0;
    if (!b1_read_setting(RECORD, data, sizeof(data)) && data[0] == 1 &&
        data[1] < 8 && (data[1] ^ data[2]) == 0xff)
        flags = data[1];
}

static int store(uint8_t value) {
    uint8_t data[] = {1, value, (uint8_t)~value};
    return settings_save_one(RECORD, data, sizeof(data));
}

void b1_controls_cancel(void) {
    atomic_clear(&pending_control);
    k_work_cancel_delayable(&hold);
}

int b1_controls_reset(void) {
    b1_controls_cancel();
    if (settings_delete(RECORD) && store(0) && settings_delete(RECORD))
        return -EIO;
    flags = 0;
    return 0;
}

// Select from the immutable default table. Keep the selection until
// release even if a long press swaps rows or the OS switch moves.
uint8_t b1_binding_layer(uint8_t layer, uint32_t position, bool pressed) {
    static bool swapped[13];
    if (!position || position > 12) return layer;
    if (pressed) swapped[position] = flags & (layer < 2 ? MAC_ROW : WIN_ROW);
    return layer ^ swapped[position];
}

// Consume both edges of the physical Win key before the HID modifier
// count changes. Never suppress an up belonging to a pre-lock press.
bool b1_block_win(uint8_t layer, uint32_t position, bool pressed) {
    static bool suppressed;
    if (position != 68) return false;
    if (pressed) suppressed = layer == 2 && (flags & WIN_LOCK);
    return suppressed;
}

static void finish_hold(struct k_work *work) {
    int bit = atomic_get(&pending_control);
    if (!bit || k_uptime_get() < due) return;
    if (zmk_keymap_highest_layer_active() != (bit == MAC_ROW ? 1 : 3) ||
        !atomic_cas(&pending_control, bit, 0)) return;
    uint8_t next = flags ^ bit;
    if (store(next)) {
        b1_feedback(B1_BLUE);
        return;
    }
    flags = next;
    b1_feedback(flags & bit ? B1_GREEN : B1_RED);
}

void b1_control_edge(bool win_lock, bool down) {
    static bool held[2];
    if (held[win_lock] == down) return;
    held[win_lock] = down;
    if (!down) {
        int bit = atomic_get(&pending_control);
        if ((bit == WIN_LOCK) == win_lock) b1_controls_cancel();
        return;
    }
    uint8_t layer = zmk_keymap_highest_layer_active();
    if (layer != 3 && (win_lock || layer != 1)) return;
    int bit = win_lock ? WIN_LOCK : (layer == 1 ? MAC_ROW : WIN_ROW);
    if (!atomic_cas(&pending_control, 0, bit)) return;
    due = k_uptime_get() + HOLD_MS;
    k_work_reschedule(&hold, K_MSEC(HOLD_MS));
}

#ifdef B1_TEST
void b1_test_hold_elapsed(void) {
    due = 0;
    finish_hold(NULL);
}
#endif
