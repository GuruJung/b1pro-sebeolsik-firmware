/* Input router immediately before the stock hid_listener and keymap. */
#include <zephyr/kernel.h>
#include <zephyr/init.h>
#include <string.h>
#include <zmk/event_manager.h>
#include <zmk/events/keycode_state_changed.h>
#include <zmk/events/endpoint_changed.h>
#include <zmk/events/position_state_changed.h>
#include <zmk/hid.h>
#include <zmk/endpoints.h>
#include <dt-bindings/zmk/hid_usage_pages.h>
#include "sebeol.h"

#include <zmk/behavior.h>
#include <zmk/keymap.h>
extern struct zmk_behavior_binding *get_zmk_keymap(uint8_t layer, uint8_t pos);


static sebeol_state state;
static bool enabled;
static uint8_t fn_owned;
static int target = -1;
static bool generated_ble;
static int64_t deadline;
static uint8_t retries;
static void retry_release(struct k_work *work);
static K_WORK_DELAYABLE_DEFINE(recovery, retry_release);
/* One bit per layer pair and shortcut. Kept in RAM for debug probes. */
volatile uint8_t b1_launcher_conflicts;
static K_MUTEX_DEFINE(lock);
static void idle(struct k_work *work);
static K_WORK_DELAYABLE_DEFINE(pending, idle);
extern struct zmk_adapative_nkro adapative_nkro;
extern int transport_send(struct zmk_hid_keyboard_report *report, uint8_t len);
extern struct k_msgq zmk_hog_keyboard_msgq;

static int destination(void) {
    int t = zmk_endpoints_selected().transport;
    return t == ZMK_TRANSPORT_BLE ? 10 + zmk_ble_active_profile_index() : t;
}

static void reset_target(void) {
    k_work_cancel_delayable(&pending);
    retries=0;
    k_work_cancel_delayable(&recovery);
    if (generated_ble && k_msgq_num_used_get(&zmk_hog_keyboard_msgq))
        k_msgq_purge(&zmk_hog_keyboard_msgq);
    generated_ble = false;
    sebeol_reset(&state);
    target = destination();
}

/* The vendor fork does not raise the normal BLE profile event. Intercept
 * the public switch requests before a different bond can receive old taps. */
#ifndef B1_TEST
int __real_zmk_ble_prof_select(uint8_t index);
int __real_zmk_ble_prof_pair_start(uint8_t index);
static void switching(uint8_t index, bool pairing) {
    k_mutex_lock(&lock, K_FOREVER);
    if (target >= 10 && index < 3 && (pairing || target != 10 + index))
        reset_target();
    k_mutex_unlock(&lock);
}
int __wrap_zmk_ble_prof_select(uint8_t index) {
    switching(index,false);
    return __real_zmk_ble_prof_select(index);
}
int __wrap_zmk_ble_prof_pair_start(uint8_t index) {
    switching(index,true);
    return __real_zmk_ble_prof_pair_start(index);
}
#endif

static int resend_current(void) {
    return transport_send(zmk_hid_get_keyboard_report(),CONFIG_ZMK_HID_KEYBOARD_REPORT_SIZE+3);
}

static void retry_release(struct k_work *work) {
    ARG_UNUSED(work);
    k_mutex_lock(&lock,K_FOREVER);
    if (target!=destination()) reset_target();
    else if (retries) {
        --retries;
        if (!resend_current()) retries=0;
        else if (retries) k_work_reschedule(&recovery,K_MSEC(50));
    }
    k_mutex_unlock(&lock);
}

/* Each tap is fully released before the next one. No synthetic event
 * re-enters the keymap. Never steal a key that another behavior is holding. */
