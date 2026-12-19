/* Input router immediately before the stock hid_listener and keymap. */
#include <zephyr/kernel.h>
#include <zephyr/init.h>
#include <zephyr/sys/atomic.h>
#include <string.h>
#include <zmk/event_manager.h>
#include <zmk/events/keycode_state_changed.h>
#include <zmk/events/endpoint_changed.h>
#include <zmk/events/activity_state_changed.h>
#include <zmk/events/position_state_changed.h>
#include <zmk/hid.h>
#include <zmk/endpoints.h>
#include <dt-bindings/zmk/hid_usage_pages.h>
#include "sebeol.h"
#include "b1_controls.h"
#ifdef B1_STANDALONE
#include "controls.h"
#endif

#include <zmk/behavior.h>
#include <zmk/keymap.h>
extern struct zmk_behavior_binding *get_zmk_keymap(uint8_t layer, uint8_t pos);


static sebeol_state state;
static bool enabled;
static uint8_t fn_owned;
/* KEY_PRESS propagates the position timestamp to its keycode event. */
static int64_t esc_at = -1, sync_up_at = -1;
static bool forwarding_esc;
static bool sync_held;
static bool ctrl_owned;
static bool usb_release_on_resume;
BUILD_ASSERT(HID_USAGE_KEY_KEYBOARD_LEFTCONTROL == 0xe0);
BUILD_ASSERT(B1_LANG2 == HID_USAGE_KEY_KEYBOARD_LANG2);
static int target = -1;
static bool generated_ble;
static int64_t deadline;
static uint8_t retries;
static atomic_val_t retry_ble_epoch;
static void retry_release(struct k_work *work);
static K_WORK_DELAYABLE_DEFINE(recovery, retry_release);
/* One bit per layer pair and shortcut. Kept in RAM for debug probes. */
#if !defined(B1_STANDALONE) || defined(B1_TEST)
volatile uint8_t b1_launcher_conflicts;
#endif
static K_MUTEX_DEFINE(lock);
static void idle(struct k_work *work);
static K_WORK_DELAYABLE_DEFINE(pending, idle);
extern struct zmk_adapative_nkro adapative_nkro;
extern int transport_send(struct zmk_hid_keyboard_report *report, uint8_t len);
extern struct k_msgq zmk_hog_keyboard_msgq;
extern struct k_msgq zmk_kscan_boot_msgq, zmk_kscan_msgq;

enum { BLE_BASE = 10, START_LIMIT_MS = 30000, POLL_MS = 100 };

static int destination(void) {
    int t = zmk_endpoints_selected().transport;
    return t == ZMK_TRANSPORT_BLE ? BLE_BASE + zmk_ble_active_profile_index() : t;
}

/* The fork does not emit a profile-changed event. A request can return
 * before the old connection drops. Poll only while a new destination is
 * pending, and never address the retiring bond. All state is under lock. */
static int last_target = -1;
static int requested = -1;
/* Wait only for the previous peer of a same-slot pairing. */
static atomic_t retiring_index = ATOMIC_INIT(-1);
static atomic_t presses;
static atomic_val_t start_presses;
static int64_t start_until;
static bool skip_start;
static uint8_t options;
static uint32_t generation;
static b1_alarm alarm_state;
static bool prefix;
static enum b1_phase setting_latched;
static atomic_t blocked;
static atomic_t ble_epoch;
static atomic_val_t alarm_ble_epoch;
static void complete(struct k_work *work);
static K_WORK_DELAYABLE_DEFINE(timer_work, complete);

static void disarm(void);

static void arm_phase(enum b1_phase phase) {
    int64_t now=k_uptime_get();
    alarm_state.phase=phase;
    alarm_state.due=b1_deadline(phase,now);
    int64_t delay=alarm_state.due-now;
    /* Do not round a 30/50 ms stage up to the dongle polling interval. */
    if (target==ZMK_TRANSPORT_24G && b1_blocking(phase)) delay=MIN(delay,POLL_MS);
    k_work_reschedule(&timer_work,K_MSEC(delay));
}

static void schedule_phase(enum b1_phase phase) {
    alarm_ble_epoch=atomic_get(&ble_epoch);
    alarm_state.target=target;
    alarm_state.generation=generation;
    atomic_set(&blocked,b1_blocking(phase));
    arm_phase(phase);
}

/* A disconnect can occur without an endpoint change (same BLE slot).
 * The callback cannot lock the input router. Wake the worker to recheck. */
