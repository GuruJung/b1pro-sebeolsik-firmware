/* Input router immediately before the stock hid_listener and keymap. */
#include <zephyr/kernel.h>
#include <zephyr/init.h>
#include <zephyr/sys/atomic.h>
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
/* KEY_PRESS propagates the position timestamp to its keycode event. */
static int64_t esc_at = -1;
BUILD_ASSERT(B1_LANG2 == HID_USAGE_KEY_KEYBOARD_LANG2);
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
    esc_at = -1;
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

static void recover_release(void) {
    if (resend_current()) {
        retries=3;
        k_work_reschedule(&recovery,K_MSEC(25));
    }
}

/* The stock HID listener discards the endpoint result. Observe only the
 * synchronous report on the thread forwarding a standalone Esc under lock.
 * Do not intercept or change the result of any other sender. */
static atomic_ptr_t esc_sender;
static bool esc_reported, esc_failed;
int __real_zmk_endpoints_send_report(uint16_t page);
int __wrap_zmk_endpoints_send_report(uint16_t page) {
    int result = __real_zmk_endpoints_send_report(page);
    if (page == HID_USAGE_KEY && atomic_ptr_get(&esc_sender) == k_current_get() &&
        !k_is_in_isr()) {
        esc_reported = true;
        if (result) esc_failed = true;
    }
    return result;
}

/* ZMK_EVENT_RELEASE transfers ownership to all remaining listeners. */
static bool forward_esc(const zmk_event_t *eh, bool down) {
    int original = target;
    esc_reported = esc_failed = false;
    atomic_ptr_set(&esc_sender,k_current_get());
    int result = ZMK_EVENT_RELEASE(eh);
    atomic_ptr_set(&esc_sender,NULL);
    if (original != target || original != destination()) return false;
    bool pressed = zmk_hid_keyboard_is_pressed(B1_ESC);
    if (!down && !pressed && (esc_failed || !esc_reported)) recover_release();
    return !result && esc_reported && !esc_failed && pressed == down;
}