static bool send_taps(sebeol_output out) {
    if (out.error) return false;
    if (!out.count) return true;
    if (target >= 10 && (!zmk_ble_is_connected() ||
        k_msgq_num_free_get(&zmk_hog_keyboard_msgq) < 2 * out.count + 2)) return false;
    /* The fork only checks the bitmap when NKRO is active. Do not
     * modify either report if all six slots are occupied. */
    if (adapative_nkro.nkro_bits_count ||
        adapative_nkro.kb_keys_count>=CONFIG_ZMK_HID_KEYBOARD_REPORT_SIZE) return false;
    for (int i=0; i<out.count; i++) {
        sebeol_tap key=out.taps[i];
        if (destination()!=target || target==ZMK_TRANSPORT_NONE ||
            zmk_hid_keyboard_is_pressed(key.usage)) return false;
        if (target>=10) generated_ble=true;
        zmk_hid_masked_modifiers_set(B1_SHIFT);
        zmk_hid_implicit_modifiers_press(key.shift ? 2 : 0);
        int down=zmk_hid_keyboard_press(key.usage);
        if (down==0) down=zmk_endpoints_send_report(HID_USAGE_KEY);
        zmk_hid_keyboard_release(key.usage);
        zmk_hid_implicit_modifiers_release();
        zmk_hid_masked_modifiers_clear();
        if (destination()!=target) return false;
        int up=zmk_endpoints_send_report(HID_USAGE_KEY);
        /* The first attempt consumes kb_changed(). Retry the actual
         * released report directly through the vendor transport. */
        if (up && destination()==target && resend_current()) {
            retries=3;
            k_work_reschedule(&recovery,K_MSEC(25));
        }
        if (down || up) return false;
    }
    return true;
}

static void idle(struct k_work *work) {
    ARG_UNUSED(work);
    k_mutex_lock(&lock,K_FOREVER);
    if (target != destination()) reset_target();
    else if (state.pending && k_uptime_get() >= deadline &&
             !send_taps(sebeol_flush(&state))) sebeol_reset(&state);
    k_mutex_unlock(&lock);
}

/* Only intercept the two untouched transparent slots on the 071A. */
static bool shortcut(uint8_t pos) {
    uint8_t layer=zmk_keymap_highest_layer_active();
    if (layer!=1 && layer!=3) return false;
    struct zmk_behavior_binding *fn=get_zmk_keymap(layer,pos);
    struct zmk_behavior_binding *base=get_zmk_keymap(layer-1,pos);
    bool available=fn && base && fn->behavior_dev && base->behavior_dev &&
           !strcmp(fn->behavior_dev,"TRANS") && !strcmp(base->behavior_dev,"KEY_PRESS") &&
           base->param1 == ZMK_HID_USAGE(HID_USAGE_KEY, (pos==48 ? 11 : B1_CAPS));
    uint8_t bit=BIT(layer-1+(pos==42));
    if (available) b1_launcher_conflicts &= ~bit;
    else {
        b1_launcher_conflicts |= bit;
        printk("B1 Launcher conflict: layer %u Fn+%s disabled\n",layer,pos==48?"H":"Caps");
    }
    return available;
}