static void ble_disconnected(int index) {
#ifdef B1_STANDALONE
    b1_controls_cancel();
#endif
    atomic_inc(&ble_epoch);
    atomic_cas(&retiring_index,index,-1);
    k_work_reschedule(&timer_work,K_NO_WAIT);
}

static void startup(struct k_work *work);
static K_WORK_DELAYABLE_DEFINE(start_work, startup);

#include <zmk/usb.h>
#include <zmk/events/usb_conn_state_changed.h>
#ifndef B1_TEST
#include <zephyr/bluetooth/gatt.h>

extern bool zmk_24g_is_connected(void);
extern struct bt_conn *destination_connection(void);
extern const struct bt_gatt_service_static hog_svc;
extern uint8_t sec_ready;

static void disconnected(struct bt_conn *conn, uint8_t reason) {
    ARG_UNUSED(reason);
    ble_disconnected(bt_conn_index(conn));
}
BT_CONN_CB_DEFINE(b1_connection) = { .disconnected = disconnected };

static void retire_active_peer(void) {
    struct bt_conn *conn = destination_connection();
    if (!conn) {
        /* The vendor flag alone cannot identify which peer is retiring. */
        skip_start = true;
        return;
    }
    atomic_set(&retiring_index, bt_conn_index(conn));
    struct bt_conn_info info;
    if (!bt_conn_get_info(conn, &info) && info.state == BT_CONN_STATE_DISCONNECTED)
        atomic_set(&retiring_index, -1);
    bt_conn_unref(conn);
}

static bool link_ready(void) {
    if (target == ZMK_TRANSPORT_USB) return zmk_usb_is_hid_ready();
    if (target == ZMK_TRANSPORT_24G) return zmk_24g_is_connected();
    if (target < BLE_BASE || !zmk_ble_is_connected() || !sec_ready) return false;
    struct bt_conn *conn = destination_connection();
    if (!conn) return false;
    /* Same non-NKRO keyboard characteristic as the pinned hog.c sender. */
    bool ready = bt_conn_get_security(conn) >= BT_SECURITY_L2 &&
                 bt_gatt_is_subscribed(conn, &hog_svc.attrs[5], BT_GATT_CCC_NOTIFY);
    bt_conn_unref(conn);
    return ready;
}
#else
extern bool b1_test_ready(void);
static void retire_active_peer(void) { atomic_set(&retiring_index, 0); }
#define link_ready b1_test_ready
#endif

static void cancel_start(void) {
    if (!start_until) return;
    start_until = 0;
    k_work_cancel_delayable(&start_work);
}

static void purge_generated(void) {
    if (generated_ble && k_msgq_num_used_get(&zmk_hog_keyboard_msgq))
        k_msgq_purge(&zmk_hog_keyboard_msgq);
    generated_ble = false;
}

static void clear_outgoing(void) {
#ifdef B1_STANDALONE
    b1_controls_cancel();
#endif
    cancel_start();
    purge_generated();
    disarm();
    usb_release_on_resume=false;
    generation++;
    prefix = false;
    k_work_cancel_delayable(&pending);
    retries=0;
    k_work_cancel_delayable(&recovery);
    esc_at = -1;
    forwarding_esc = false;
    /* Discard pending text while preserving language, mode and owned ups. */
    sebeol_set_mode(&state, state.mode);
}

static void arm_start(void) {
    start_presses = atomic_get(&presses);
    start_until = k_uptime_get() + START_LIMIT_MS;
    k_work_reschedule(&start_work, K_MSEC(20));
}

/* A temporary NONE is not a new host. Repeated notifications must not
 * re-enable conversion after a deliberate Native selection or an error. */
static void refresh_target(void) {
    int next = destination();
    bool switching = requested >= 0;
    if (switching && next >= BLE_BASE) {
        if (next != requested || atomic_get(&retiring_index) >= 0) return;
    } else if (switching && next == ZMK_TRANSPORT_NONE) {
        return;
    } else if (switching) {
        requested = -1;
        switching = false;
        skip_start = false;
    }
    if (!switching && next == target) return;
    int64_t original_limit = start_until;
    bool suppress = skip_start || (switching && atomic_get(&presses) != start_presses);
    clear_outgoing();
    requested = -1;
    target = next;
    if (next == ZMK_TRANSPORT_NONE) return;
    skip_start = false;
    if (!switching && next == last_target) return;
    last_target = next;
    sebeol_new_target(&state);
    if (!suppress && (options & B1_AUTO)) {
        arm_start();
        if (switching) start_until = original_limit;
    }
}