static bool consumer_held(void) {
    const struct zmk_hid_consumer_report *report = zmk_hid_get_consumer_report();
    for (size_t i=0; i<ARRAY_SIZE(report->body.keys); i++)
        if (report->body.keys[i]) return true;
    return false;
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
        /* Keep the physical Shift side stable across key-down and key-up.
         * Synthesize left Shift only when the layout needs a new modifier. */
        uint8_t held_shift = zmk_hid_get_explicit_mods() & B1_SHIFT;
        zmk_hid_masked_modifiers_set(B1_SHIFT);
        zmk_hid_implicit_modifiers_press(key.shift ? (held_shift ? held_shift : BIT(1)) : 0);
        int down=zmk_hid_keyboard_press(key.usage);
        if (down==0) down=zmk_endpoints_send_report(HID_USAGE_KEY);
        zmk_hid_keyboard_release(key.usage);
        zmk_hid_implicit_modifiers_release();
        zmk_hid_masked_modifiers_clear();
        if (destination()!=target) return false;
        int up=zmk_endpoints_send_report(HID_USAGE_KEY);
        /* The first attempt consumes kb_changed(). Retry the actual
         * released report directly through the vendor transport. */
        if (up && destination()==target) recover_release();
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

/* Position, expected unmodified base key, and ownership bit on the 071A.
 * A Launcher remap of either layer always takes priority. */
enum fn_slot { MODE, CORRECT, PROBE_1, PROBE_2 };
static bool shortcut(uint8_t pos, enum fn_slot slot, uint8_t usage) {
    uint8_t layer=zmk_keymap_highest_layer_active();
    if (layer!=1 && layer!=3) return false;
    struct zmk_behavior_binding *fn=get_zmk_keymap(layer,pos);
    struct zmk_behavior_binding *base=get_zmk_keymap(layer-1,pos);
    bool available=fn && base && fn->behavior_dev && base->behavior_dev &&
           !strcmp(fn->behavior_dev,"TRANS") && !strcmp(base->behavior_dev,"KEY_PRESS") &&
           base->param1 == ZMK_HID_USAGE(HID_USAGE_KEY, usage);
    uint8_t bit=BIT(2*slot+(layer==3));
    if (available) b1_launcher_conflicts &= ~bit;
    else {
        b1_launcher_conflicts |= bit;
        printk("B1 Launcher conflict: layer %u position %u disabled\n",layer,pos);
    }
    return available;
}

static int handle(const zmk_event_t *eh) {
    if (as_zmk_endpoint_changed(eh)) { reset_target(); return ZMK_EV_EVENT_BUBBLE; }
    if (target!=destination()) reset_target();
    if (generated_ble && !k_msgq_num_used_get(&zmk_hog_keyboard_msgq)) generated_ble=false;
    const struct zmk_position_state_changed *pos=as_zmk_position_state_changed(eh);
    if (pos) {
        /* Fn and layer bindings need not emit a keycode. */
        if (pos->state && pos->position != 0) {
            state.sync_on_esc_up = false;
            state.esc_repeat_until = 0;
        }
        if (pos->position == 0) {
            esc_at = -1;
            uint8_t layer = zmk_keymap_highest_layer_active();
            if (pos->state && state.mode != NATIVE && (layer == 0 || layer == 2)) {
                struct zmk_behavior_binding *binding = get_zmk_keymap(layer,0);
                if (binding && binding->behavior_dev &&
                    !strcmp(binding->behavior_dev,"KEY_PRESS") &&
                    binding->param1 == ZMK_HID_USAGE(HID_USAGE_KEY,B1_ESC))
                    esc_at = pos->timestamp;
            }
            return ZMK_EV_EVENT_BUBBLE;
        }
        enum fn_slot slot;
        uint8_t usage;
        switch (pos->position) {
        case 48: slot=MODE; usage=11; break;
        case 42: slot=CORRECT; usage=B1_CAPS; break;
#ifdef CONFIG_B1_LANG_PROBE
        case 39: slot=PROBE_1; usage=47; break;
        case 40: slot=PROBE_2; usage=48; break;
#endif
        default: return ZMK_EV_EVENT_BUBBLE;
        }
        uint8_t bit=BIT(slot);
        if (fn_owned & bit) {
            if (!pos->state) fn_owned &= ~bit;
            return ZMK_EV_EVENT_HANDLED;
        }
        if (!pos->state || (slot!=MODE && state.mode==NATIVE) ||
            zmk_hid_get_explicit_mods() || !shortcut(pos->position,slot,usage))
            return ZMK_EV_EVENT_BUBBLE;
        fn_owned |= bit;
        if (!send_taps(sebeol_flush(&state))) sebeol_reset(&state);
        else if (slot==MODE) sebeol_toggle_mode(&state);
        else if (slot==CORRECT)
            sebeol_set_mode(&state,state.mode==CONVERT_KO?CONVERT_EN:CONVERT_KO);
#ifdef CONFIG_B1_LANG_PROBE
        else {
            /* Observe host behavior without assuming what LANG1/2 mean. */
            uint8_t lang=slot==PROBE_1 ? HID_USAGE_KEY_KEYBOARD_LANG1 : HID_USAGE_KEY_KEYBOARD_LANG2;
            if (!send_taps((sebeol_output){.taps={{lang,false}},.count=1}))
                sebeol_reset(&state);
        }
#endif
        return ZMK_EV_EVENT_HANDLED;
    }
    const struct zmk_keycode_state_changed *ev=as_zmk_keycode_state_changed(eh);
    if (!ev) return ZMK_EV_EVENT_BUBBLE;
    if (ev->state && (ev->usage_page!=HID_USAGE_KEY || ev->keycode!=B1_ESC)) {
        state.sync_on_esc_up=false;
        state.esc_repeat_until=0;
    }
    if (ev->usage_page!=HID_USAGE_KEY || ev->keycode>255) {
        if (ev->state && !send_taps(sebeol_flush(&state))) sebeol_reset(&state);
        return ZMK_EV_EVENT_BUBBLE;
    }
    /* A macro or another key mapped to Esc must not switch languages.
     * A held ordinary key, NKRO bitmap or implicit modifier is also a chord. */
    bool bypass_esc = false;
    if (ev->state && ev->keycode == B1_ESC) {
        bypass_esc = esc_at < 0 || ev->timestamp != esc_at || fn_owned || consumer_held() ||
                     adapative_nkro.kb_keys_count || adapative_nkro.nkro_bits_count ||
                     zmk_hid_get_keyboard_report()->body.modifiers;
        esc_at = -1;
    }
    /* Preserve Fn assignments, including printable keys and Caps Lock. */
    if (ev->state && state.mode!=NATIVE &&
        (bypass_esc || (zmk_keymap_highest_layer_active() & 1))) {
        state.esc_repeat_until=0;
        if (!send_taps(sebeol_flush(&state))) sebeol_reset(&state);
        return ZMK_EV_EVENT_BUBBLE;
    }
    uint8_t mods=zmk_hid_get_explicit_mods() | ev->explicit_modifiers;
    if (ev->implicit_modifiers) mods |= 1; /* preserve stock shortcut behaviors */
    sebeol_output o=sebeol_process(&state,(sebeol_input){
        ev->keycode,mods,ev->state,TYPE_KEY,ev->timestamp});
    if (ev->keycode==B1_ESC && !o.consume) {
        if (ev->state && state.sync_on_esc_up) {
            /* Flush before the stock press. A failed flush must not eat Esc. */
            bool flushed = send_taps(o);
            if (!forward_esc(eh,true) || !flushed) sebeol_reset(&state);
            return ZMK_EV_EVENT_CAPTURED;
        }
        if (!ev->state && o.count) {
            if (!forward_esc(eh,false) || state.mode!=CONVERT_EN || !send_taps(o))
                sebeol_reset(&state);
            return ZMK_EV_EVENT_CAPTURED;
        }
    }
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