static int handle(const zmk_event_t *eh) {
    if (as_zmk_endpoint_changed(eh)) { reset_target(); return ZMK_EV_EVENT_BUBBLE; }
    if (target!=destination()) reset_target();
    if (generated_ble && !k_msgq_num_used_get(&zmk_hog_keyboard_msgq)) generated_ble=false;
    const struct zmk_position_state_changed *pos=as_zmk_position_state_changed(eh);
    if (pos) {
        if (pos->position!=48 && pos->position!=42) return ZMK_EV_EVENT_BUBBLE;
        bool mode=pos->position==48;
        uint8_t bit=mode?1:2;
        if (fn_owned & bit) {
            if (!pos->state) fn_owned &= ~bit;
            return ZMK_EV_EVENT_HANDLED;
        }
        if (!pos->state || (!mode && state.mode==NATIVE) ||
            zmk_hid_get_explicit_mods() || !shortcut(pos->position)) return ZMK_EV_EVENT_BUBBLE;
        fn_owned |= bit;
        if (!send_taps(sebeol_flush(&state))) sebeol_reset(&state);
        else if (mode) sebeol_set_mode(&state,state.mode==NATIVE?CONVERT_KO:NATIVE);
        else sebeol_set_mode(&state,state.mode==CONVERT_KO?CONVERT_EN:CONVERT_KO);
        return ZMK_EV_EVENT_HANDLED;
    }
    const struct zmk_keycode_state_changed *ev=as_zmk_keycode_state_changed(eh);
    if (!ev) return ZMK_EV_EVENT_BUBBLE;
    if (ev->usage_page!=HID_USAGE_KEY || ev->keycode>255) {
        if (ev->state && !send_taps(sebeol_flush(&state))) sebeol_reset(&state);
        return ZMK_EV_EVENT_BUBBLE;
    }
    /* A Launcher assignment on Fn must remain an ordinary action even
     * if its payload happens to be a printable usage or Caps Lock. */
    if (ev->state && state.mode!=NATIVE && (zmk_keymap_highest_layer_active() & 1)) {
        if (!send_taps(sebeol_flush(&state))) sebeol_reset(&state);
        return ZMK_EV_EVENT_BUBBLE;
    }
    uint8_t mods=zmk_hid_get_explicit_mods() | ev->explicit_modifiers;
    if (ev->implicit_modifiers) mods |= 1; /* preserve stock shortcut behaviors */
    sebeol_output o=sebeol_process(&state,(sebeol_input){
        ev->keycode,mods,ev->state,TYPE_KEY,ev->timestamp});
    if (!send_taps(o)) sebeol_reset(&state);
    if (state.pending && ev->state) {
        deadline=k_uptime_get()+400;
        k_work_reschedule(&pending,K_MSEC(400));
    }
    return o.consume ? ZMK_EV_EVENT_HANDLED : ZMK_EV_EVENT_BUBBLE;
}

extern const struct zmk_listener zmk_listener_hid_listener;
static int route(const zmk_event_t *eh) {
    if (!enabled) return ZMK_EV_EVENT_BUBBLE;
    k_mutex_lock(&lock,K_FOREVER);
    int action=handle(eh);
    k_mutex_unlock(&lock);
    if (action==ZMK_EV_EVENT_HANDLED && as_zmk_keycode_state_changed(eh)) {
        /* Transfer ownership to the remainder of the vendor chain.
         * Only hid_listener is skipped. BLE/2.4G still see physical keys.
         * raise_after frees or transfers the event, so the outer dispatcher
         * must not free it again. The subscription is checked at init. */
        ZMK_EVENT_RAISE_AFTER(eh, hid_listener);
        return ZMK_EV_EVENT_CAPTURED;
    }
    return action;
}
ZMK_LISTENER(b1,route);
ZMK_SUBSCRIPTION(b1,zmk_keycode_state_changed);
ZMK_SUBSCRIPTION(b1,zmk_endpoint_changed);
ZMK_SUBSCRIPTION(b1,zmk_position_state_changed);

extern struct zmk_event_subscription __event_subscriptions_start[], __event_subscriptions_end[];
static int init_router(const struct device *unused) {
    ARG_UNUSED(unused);
    bool before=false;
#ifndef B1_TEST
    extern const struct zmk_listener zmk_listener_keymap;
    bool positions=false, position_ok=false;
#endif
    for (struct zmk_event_subscription *p=__event_subscriptions_start;
         p<__event_subscriptions_end;p++) {
#ifndef B1_TEST
        if (p->event_type==&zmk_event_zmk_position_state_changed) {
            if (p->listener==&zmk_listener_b1) positions=true;
            if (p->listener==&zmk_listener_keymap) position_ok=positions;
        }
#endif
        if (p->event_type!=&zmk_event_zmk_keycode_state_changed) continue;
        if (p->listener==&zmk_listener_b1) before=true;
        if (p->listener==&zmk_listener_hid_listener) { enabled=before; }
    }
#ifndef B1_TEST
    enabled=enabled && position_ok;
#endif
    return enabled?0:-EINVAL;
}
SYS_INIT(init_router, APPLICATION, CONFIG_APPLICATION_INIT_PRIORITY);