static void switching(uint8_t index, bool pairing) {
    k_mutex_lock(&lock, K_FOREVER);
    int current = destination();
    if (current >= BLE_BASE && index < 3 && (pairing || current != BLE_BASE + index)) {
        clear_outgoing();
        requested = BLE_BASE + index;
        atomic_set(&retiring_index, -1);
        skip_start = false;
        if (pairing && current == requested && zmk_ble_is_connected())
            retire_active_peer();
        arm_start();
    }
    k_mutex_unlock(&lock);
}
#ifndef B1_TEST
int __real_zmk_ble_prof_select(uint8_t index);
int __real_zmk_ble_prof_pair_start(uint8_t index);
int __wrap_zmk_ble_prof_select(uint8_t index) {
    switching(index,false);
    return __real_zmk_ble_prof_select(index);
}
int __wrap_zmk_ble_prof_pair_start(uint8_t index) {
    switching(index,true);
    return __real_zmk_ble_prof_pair_start(index);
}
#else
void b1_test_switch(uint8_t index, bool pair) { switching(index,pair); }
void b1_test_disconnect(int index) { ble_disconnected(index); }
void b1_test_expire(void) {
    k_mutex_lock(&lock, K_FOREVER);
    start_until = k_uptime_get();
    k_mutex_unlock(&lock);
}
#endif

static bool queue_space(unsigned count) {
    return target < BLE_BASE || k_msgq_num_free_get(&zmk_hog_keyboard_msgq)>=count;
}

static int resend_current(void) {
    if (!queue_space(1)) return -EAGAIN;
    return transport_send(zmk_hid_get_keyboard_report(),CONFIG_ZMK_HID_KEYBOARD_REPORT_SIZE+3);
}

static void retry_release(struct k_work *work) {
    ARG_UNUSED(work);
    k_mutex_lock(&lock,K_FOREVER);
    if (target!=destination()) refresh_target();
    else if (target>=BLE_BASE && retry_ble_epoch!=atomic_get(&ble_epoch)) retries=0;
    else if (retries && target==ZMK_TRANSPORT_USB && !zmk_usb_is_hid_ready()) {
        usb_release_on_resume=zmk_usb_get_status()==USB_DC_SUSPEND;
        retries=0;
    } else if (retries) {
        --retries;
        if (!resend_current()) retries=0;
        else if (retries) k_work_reschedule(&recovery,K_MSEC(50));
    }
    k_mutex_unlock(&lock);
}

static void recover_release(void) {
    retry_ble_epoch=atomic_get(&ble_epoch);
    if (resend_current()) {
        retries=3;
        k_work_reschedule(&recovery,K_MSEC(25));
    }
}

static bool same_alarm_target(void) {
    return alarm_state.target==target && target==destination() &&
           alarm_state.generation==generation &&
           (target<BLE_BASE || alarm_ble_epoch==atomic_get(&ble_epoch));
}

/* The fork counts each modifier owner. A return of 1 means the report
 * changed, 0 means a shared/masked modifier and a negative value is an error. */
static bool press_ctrl(void) {
    if (!queue_space(2) || !same_alarm_target()) return false;
    int changed=zmk_hid_keyboard_press(HID_USAGE_KEY_KEYBOARD_LEFTCONTROL);
    ctrl_owned=changed>=0;
    if (changed!=1 || !same_alarm_target()) return false;
    if (target>=BLE_BASE) generated_ble=true;
    return zmk_endpoints_send_report(HID_USAGE_KEY)==0;
}

static bool release_ctrl(void) {
    if (!ctrl_owned) return false;
    ctrl_owned=false;
    int changed=zmk_hid_keyboard_release(HID_USAGE_KEY_KEYBOARD_LEFTCONTROL);
    if (!same_alarm_target()) return false;
    if (!link_ready()) {
        if (target==ZMK_TRANSPORT_USB && zmk_usb_get_status()==USB_DC_SUSPEND)
            usb_release_on_resume=true;
        return false;
    }
    if (changed!=1 || !same_alarm_target()) return false;
    if (target>=BLE_BASE) generated_ble=true;
    if (queue_space(1) && !zmk_endpoints_send_report(HID_USAGE_KEY)) return true;
    if (same_alarm_target()) {
        recover_release();
        sebeol_reset(&state);
    }
    return false;
}

/* Sleep can precede the BLE disconnect callback. Do not leave the HOG
 * queue holding Ctrl-down for replay after our timer has been canceled. */
static void disarm(void) {
    if (target>=BLE_BASE && b1_blocking(alarm_state.phase) && generated_ble &&
        (!same_alarm_target() || !link_ready())) purge_generated();
    if (ctrl_owned) release_ctrl();
    alarm_state.phase=B1_IDLE;
    atomic_clear(&blocked);
    k_work_cancel_delayable(&timer_work);
}

/* The fork clears the keyboard report before notifying us of an endpoint
 * change. Release on the outgoing endpoint while it is still addressable. */
void __real_zmk_hid_keyboard_clear(void);
void __wrap_zmk_hid_keyboard_clear(void) {
    k_mutex_lock(&lock,K_FOREVER);
    if (ctrl_owned) purge_generated();
    disarm();
    __real_zmk_hid_keyboard_clear();
    k_mutex_unlock(&lock);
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
    if (target >= BLE_BASE && (!zmk_ble_is_connected() ||
        k_msgq_num_free_get(&zmk_hog_keyboard_msgq) < 2 * out.count + 2)) return false;
    /* The fork only checks the bitmap when NKRO is active. Do not
     * modify either report if all six slots are occupied. */
    if (adapative_nkro.nkro_bits_count ||
        adapative_nkro.kb_keys_count>=CONFIG_ZMK_HID_KEYBOARD_REPORT_SIZE) return false;
    for (int i=0; i<out.count; i++) {
        sebeol_tap key=out.taps[i];
        if (destination()!=target || target==ZMK_TRANSPORT_NONE ||
            zmk_hid_keyboard_is_pressed(key.usage)) return false;
        if (target>=BLE_BASE) generated_ble=true;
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

/* The fork can defer replay of pre-connection input by 50 ms. Leave
 * both queues to kscan. Only a dispatched user press cancels startup. */
static bool scan_pending(void) {
    return k_msgq_num_used_get(&zmk_kscan_boot_msgq) ||
           k_msgq_num_used_get(&zmk_kscan_msgq);
}

static bool quiet(void) {
    if (scan_pending() || fn_owned || state.native_caps_down || consumer_held() ||
        (zmk_keymap_highest_layer_active() & 1) || adapative_nkro.kb_keys_count ||
        adapative_nkro.nkro_bits_count || zmk_hid_get_keyboard_report()->body.modifiers)
        return false;
    for (size_t i = 0; i < sizeof(state.consumed); i++)
        if (state.consumed[i]) return false;
    return true;
}

static void check_start(void) {
    if (!start_until) return;
    if (k_uptime_get() >= start_until) {
        cancel_start();
        requested = -1;
        return;
    }
    refresh_target();
    if (!start_until) return;
    if (requested < 0 && (skip_start || state.mode != CONVERT_EN ||
                          start_presses != atomic_get(&presses))) {
        cancel_start();
        return;
    }
    if (requested >= 0 || sync_held || !quiet() || !link_ready() || scan_pending() ||
        (target >= BLE_BASE && k_msgq_num_free_get(&zmk_hog_keyboard_msgq) < 4)) {
        k_work_reschedule(&start_work, K_MSEC(POLL_MS));
        return;
    }
    /* A stale invocation can only inspect the current reservation. Claim it
     * once before the first report, after checking input during readiness. */
    cancel_start();
    if (target != destination() || start_presses != atomic_get(&presses)) return;
    if (options & B1_AUTO) schedule_phase(B1_WAIT_LANG);
}

static void startup(struct k_work *work) {
    ARG_UNUSED(work);
    k_mutex_lock(&lock, K_FOREVER);
    /* The transport may have been selected before our subscriptions ran. */
    if (target < 0) refresh_target();
    check_start();
    k_mutex_unlock(&lock);
}

static void idle(struct k_work *work) {
    ARG_UNUSED(work);
    k_mutex_lock(&lock,K_FOREVER);
    if (target != destination()) refresh_target();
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
#if !defined(B1_STANDALONE) || defined(B1_TEST)
    uint8_t bit=BIT(2*slot+(layer==3));
    if (available) b1_launcher_conflicts &= ~bit;
    else {
        b1_launcher_conflicts |= bit;
        printk("B1 Launcher conflict: layer %u position %u disabled\n",layer,pos);
    }
#endif
    return available;
}

/* 071A matrix row 8 (positions 77..81) reports OS, transport and
 * charging switches. Keep these events on the manufacturer's path. */
static bool board_signal(const struct zmk_position_state_changed *pos) {
    return pos->position >= 77 && pos->position <= 81;
}

static bool is_press(const zmk_event_t *eh) {
    const struct zmk_position_state_changed *pos=as_zmk_position_state_changed(eh);
    const struct zmk_keycode_state_changed *ev=as_zmk_keycode_state_changed(eh);
    return (pos && pos->state && !board_signal(pos)) || (ev && ev->state);
}

/* NVS access runs in the delayed work handler, never the scan callback. */
#include <zephyr/settings/settings.h>
#define B1_RECORD "b1sebeol/options"
void b1_feedback(enum b1_color color);

static int load_options(const char *key, size_t len, settings_read_cb read_value,
                        void *arg, void *dest) {
    uint8_t record[3];
    if ((!key || !*key) && len==sizeof(record)) {
        int size=read_value(arg,record,len);
        *(uint8_t *)dest=b1_decode(record,size);
    }
    return 0;
}

static uint8_t b1_load(void) {
    uint8_t value=0;
    if (settings_subsys_init() ||
        settings_load_subtree_direct(B1_RECORD,load_options,&value)) return 0;
    return value;
}

static int persist(const uint8_t *record) {
    return settings_save_one(B1_RECORD,record,3);
}

static int erase_options(void) { return settings_delete(B1_RECORD); }

void __real_zmk_factory_recover(void);
static bool resetting;
void __wrap_zmk_factory_recover(void) {
    k_mutex_lock(&lock,K_FOREVER);
    resetting=true;
    cancel_start();
    disarm();
    options=0;
    k_mutex_unlock(&lock);

    /* A failed deletion can leave a valid record. Try an explicit OFF
     * record, then retry deletion after vendor cleanup frees NVS space.
     * Always preserve the manufacturer's own recovery path. */
    int err=erase_options();
    if (err) {
        uint8_t record[3];
        b1_encode(0,record);
        err=persist(record);
    }
#ifdef B1_STANDALONE
    /* Do not start the vendor success indicator or clear pairings when
     * storage cannot be reset. Re-read whichever records survived. */
    if ((err && erase_options()) || b1_controls_reset()) {
        k_mutex_lock(&lock,K_FOREVER);
        resetting=false;
        options=b1_load();
        k_mutex_unlock(&lock);
        b1_feedback(B1_BLUE);
        printk("B1: standalone reset failed\n");
        return;
    }
    __real_zmk_factory_recover();
#else
    __real_zmk_factory_recover();
    if (err && erase_options())
        printk("B1: cannot clear saved settings during factory recovery\n");
#endif
}

#ifdef B1_TEST
uint8_t b1_test_options(void) { return options; }
void b1_test_reload(void) { resetting=false; options=b1_load(); }
#endif

static void b1_toggle(uint8_t bit) {
    if (resetting) return;
    uint8_t value=options^bit;
    uint8_t record[3];
    b1_encode(value,record);
    if (persist(record)) {
        b1_feedback(B1_BLUE);
        return;
    }
    options=value;
    b1_feedback((options & bit) ? B1_GREEN : B1_RED);
}

/* Filter at scan time as well as dispatch. A burst queued immediately
 * before expiry must not be replayed to the user when the worker wakes. */
static ATOMIC_DEFINE(scan_mask, 8*18);
bool b1_scan_drop(uint32_t row, uint32_t col, bool down) {
    if (row >= 8 || col >= 18) return false;
    unsigned key=row*18+col;
    if (!down) return atomic_test_and_clear_bit(scan_mask,key);
    if (atomic_get(&blocked)) atomic_set_bit(scan_mask,key);
    return atomic_test_bit(scan_mask,key);
}

static bool original_binding(uint8_t layer, uint8_t pos, uint8_t usage) {
    if (layer > 3) return false;
    struct zmk_behavior_binding *base=get_zmk_keymap(layer & ~1, pos);
    if (!base || !base->behavior_dev || strcmp(base->behavior_dev,"KEY_PRESS") ||
        base->param1 != ZMK_HID_USAGE(HID_USAGE_KEY,usage)) return false;
    if (!(layer & 1)) return true;
    struct zmk_behavior_binding *fn=get_zmk_keymap(layer,pos);
    return fn && fn->behavior_dev && !strcmp(fn->behavior_dev,"TRANS");
}

enum { POS_ESC=0, POS_E=31, POS_L=51, POS_FN=72, KEY_COUNT=77 };
static bool swallowed[KEY_COUNT], held[KEY_COUNT];
static uint8_t prefix_layer;

static bool held_input(void) {
    if (fn_owned || consumer_held() || adapative_nkro.kb_keys_count ||
        adapative_nkro.nkro_bits_count || zmk_hid_get_keyboard_report()->body.modifiers ||
        zmk_hid_get_explicit_mods()) return true;
    for (size_t i=0; i<sizeof(state.consumed); i++)
        if (state.consumed[i]) return true;
    for (int i=1;i<KEY_COUNT;i++)
        if (i!=POS_FN && held[i]) return true;
    return false;
}

static bool original_fn(uint8_t layer) {
    if (layer!=1 && layer!=3) return false;
    struct zmk_behavior_binding *fn=get_zmk_keymap(layer-1,POS_FN);
    return held[POS_FN] && fn && fn->behavior_dev && !strcmp(fn->behavior_dev,"MO") &&
           fn->param1==layer;
}

static bool setting_available(enum b1_phase phase) {
    if (state.mode==NATIVE || (prefix_layer != zmk_keymap_highest_layer_active()) ||
        !original_fn(prefix_layer) || !original_binding(prefix_layer,POS_E,8)) return false;
    return phase==B1_HOLD_L ? original_binding(prefix_layer,POS_L,15)
                             : original_binding(prefix_layer,POS_ESC,B1_ESC);
}

/* Called before vendor hold-tap, combo and keymap handling. Returning
 * true owns both edges, even when Fn is released first. */
static bool intercept(unsigned pos, bool down) {
    if (swallowed[pos]) {
        if (!down) {
            swallowed[pos]=false;
            if (!swallowed[POS_E] && !swallowed[POS_ESC] && !swallowed[POS_L])
                setting_latched=B1_IDLE;
        }
        if (!down && (pos==POS_E || pos==POS_L || pos==POS_ESC)) {
            prefix=false;
            if (!b1_blocking(alarm_state.phase)) disarm();
        }
        return true;
    }
    if (!down) {
        held[pos]=false;
        if (pos==POS_FN) {
            prefix=false;
            if (!b1_blocking(alarm_state.phase)) disarm();
        }
        return false;
    }
    if (b1_blocking(alarm_state.phase)) return swallowed[pos]=true;
    if (requested >= 0 || target == ZMK_TRANSPORT_NONE) skip_start=true;
    if (requested < 0) cancel_start();
    if (alarm_state.phase!=B1_IDLE) disarm();
    /* A partially released setting chord must not retrigger as Fn+Esc. */
    if (setting_latched && state.mode!=NATIVE && original_fn(prefix_layer) &&
        prefix_layer==zmk_keymap_highest_layer_active() && !held_input() &&
        ((pos==POS_E && original_binding(prefix_layer,POS_E,8)) ||
         (pos==POS_ESC && setting_latched==B1_HOLD_ESC && setting_available(B1_HOLD_ESC)) ||
         (pos==POS_L && setting_latched==B1_HOLD_L && setting_available(B1_HOLD_L))))
        return swallowed[pos]=true;
    if (prefix) {
        prefix=false;
        enum b1_phase phase=pos==POS_L ? B1_HOLD_L : B1_HOLD_ESC;
        if ((pos==POS_ESC || pos==POS_L) && setting_available(phase) && !held_input()) {
            setting_latched=phase;
            schedule_phase(phase);
            return swallowed[pos]=true;
        }
    }
    if (pos==POS_E && held[POS_FN] && !held[POS_ESC] && !swallowed[POS_L] &&
        !swallowed[POS_ESC] && requested<0 && !held_input()) {
        prefix_layer=zmk_keymap_highest_layer_active();
        if (setting_available(B1_HOLD_ESC) || setting_available(B1_HOLD_L)) {
            if (send_taps(sebeol_flush(&state))) prefix=true;
            else sebeol_reset(&state);
            return swallowed[pos]=true;
        }
    }
    held[pos]=true;
    return false;
}

bool b1_position_drop(int pos, bool down) {
#ifdef B1_STANDALONE
    if ((pos == POS_FN && !down) || (pos >= 77 && pos <= 79)) b1_controls_cancel();
#endif
    if (!enabled || pos<0 || pos>=KEY_COUNT) return false;
    if (down) atomic_inc(&presses);
    k_mutex_lock(&lock,K_FOREVER);
    refresh_target();
    bool drop=intercept(pos,down);
    k_mutex_unlock(&lock);
    return drop;
}

static void complete(struct k_work *work) {
    ARG_UNUSED(work);
    k_mutex_lock(&lock,K_FOREVER);
    refresh_target();
    b1_alarm a=alarm_state;
    if (a.phase==B1_IDLE) goto done;
    if (!same_alarm_target()) {
        disarm();
        goto done;
    }
    int64_t now=k_uptime_get();
    if (!b1_due(a,target,generation,now)) {
        int64_t delay=a.due-now;
        if (target==ZMK_TRANSPORT_24G && b1_blocking(a.phase)) {
            if (!link_ready()) { disarm(); goto done; }
            delay=MIN(delay,POLL_MS);
        }
        k_work_reschedule(&timer_work,K_MSEC(delay));
        goto done;
    }
    if (b1_blocking(a.phase)) {
        if (state.mode!=CONVERT_EN || !link_ready() || !same_alarm_target()) {
            disarm();
            goto done;
        }
        /* Keep the original epoch, generation and scan gate across phases. */
        bool ok=false;
        switch (a.phase) {
        case B1_WAIT_CTRL_DOWN:
            ok=!held_input() && press_ctrl();
            if (ok && same_alarm_target()) {
                arm_phase(B1_WAIT_CTRL_UP);
                goto done;
            }
            break;
        case B1_WAIT_CTRL_UP:
            ok=release_ctrl();
            if (ok && same_alarm_target()) {
                arm_phase(B1_WAIT_ESC);
                goto done;
            }
            break;
        case B1_WAIT_ESC:
            ok=!held_input() && send_taps((sebeol_output){.taps={{B1_ESC,false}},.count=1});
            break;
        case B1_WAIT_LANG:
            ok=send_taps((sebeol_output){.taps={{B1_LANG2,false}},.count=1});
            break;
        default: break;
        }
        if (!ok) sebeol_reset(&state);
        disarm();
    } else {
        disarm();
        if (setting_available(a.phase) && held[POS_FN] && swallowed[POS_E] &&
            swallowed[a.phase==B1_HOLD_L ? POS_L : POS_ESC] && !held_input())
            b1_toggle(a.phase==B1_HOLD_L ? B1_AUTO : B1_PLAIN_SYNC);
    }
done:
    k_mutex_unlock(&lock);
}

#ifdef B1_TEST
enum b1_phase b1_test_phase(void) { return alarm_state.phase; }
void b1_test_step(void) {
    k_mutex_lock(&lock,K_FOREVER);
    alarm_state.due=k_uptime_get();
    complete(NULL);
    k_mutex_unlock(&lock);
}
void b1_test_finish(void) {
    for (int i=0;i<3 && alarm_state.phase!=B1_IDLE;i++) b1_test_step();
}
#endif

static int handle(const zmk_event_t *eh) {
    refresh_target();
    if (as_zmk_endpoint_changed(eh)) return ZMK_EV_EVENT_BUBBLE;
    if (as_zmk_usb_conn_state_changed(eh)) {
        if (target!=ZMK_TRANSPORT_USB) return ZMK_EV_EVENT_BUBBLE;
        enum usb_dc_status_code status=zmk_usb_get_status();
        if (!zmk_usb_is_hid_ready()) {
#ifdef B1_STANDALONE
            b1_controls_cancel();
#endif
            disarm();
            prefix=false;
            if (status==USB_DC_SUSPEND && retries) usb_release_on_resume=true;
            retries=0;
            k_work_cancel_delayable(&recovery);
        }
        /* A suspended host retains modifier state. Send the current state
         * once on resume, never to a freshly enumerated USB device. */
        if (status!=USB_DC_SUSPEND && usb_release_on_resume) {
            usb_release_on_resume=false;
            if (status==USB_DC_RESUME) recover_release();
        }
        if (start_until) k_work_reschedule(&start_work, K_MSEC(20));
        return ZMK_EV_EVENT_BUBBLE;
    }
    const struct zmk_activity_state_changed *activity = as_zmk_activity_state_changed(eh);
    if (activity) {
        if (activity->state == ZMK_ACTIVITY_SLEEP) {
#ifdef B1_STANDALONE
            b1_controls_cancel();
#endif
            cancel_start();
            disarm();
            prefix = false;
            requested = -1;
        }
        return ZMK_EV_EVENT_BUBBLE;
    }
    if (is_press(eh)) {
        if (requested >= 0 || target == ZMK_TRANSPORT_NONE) skip_start = true;
        if (requested < 0) cancel_start();
    }
    /* Leave ordinary input on the stock path while the old bond retires. */
    if (requested >= 0 && is_press(eh)) return ZMK_EV_EVENT_BUBBLE;
    if (generated_ble && !k_msgq_num_used_get(&zmk_hog_keyboard_msgq)) generated_ble=false;
    const struct zmk_position_state_changed *pos=as_zmk_position_state_changed(eh);
    if (pos) {
        if (board_signal(pos)) return ZMK_EV_EVENT_BUBBLE;
        if (pos->position == POS_ESC) {
            esc_at = -1;
            sync_up_at = -1;
            if (!pos->state && sync_held) {
                /* Only this physical binding owns the release. Other keys
                 * mapped to Esc must work once the synchronization ends. */
                sync_held=false;
                sync_up_at=pos->timestamp;
            }
            uint8_t layer = zmk_keymap_highest_layer_active();
            if (pos->state && state.mode != NATIVE && layer < 4 &&
                ((layer & 1) == !(options & B1_PLAIN_SYNC)) &&
                (!(layer & 1) || original_fn(layer)) && original_binding(layer, 0, B1_ESC))
                esc_at = pos->timestamp;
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
    /* A Launcher macro scheduled before the scan gate closed can emit a
     * keycode without a new position. Never turn it into a Ctrl chord. */
    if (ev->state && b1_blocking(alarm_state.phase) && alarm_state.phase!=B1_WAIT_LANG)
        disarm();
    if (ev->usage_page!=HID_USAGE_KEY || ev->keycode>255) {
        if (ev->state && !send_taps(sebeol_flush(&state))) sebeol_reset(&state);
        return ZMK_EV_EVENT_BUBBLE;
    }
    if (ev->keycode==B1_ESC && !ev->state && sync_up_at>=0 && ev->timestamp==sync_up_at) {
        sync_up_at=-1;
        return ZMK_EV_EVENT_HANDLED;
    }
    if (ev->keycode == B1_ESC && !ev->state && forwarding_esc) {
        forwarding_esc = false;
        if (!forward_esc(eh,false)) sebeol_reset(&state);
        return ZMK_EV_EVENT_CAPTURED;
    }
    if (ev->state && ev->keycode == B1_ESC && state.mode != NATIVE) {
        bool sync = esc_at >= 0 && ev->timestamp == esc_at && !ev->explicit_modifiers &&
                    !ev->implicit_modifiers && !held_input() &&
                    !swallowed[POS_E] && !swallowed[POS_L];
        esc_at = -1;
        if (sync) {
            int original = target;
            atomic_val_t epoch = atomic_get(&ble_epoch);
            bool sent = send_taps(sebeol_english(&state));
            if (original != destination() || original != target ||
                (target >= BLE_BASE && epoch != atomic_get(&ble_epoch))) {
                sync_held=true;
                refresh_target();
                return ZMK_EV_EVENT_HANDLED;
            }
            if (sent) {
                sync_held = true;
                schedule_phase(B1_WAIT_CTRL_DOWN);
                alarm_ble_epoch = epoch;
                return ZMK_EV_EVENT_HANDLED;
            }
            sebeol_reset(&state);
            forwarding_esc = true;
            forward_esc(eh,true);
            return ZMK_EV_EVENT_CAPTURED;
        }
    }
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
    if (is_press(eh)) atomic_inc(&presses);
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
ZMK_SUBSCRIPTION(b1,zmk_usb_conn_state_changed);
ZMK_SUBSCRIPTION(b1,zmk_activity_state_changed);
ZMK_SUBSCRIPTION(b1,zmk_position_state_changed);

extern struct zmk_event_subscription __event_subscriptions_start[], __event_subscriptions_end[];
static int init_router(const struct device *unused) {
    ARG_UNUSED(unused);
    sebeol_init(&state);
    options = b1_load();
#ifdef B1_STANDALONE
    b1_controls_load();
#endif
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
    if (enabled) k_work_reschedule(&start_work, K_MSEC(20));
    return enabled?0:-EINVAL;
}
SYS_INIT(init_router, APPLICATION, CONFIG_APPLICATION_INIT_PRIORITY);
