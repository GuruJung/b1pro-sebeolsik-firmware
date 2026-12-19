#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zmk/event_manager.h>
#include <zmk/events/keycode_state_changed.h>
#include <zmk/events/position_state_changed.h>
#include <zmk/events/endpoint_changed.h>
#include <zmk/events/activity_state_changed.h>
#include <zmk/endpoints.h>
#include <zmk/hid.h>
#include <dt-bindings/zmk/keys.h>
#include "sebeol.h"
#include "b1_controls.h"
#ifdef B1_ROUTER
#include <zmk/events/usb_conn_state_changed.h>
extern bool b1_position_drop(int pos,bool down);
extern bool b1_scan_drop(uint32_t row,uint32_t col,bool down);
extern void b1_test_finish(void);
extern void b1_test_step(void);
extern uint8_t b1_test_options(void);
extern enum b1_phase b1_test_phase(void);
extern void b1_test_reload(void);
#include <zephyr/settings/settings.h>
#ifdef B1_STANDALONE
#include "controls.h"
#include "mouse.h"
#endif

// Exercise production callbacks with an exact-key, memory-only NVS model.
static struct record {
    const char *key;
    uint8_t bytes[3];
    size_t len;
} nvs[] = {
    {"b1sebeol/options"}, {"b1standalone/controls"},
    {"via_ee/keymaps/0",{1,4,7},3}, {"via_ee/macros/datas",{2,3,5},3},
    {"via_ee/debounce",{3,8,1},3}, {"via_ee/lpm_set",{4,9,6},3},
    {"fn_exchange",{11},1}
};
static bool fail_save;
static int erase_failures, recoveries, saves, standalone_writes, foreign_access;
static enum b1_color feedback;
extern void __wrap_zmk_factory_recover(void);
void __real_zmk_factory_recover(void) { recoveries++; }
void b1_feedback(enum b1_color c) { feedback=c; }

static struct record *find_key(const char *key) {
    for (int i=0;i<ARRAY_SIZE(nvs);i++) {
        if (!strcmp(nvs[i].key,key)) {
            if (i>=2) foreign_access++;
            return &nvs[i];
        }
    }
    foreign_access++;
    return NULL;
}
int settings_subsys_init(void) { return 0; }
static ssize_t read_record(void *arg,void *out,size_t len) {
    struct record *r=arg;
    len=MIN(len,r->len);
    memcpy(out,r->bytes,len);
    return len;
}
int settings_load_subtree_direct(const char *key,settings_load_direct_cb cb,void *arg) {
    struct record *r=find_key(key);
    return r && r->len ? cb(NULL,r->len,read_record,r,arg) : 0;
}
int settings_save_one(const char *key,const void *data,size_t len) {
    struct record *r=find_key(key);
    if (!r || fail_save || len!=sizeof(r->bytes)) return -EIO;
    memcpy(r->bytes,data,len);
    r->len=len;
    if (r==nvs) saves++;
    else standalone_writes++;
    return 0;
}
int settings_delete(const char *key) {
    struct record *r=find_key(key);
    if (!r) return -EINVAL;
    if (erase_failures) { erase_failures--; return -EIO; }
    r->len=0;
    return 0;
}
#else
static bool b1_position_drop(int pos,bool down) { return false; }
#endif
#include <zmk/behavior.h>
LOG_MODULE_REGISTER(zmk, CONFIG_ZMK_LOG_LEVEL);
#define CHECK(x) do {if (!(x)) {printf("FAIL line %d %s\n",__LINE__,#x);exit(1);}}while(0)
K_MSGQ_DEFINE(zmk_hog_keyboard_msgq, 1, 16, 1);
K_MSGQ_DEFINE(zmk_kscan_boot_msgq, 1, 2, 1);
K_MSGQ_DEFINE(zmk_kscan_msgq, 1, 2, 1);
static int profile, reports, fail_next;
static bool chord;
static bool connected=true;
static int failed_releases, failed_esc_releases, host_key;
extern int downstream_presses, downstream_releases;
extern volatile uint8_t b1_launcher_conflicts;
static enum zmk_transport transport = ZMK_TRANSPORT_USB;
uint8_t macro_running;
bool get_fn_win_lock(void) {return false;}
static bool custom,win,custom_fn;
uint8_t zmk_keymap_highest_layer_active(void) {return (win ? 2 : 0)+(chord ? 1 : 0);}
struct zmk_behavior_binding *get_zmk_keymap(uint8_t layer,uint8_t pos) {
    static struct zmk_behavior_binding fn, base;
    fn.behavior_dev=custom?"KEY_PRESS":"TRANS";
    base.behavior_dev="KEY_PRESS";
    base.param1=pos==48 ? H : pos==39 ? LEFT_BRACKET : pos==40 ? RIGHT_BRACKET : CAPS;
    if (pos==72 && !custom_fn) {
        base.behavior_dev="MO";
        base.param1=layer+1;
    }
    if (pos==31) base.param1=E;
    if (pos==51) base.param1=L;
    if (!pos) base.param1=custom ? A : ESC;
    return (layer & 1)?&fn:&base;
}
int zmk_ble_active_profile_index(void) {return profile;}
uint8_t zmk_ble_is_connected(void) {return connected;}
struct zmk_endpoint_instance zmk_endpoints_selected(void) {
    return (struct zmk_endpoint_instance){.transport=transport};
}
static struct zmk_hid_keyboard_report logbuf[256];
static int64_t report_ms[256];
static int ctrl_release_errors;
static bool delay_ctrl;
static int64_t ctrl_completed;
static uint8_t host_mods;
extern struct zmk_adapative_nkro adapative_nkro;
static bool native=true;
static int consumer_reports;
int zmk_endpoints_send_report(uint16_t page) {
    if (page==HID_USAGE_CONSUMER) {
        consumer_reports++;
        return 0;
    }
    CHECK(page==HID_USAGE_KEY && reports<256);
    report_ms[reports]=k_uptime_get();
    logbuf[reports]=*zmk_hid_get_keyboard_report();
    if (native) {
        printf("NATIVE ");
        const uint8_t *p=(const uint8_t *)&logbuf[reports];
        for(int j=0;j<sizeof(logbuf[0]);j++) printf("%02x",p[j]);
        p=(const uint8_t *)&adapative_nkro.nkro_report;
        for(int j=0;j<sizeof(adapative_nkro.nkro_report);j++) printf("%02x",p[j]);
        puts("");
    }
    reports++;
    if (fail_next && !--fail_next) return -EIO;
    if (host_key==B1_ESC && failed_esc_releases && !logbuf[reports-1].body.keys[0]) {
        --failed_esc_releases;
        return -EIO;
    }
    if (failed_releases && !logbuf[reports-1].body.keys[0]) {
        --failed_releases;
        return -EIO;
    }
    if (ctrl_release_errors && host_mods==1 && !logbuf[reports-1].body.modifiers) {
        ctrl_release_errors--;
        return -EIO;
    }
    if (delay_ctrl && logbuf[reports-1].body.modifiers==1) {
        delay_ctrl=false;
        k_msleep(45);
        ctrl_completed=k_uptime_get();
    }
    host_mods=logbuf[reports-1].body.modifiers;
    host_key=logbuf[reports-1].body.keys[0];
    return 0;
}
int transport_send(struct zmk_hid_keyboard_report *report,uint8_t len) {
    CHECK(len==9 && report==zmk_hid_get_keyboard_report());
    return zmk_endpoints_send_report(HID_USAGE_KEY);
}
static void key(int usage,bool down) {
    ZMK_EVENT_RAISE(zmk_keycode_state_changed_from_encoded(usage,down,k_uptime_get()));
}
static void tap(int usage) { key(usage,true);key(usage,false); }
static void position(int pos,bool down) {
    if (b1_position_drop(pos,down)) return;
    ZMK_EVENT_RAISE(new_zmk_position_state_changed((struct zmk_position_state_changed){
        .position=pos,.state=down,.timestamp=k_uptime_get()}));
}
static void action(int pos) {chord=true;position(pos,true);chord=false;position(pos,false);}
/* Mirror the pinned keymap's KEY_PRESS binding which forwards the
 * original position timestamp to the keycode event. */
static void physical_esc(bool down) {
    if (b1_position_drop(0,down)) return;
    int64_t when=k_uptime_get();
    ZMK_EVENT_RAISE(new_zmk_position_state_changed((struct zmk_position_state_changed){
        .position=0,.state=down,.timestamp=when}));
    ZMK_EVENT_RAISE(zmk_keycode_state_changed_from_encoded(B1_ESC,down,when));
}
static void escape_tap(void) {physical_esc(true);physical_esc(false);}
static void clean(void) {
    CHECK(!adapative_nkro.kb_keys_count && !adapative_nkro.nkro_bits_count);
    CHECK(!zmk_hid_get_keyboard_report()->body.modifiers && !zmk_hid_get_explicit_mods());
}
static void expect(int first,int code,int mods) {
    CHECK(first<reports);
    CHECK(logbuf[first].body.keys[0]==code);
    if (logbuf[first].body.modifiers!=mods)
        printf("usage=%d expected mods=%d actual=%d\n",code,mods,logbuf[first].body.modifiers);
    CHECK(logbuf[first].body.modifiers==mods);
}
#ifdef B1_ROUTER
/* Enter and leave these tests in CONVERT_KO. Use physical usages so this
 * exercises the vendor HID code, not the ASCII conversion helper. */
static void expect_kf(void) {
    int first=reports;
    tap(14);tap(9);
    CHECK(reports==first+4);
    expect(first,21,0);expect(first+2,14,0); /* rk */
    clean();
}

/* Both spellings must emit exactly one Tab, with no synthetic edits.
 * Compare the whole report, including releases, on each transport. */
static void check_tab_order(void) {
    enum { key_r=21, key_k=14, key_f=9, key_g=10, key_m=16, tab=43 };
    for (int other=0;other<=1;other++) {
        for (int wait=0;wait<=1;wait++) {
            const int seq[]={key_r,0,key_k,0,tab,0,other?key_g:key_r,0,key_k,0};
            struct zmk_hid_keyboard_report baseline[ARRAY_SIZE(seq)];
            action(48);  /* Native */
            for (int convert=0;convert<=1;convert++) {
                reports=0;
                if (convert) action(48);  /* Restore conversion Korean */
                tap(convert?key_k:key_r);
                tap(convert?key_f:key_k);
                tap(tab);
                if (wait) k_msleep(500);
                if (convert) { tap(other?key_m:key_k);tap(key_f); }
                else { tap(other?key_g:key_r);tap(key_k); }
                k_msleep(450);  /* No extra key after the idle flush. */
                CHECK(reports==ARRAY_SIZE(seq));
                for (size_t i=0;i<ARRAY_SIZE(seq);i++) {
                    expect(i,seq[i],0);
                    for (size_t j=1;j<ARRAY_SIZE(logbuf[i].body.keys);j++)
                        CHECK(!logbuf[i].body.keys[j]);
                }
                clean();
                if (convert) CHECK(!memcmp(baseline,logbuf,sizeof(baseline)));
                else memcpy(baseline,logbuf,sizeof(baseline));
            }
        }
    }
    printf("TAB_PARITY %s PASS\n",transport==ZMK_TRANSPORT_BLE?"BLE":"USB");
    reports=0;
}

static void check_digit_row(int shift) {
    int modifier=1<<(shift-224);
    reports=0;
    expect_kf();
    key(shift,true);
    expect(4,0,modifier);
    for (int digit=31;digit<=39;digit++) { /* 2..0, 390 keeps @#$%^&*() */
        int first=reports;
        tap(digit);
        CHECK(reports==first+2);
        expect(first,digit,modifier);
        expect(first+1,0,modifier);
    }
    key(shift,false);
    clean();
    expect_kf();
    if (transport==ZMK_TRANSPORT_BLE) {
        /* Replay the actual report transitions from the simulated endpoint. */
        printf("DIGIT_ROW %d",shift);
        for (int i=0;i<reports;i++)
            printf(" %u:%u",logbuf[i].body.modifiers,logbuf[i].body.keys[0]);
        puts("");
    }
}

static void toggle_language(int shift) {
    int first=reports;
    if (!shift) {
        tap(B1_CAPS);
        CHECK(reports==first+2);
    } else {
        key(shift,true);
        key(B1_SPACE,true);key(B1_SPACE,true);key(B1_SPACE,false);
        key(shift,false);
        CHECK(reports==first+4);
        first++;
    }
    expect(first,B1_CAPS,0);
    CHECK(!logbuf[first+1].body.keys[0]);
    clean();
}

/* Only link readiness is mocked. Exercise the real delayed work, ownership,
 * HID reports and profile request tracking in the router. */
static bool ready, inject_input;
static enum usb_dc_status_code usb_status=USB_DC_CONFIGURED;
enum usb_dc_status_code zmk_usb_get_status(void) { return usb_status; }
enum zmk_usb_conn_state zmk_usb_get_conn_state(void) {
    if (usb_status==USB_DC_DISCONNECTED) return ZMK_USB_CONN_NONE;
    if (usb_status==USB_DC_SUSPEND) return ZMK_USB_CONN_POWERED;
    return ZMK_USB_CONN_HID;
}
static void usb_change(enum usb_dc_status_code status) {
    usb_status=status;
    ready=zmk_usb_is_hid_ready();
    ZMK_EVENT_RAISE(new_zmk_usb_conn_state_changed((struct zmk_usb_conn_state_changed){
        .conn_state=zmk_usb_get_conn_state()}));
}
bool b1_test_ready(void) {
    if (inject_input) {
        inject_input=false;
        tap(9); /* Force a key event between readiness and the first report. */
    }
    return ready && connected;
}

static void sleep_wake(void) {
    ZMK_EVENT_RAISE(new_zmk_activity_state_changed((struct zmk_activity_state_changed){
        .state=ZMK_ACTIVITY_SLEEP}));
    ZMK_EVENT_RAISE(new_zmk_activity_state_changed((struct zmk_activity_state_changed){
        .state=ZMK_ACTIVITY_ACTIVE}));
}
extern void b1_test_switch(uint8_t index, bool pair);
extern void b1_test_disconnect(int index);
extern void b1_test_expire(void);

static void select_link(enum zmk_transport next) {
    transport=next;
    ZMK_EVENT_RAISE(new_zmk_endpoint_changed((struct zmk_endpoint_changed){
        .endpoint=zmk_endpoints_selected()}));
}

static void fn(bool down) {
    position(72,down);
    chord=down;
}
static void fn_escape(void) { fn(true);escape_tap();fn(false); }
static void set_option(int pos) {
    fn(true);
    CHECK(b1_position_drop(31,true));
    CHECK(b1_position_drop(pos,true));
    b1_test_finish();
    CHECK(b1_position_drop(pos,false));
    CHECK(b1_position_drop(31,false));
    fn(false);
}

static void expect_sync(int first) {
    expect(first,B1_LANG2,0);expect(first+1,0,0);
    expect(first+2,0,1);expect(first+3,0,0);
    expect(first+4,B1_ESC,0);expect(first+5,0,0);
    for (int i=first;i<first+6;i++)
        for (int k=1;k<CONFIG_ZMK_HID_KEYBOARD_REPORT_SIZE;k++)
            CHECK(!logbuf[i].body.keys[k]);
}

static void timed_sync(const char *name) {
    CHECK(reports==2 && b1_test_phase()==B1_WAIT_CTRL_DOWN);
    k_msleep(delay_ctrl ? 300 : 220);
    CHECK(reports==6 && b1_test_phase()==B1_IDLE);
    expect_sync(0);
    CHECK(report_ms[2]-report_ms[1]>=50 && report_ms[3]-report_ms[2]>=30 &&
          report_ms[4]-report_ms[3]>=50);
    printf("CTRL_TIMING %s",name);
    for (int i=0;i<6;i++) printf(" %lld:%u:%u",(long long)(report_ms[i]-report_ms[1]),
        logbuf[i].body.modifiers,logbuf[i].body.keys[0]);
    puts("");
    clean();
}

static void hold_ctrl(void) {
    reports=0;
    fn_escape();
    b1_test_step();
    CHECK(b1_test_phase()==B1_WAIT_CTRL_UP && reports==3 && host_mods==1);
    expect(2,0,1);
}

static void ctrl_radio_safety(void) {
    // With the dongle still reachable, cancellation releases on that link.
    select_link(ZMK_TRANSPORT_24G);
    hold_ctrl();sleep_wake();b1_test_finish();
    CHECK(reports==4 && !host_mods && b1_test_phase()==B1_IDLE);
    expect(3,0,0);clean();

    // The radio can become unavailable without an endpoint event. Drop
    // the scheduled Esc and clear locally even though no release can leave.
    hold_ctrl();ready=false;b1_test_finish();
    CHECK(reports==3 && b1_test_phase()==B1_IDLE);clean();
    ready=true;select_link(ZMK_TRANSPORT_USB);
    k_msleep(100);CHECK(reports==3);clean();

    select_link(ZMK_TRANSPORT_24G);
    hold_ctrl();ctrl_release_errors=2;b1_test_finish();
    CHECK(reports==5 && !ctrl_release_errors && host_mods==1);
    expect(3,0,0);expect(4,0,0);clean();
    k_msleep(100);
    CHECK(reports==6 && !host_mods && b1_test_phase()==B1_IDLE);
    expect(5,0,0);clean();
    reports=0;fn_escape();CHECK(reports==2);expect(0,B1_ESC,0); // Native fallback
    action(48);

    // A pending 24G retry must never enter the replacement transport.
    hold_ctrl();ctrl_release_errors=2;b1_test_finish();
    CHECK(reports==5 && !ctrl_release_errors && host_mods==1);
    expect(3,0,0);expect(4,0,0);
    select_link(ZMK_TRANSPORT_BLE);
    k_msleep(100);b1_test_finish();
    CHECK(reports==5 && b1_test_phase()==B1_IDLE);clean();

    // Direct change between Ctrl down and up, before release handling.
    select_link(ZMK_TRANSPORT_24G);
    hold_ctrl();select_link(ZMK_TRANSPORT_USB);b1_test_finish();
    k_msleep(100);CHECK(reports==3 && b1_test_phase()==B1_IDLE);clean();
    reports=0;tap(9);CHECK(reports==2);expect(0,9,0);expect(1,0,0);clean();
    reports=0;
    puts("CTRL 24G CANCEL RECOVERY ISOLATION PASS");
}

static void ctrl_safety(void) {
    CHECK(!b1_test_options());
    reports=0;fn_escape();
    const int positions[]={0,12,31,42,48,55,67,72};
    const enum b1_phase stages[]={B1_WAIT_CTRL_DOWN,B1_WAIT_CTRL_UP,B1_WAIT_ESC};
    for (int i=0;i<3;i++) {
        CHECK(b1_test_phase()==stages[i]);
        for (size_t j=0;j<ARRAY_SIZE(positions);j++) {
            CHECK(b1_position_drop(positions[j],true));
            CHECK(b1_position_drop(positions[j],false));
        }
        CHECK(b1_scan_drop(i,1,true) && !b1_scan_drop(8,i,true));
        b1_test_step();
    }
    CHECK(reports==6);expect_sync(0);
    for (int i=0;i<3;i++) CHECK(b1_scan_drop(i,1,false));
    clean();
    reports=0;delay_ctrl=true;fn_escape();timed_sync("USB-DELAY");
    CHECK(!delay_ctrl && ctrl_completed-report_ms[2]>=45 && report_ms[3]-ctrl_completed>=30);
    /* Delayed macro from before the scan gate. Release before forwarding. */
    hold_ctrl();tap(B1_ESC);b1_test_finish();
    CHECK(reports==6);expect(3,0,0);expect(4,B1_ESC,0);expect(5,0,0);clean();
    hold_ctrl();sleep_wake();b1_test_finish();
    CHECK(reports==4 && !host_mods);expect(3,0,0);clean();

    /* USB suspend retains the host's pressed modifiers. A new cable or
     * endpoint must never inherit that deferred release. */
    hold_ctrl();usb_change(USB_DC_SUSPEND);b1_test_finish();
    CHECK(reports==3 && host_mods==1);clean();
    usb_change(USB_DC_RESUME);usb_change(USB_DC_RESUME);b1_test_finish();
    CHECK(reports==4 && !host_mods);expect(3,0,0);clean();
    hold_ctrl();usb_change(USB_DC_SUSPEND);usb_change(USB_DC_DISCONNECTED);
    usb_change(USB_DC_CONFIGURED);usb_change(USB_DC_RESUME);
    CHECK(reports==3);clean();
    hold_ctrl();usb_change(USB_DC_SUSPEND);select_link(ZMK_TRANSPORT_NONE);
    select_link(ZMK_TRANSPORT_USB);usb_change(USB_DC_RESUME);
    CHECK(reports==3);clean();

    /* The real endpoint explicitly clears before changing transport. */
    hold_ctrl();zmk_hid_keyboard_clear();select_link(ZMK_TRANSPORT_NONE);
    select_link(ZMK_TRANSPORT_USB);b1_test_finish();
    CHECK(reports==4 && !host_mods);expect(3,0,0);clean();
    hold_ctrl();select_link(ZMK_TRANSPORT_BLE);b1_test_finish();
    CHECK(reports==3);clean(); /* No release or Esc to the new host. */
    reports=0;fn_escape();timed_sync("BLE");

    /* The vendor clears connected and raises sleep before our disconnect
     * callback. HOG can replay an unsent Ctrl-down on rapid reconnection. */
    hold_ctrl();
    uint8_t pending_ctrl=1;
    CHECK(!k_msgq_put(&zmk_hog_keyboard_msgq,&pending_ctrl,K_NO_WAIT));
    connected=false;sleep_wake();
    CHECK(!k_msgq_num_used_get(&zmk_hog_keyboard_msgq));
    b1_test_disconnect(0);connected=true;b1_test_finish();
    CHECK(reports==3 && b1_test_phase()==B1_IDLE);clean();
    hold_ctrl();b1_test_disconnect(0);b1_test_finish();
    CHECK(reports==3);clean();
    hold_ctrl();b1_test_switch(1,false);
    CHECK(reports==4 && !host_mods);expect(3,0,0);clean();
    profile=1;select_link(ZMK_TRANSPORT_BLE);b1_test_finish();
    CHECK(reports==4);
    hold_ctrl();profile=2;select_link(ZMK_TRANSPORT_BLE);b1_test_finish();
    CHECK(reports==3);clean();

    /* Refuse Ctrl-down without space for the release. If the queue fills
     * between edges, unstick locally and retry only a neutral report. */
    uint8_t byte=0;
    reports=0;fn_escape();
    while (!k_msgq_put(&zmk_hog_keyboard_msgq,&byte,K_NO_WAIT)) {}
    b1_test_finish();CHECK(reports==2);clean();
    k_msgq_purge(&zmk_hog_keyboard_msgq);action(48);
    hold_ctrl();
    while (!k_msgq_put(&zmk_hog_keyboard_msgq,&byte,K_NO_WAIT)) {}
    b1_test_finish();clean();CHECK(reports==3);
    k_msgq_purge(&zmk_hog_keyboard_msgq);k_msleep(100);
    CHECK(reports==4 && !host_mods);expect(3,0,0);action(48);
    hold_ctrl();ctrl_release_errors=2;b1_test_finish();
    CHECK(reports==5 && host_mods==1);
    b1_test_disconnect(0);k_msleep(90);
    CHECK(reports==5);clean(); /* Stale retry cannot reach a reconnected slot. */

    profile=0;select_link(ZMK_TRANSPORT_USB);
    for (int edge=3;edge<=4;edge++) {
        reports=0;fail_next=edge;fn_escape();b1_test_finish();
        CHECK(reports==edge+1 && !host_mods && b1_test_phase()==B1_IDLE);
        expect(2,0,1);expect(3,0,0);if (edge==4) expect(4,0,0);
        clean();
        reports=0;fn_escape();CHECK(reports==2);expect(0,B1_ESC,0);
        action(48); /* Return from error fallback to conversion. */
    }
    hold_ctrl();ctrl_release_errors=2;b1_test_finish();
    CHECK(reports==5 && host_mods==1);
    k_msleep(100);CHECK(reports==6 && !host_mods);expect(5,0,0);clean();
    action(48);
    reports=0;
    ctrl_radio_safety();
    puts("CTRL CANCEL RETRY AND OWNERSHIP PASS");
}

static void shared_test(void) {
    // Both variants emit and re-read every valid record with the same key.
    for (int v=0;v<4;v++) {
        uint8_t expected[3]={1,v,255-v};
        memcpy(nvs[0].bytes,expected,3);
        nvs[0].len=3;
        b1_test_reload();
        CHECK(b1_test_options()==v);
        set_option(0);
        set_option(0);
        CHECK(!memcmp(nvs[0].bytes,expected,3) && nvs[0].len==3);
        printf("SHARED %d %d %d\n",nvs[0].bytes[0],nvs[0].bytes[1],nvs[0].bytes[2]);
    }
    nvs[0].bytes[2]^=1;
    b1_test_reload();CHECK(!b1_test_options());
    nvs[0].len=0;
    b1_test_reload();CHECK(!b1_test_options() && !foreign_access);
    saves=0;
}

#ifdef B1_STANDALONE
extern void b1_test_hold_elapsed(void);
extern void via_set_path(uint8_t path);
extern void raw_hid_receive(uint8_t *data,uint8_t len);
extern bool b1_refused(int routes,int requests);
static void standalone_test(void) {
    uint8_t synthetic[255]={7,8,9}, unchanged[255];
    memcpy(unchanged,synthetic,sizeof(unchanged));
    for (int i=0;i<256;i++) {
        via_set_path(i);
        raw_hid_receive(synthetic,i);
    }
    raw_hid_receive(NULL,0);
    CHECK(b1_refused(256,257) && !memcmp(unchanged,synthetic,sizeof(unchanged)));
    CHECK(!reports && !saves && !standalone_writes && !foreign_access);
    const uint8_t mouse[6]={4,0,0,0,0,0};
    CHECK(!memcmp(b1_idle_mouse,mouse,sizeof(mouse)));
    for (int v=0;v<8;v++) {
        uint8_t data[3]={1,v,255-v};
        memcpy(nvs[1].bytes,data,3);
        nvs[1].len=3;
        b1_controls_load();
        for (int layer=0;layer<4;layer++) {
            bool swap=v & (layer<2?1:2);
            for (int pos=0;pos<=13;pos++) {
                int expected=layer^(swap && pos && pos<13);
                CHECK(b1_binding_layer(layer,pos,true)==expected);
                CHECK(b1_binding_layer(layer,pos,false)==expected);
            }
            CHECK(b1_block_win(layer,68,true)==(layer==2 && (v&4)));
            CHECK(b1_block_win(layer,68,false)==(layer==2 && (v&4)));
        }
    }
    nvs[1].bytes[2]^=1;
    b1_controls_load();
    CHECK(!b1_block_win(2,68,true) && !b1_binding_layer(0,1,true));
    for (int lock=0;lock<=1;lock++) {
        win=lock;
        fn(true);
        b1_control_edge(lock,true);
        b1_control_edge(lock,false); // short press
        b1_test_hold_elapsed();
        b1_control_edge(lock,true);
        fn(false);fn(true); // Fn up and down before expiry
        b1_test_hold_elapsed();
        b1_control_edge(lock,false);
        for (int pos=77;pos<=79;pos++) {
            b1_control_edge(lock,true);
            position(pos,true);position(pos,false);
            b1_test_hold_elapsed();
            b1_control_edge(lock,false);
        }
        b1_control_edge(lock,true);
        sleep_wake();
        b1_test_hold_elapsed();
        b1_control_edge(lock,false);
        CHECK(!standalone_writes);
        fn(false);
    }
    win=false; fn(true);
    CHECK(!b1_binding_layer(0,1,true));
    b1_control_edge(false,true);
    k_msleep(2950);CHECK(!standalone_writes);
    k_msleep(120);CHECK(standalone_writes==1 && feedback==B1_GREEN);
    b1_control_edge(false,true); // duplicate edge while held
    b1_test_hold_elapsed();
    CHECK(standalone_writes==1 && !b1_binding_layer(0,1,false));
    b1_control_edge(false,false);
    b1_controls_load();
    CHECK(b1_binding_layer(0,1,true)==1);
    fn(false);win=true;fn(true);
    for (int lock=0;lock<=1;lock++) {
        fail_save=true;
        b1_control_edge(lock,true);
        b1_test_hold_elapsed();
        CHECK(feedback==B1_BLUE && standalone_writes==lock+1);
        b1_control_edge(lock,false);
        fail_save=false;
        b1_control_edge(lock,true);
        b1_test_hold_elapsed();
        b1_control_edge(lock,false);
        CHECK(standalone_writes==lock+2 && feedback==B1_GREEN);
    }
    fn(false);win=false;
    b1_controls_load();
    CHECK(b1_binding_layer(2,12,true)==3 && b1_block_win(2,68,true));
    CHECK(nvs[1].bytes[1]==7 && !foreign_access && !saves);
    erase_failures=2; fail_save=true;
    __wrap_zmk_factory_recover();
    CHECK(!recoveries && feedback==B1_BLUE && nvs[1].bytes[1]==7);
    fail_save=false;
    clean();
}
#endif

static void settings_test(void) {
    struct record before[ARRAY_SIZE(nvs)];
    memcpy(before,nvs,sizeof(before));
    shared_test();
#ifdef B1_STANDALONE
    standalone_test();
#endif
    CHECK(!b1_test_options());
    k_msleep(160);
    CHECK(!reports && b1_test_phase()==B1_IDLE);
    for(int i=0;i<3;i++) escape_tap();
    CHECK(reports==6);
    for(int i=0;i<6;i+=2) {expect(i,41,0);expect(i+1,0,0);}
    reports=0;
    fn_escape();
    CHECK(reports==2 && b1_test_phase()==B1_WAIT_CTRL_DOWN);
    expect(0,B1_LANG2,0);
    CHECK(b1_scan_drop(4,1,true) && !b1_scan_drop(8,1,true));
    for (int p=0;p<77;p++) {
        CHECK(b1_position_drop(p,true));
        CHECK(b1_position_drop(p,false));
    }
    CHECK(b1_position_drop(55,true));
    timed_sync("USB");
    CHECK(b1_scan_drop(4,1,false) && b1_position_drop(55,false));
    CHECK(!b1_scan_drop(4,1,true) && !b1_scan_drop(4,1,false));
    reports=0;
    fn(true);physical_esc(true);fn(false);b1_test_finish();
    CHECK(reports==6);expect_sync(0);
    position(42,true);key(B1_ESC,true);
    CHECK(reports==7);expect(6,B1_ESC,0);
    physical_esc(false);CHECK(reports==7 && host_key==B1_ESC);
    position(42,false);key(B1_ESC,false);
    CHECK(reports==8 && !host_key);clean();
    reports=0;
    fn_escape();sleep_wake();b1_test_finish();
    CHECK(reports==2 && b1_test_phase()==B1_IDLE);
    reports=0;
    custom_fn=true;
    fn_escape();CHECK(reports==2);expect(0,B1_ESC,0);
    reports=0;custom_fn=false;
    fn_escape();select_link(ZMK_TRANSPORT_BLE);b1_test_finish();
    CHECK(reports==2 && b1_test_phase()==B1_IDLE);
    reports=0;
    fn_escape();b1_test_disconnect(0);b1_test_finish();
    CHECK(reports==2 && b1_test_phase()==B1_IDLE);
    reports=0;
    b1_test_switch(1,false);profile=1;k_msleep(155);
    CHECK(!reports && b1_test_phase()==B1_IDLE);
    toggle_language(0);expect_kf();
    reports=0;
    select_link(ZMK_TRANSPORT_USB);profile=0;
    k_msleep(155);CHECK(!reports && !b1_test_options());
    fn(true);position(31,true);position(31,false);fn(false);
    fn(true);position(31,true);physical_esc(true);
    k_msleep(200);fn(false);physical_esc(false);position(31,false);
    b1_test_finish();
    CHECK(!reports && !saves);
    fn(true);position(31,true);position(51,true);position(57,true);
    position(57,false);position(51,false);position(31,false);fn(false);
    b1_test_finish();CHECK(!saves);
    fn(true);position(31,true);physical_esc(true);
    CHECK(!b1_position_drop(51,true));key(15,true);
    position(51,false);key(15,false);
    b1_test_finish();physical_esc(false);position(31,false);fn(false);
    CHECK(!saves && reports==2);expect(0,15,0);
    reports=0;
    fn(true);position(31,true);position(51,true);escape_tap();
    position(51,false);position(31,false);fn(false);
    CHECK(!saves && reports==2);expect(0,B1_ESC,0);
    reports=0;
    custom=true;fn(true);
    CHECK(!b1_position_drop(31,true));position(31,false);fn(false);
    custom=false;
    action(48);fn(true);
    CHECK(!b1_position_drop(31,true));position(31,false);fn(false);action(48);
    fn(true);position(31,true);physical_esc(true);
    k_msleep(920);CHECK(!saves);
    k_msleep(140);CHECK(saves==1 && feedback==B1_GREEN);
    k_msleep(4000);CHECK(saves==1 && !reports);
    physical_esc(false);escape_tap();
    CHECK(!reports && b1_test_phase()==B1_IDLE);
    position(31,false);fn(false);
    b1_test_reload();CHECK(b1_test_options()==B1_PLAIN_SYNC);
    fn(true);position(31,true);fn(false);escape_tap();
    CHECK(reports==2 && b1_test_phase()==B1_IDLE);expect(0,B1_ESC,0);
    position(31,false);reports=0;
    fn_escape();CHECK(reports==2);expect(0,41,0);
    reports=0;
    escape_tap();CHECK(reports==2);b1_test_finish();
    CHECK(reports==6);expect_sync(0);
    reports=0;
    fail_save=true;set_option(51);fail_save=false;
    CHECK(feedback==B1_BLUE && b1_test_options()==1 && saves==1);
    set_option(0);CHECK(feedback==B1_RED && !b1_test_options());
    ctrl_safety();
    set_option(51);CHECK(feedback==B1_GREEN && b1_test_options()==2);
    escape_tap();CHECK(reports==2);expect(0,41,0);
    reports=0;fn_escape();b1_test_finish();
    CHECK(reports==6);expect_sync(0);
    reports=0;
    select_link(ZMK_TRANSPORT_24G);
    k_msleep(160);CHECK(b1_test_phase()==B1_WAIT_LANG);
    ready=false;k_msleep(160);ready=true;
    CHECK(!reports && b1_test_phase()==B1_IDLE);
    select_link(ZMK_TRANSPORT_USB);
    k_msleep(900);CHECK(!reports && b1_test_phase()==B1_WAIT_LANG);
    k_msleep(220);CHECK(reports==2);expect(0,B1_LANG2,0);reports=0;
    set_option(0);CHECK(feedback==B1_GREEN && b1_test_options()==3);
    b1_test_reload();CHECK(b1_test_options()==3 && !reports);
    /* Simulate factory reset and reboot, including a transient erase
     * failure and a second failure while writing the OFF fallback. */
    for (int i=0;i<3;i++) {
        erase_failures=(i!=0);
        fail_save=(i==2);
        escape_tap();b1_test_step();CHECK(reports==3 && host_mods==1);
        __wrap_zmk_factory_recover();
        b1_test_finish();CHECK(reports==4 && !host_mods);expect(3,0,0);clean();
        reports=0;
        fail_save=false;
        b1_test_reload();
        CHECK(!b1_test_options() && recoveries==i+1 && !erase_failures);
        set_option(51);set_option(0);
        CHECK(b1_test_options()==3 && !reports);
    }
#ifdef B1_STANDALONE
    b1_controls_load();
    CHECK(!b1_block_win(2,68,true) && b1_binding_layer(2,12,true)==2);
    CHECK(!nvs[1].len && !foreign_access);
    CHECK(!memcmp(before+2,nvs+2,sizeof(nvs)-2*sizeof(*nvs)));
    puts("STANDALONE HOLD RESET ISOLATION PASS");
#else
    CHECK(!memcmp(before+1,nvs+1,sizeof(nvs)-sizeof(*nvs)));
#endif
    puts("REMAP RELEASE AND FACTORY RESET PASS");
    puts("SETTINGS HOLD STORAGE SCAN PASS");
}
static void expect_start(void) {
    k_msleep(155);
    CHECK(!reports && b1_test_phase()==B1_WAIT_LANG);
    CHECK(b1_position_drop(42,true) && b1_position_drop(42,false));
    b1_test_finish();
    CHECK(reports==2);
    expect(0,B1_LANG2,0);expect(1,0,0);clean();
    reports=0;
}

static void check_startup(void) {
    native=false;
    ready=true;
    settings_test();
    /* The selectors can precede the first endpoint. Charger changes may
     * also occur after selection, while the startup tap is reserved. */
    select_link(ZMK_TRANSPORT_NONE);
    for (int p=77;p<=81;p++) position(p,true);
    select_link(ZMK_TRANSPORT_BLE);
    for (int p=77;p<=81;p++) {position(p,false);position(p,true);position(p,false);}
    expect_start();

    /* A quick tap can remain in either vendor queue before dispatch. */
    uint8_t pos=76;
    CHECK(!k_msgq_put(&zmk_kscan_boot_msgq,&pos,K_NO_WAIT));
    select_link(ZMK_TRANSPORT_USB);
    k_msleep(50);CHECK(!reports);
    CHECK(!k_msgq_get(&zmk_kscan_boot_msgq,&pos,K_NO_WAIT));
    CHECK(!k_msgq_put(&zmk_kscan_msgq,&pos,K_NO_WAIT));
    k_msleep(120);CHECK(!reports);
    CHECK(!k_msgq_get(&zmk_kscan_msgq,&pos,K_NO_WAIT));
    position(pos,true);position(pos,false);
    k_msleep(150);CHECK(!reports);
    pos=81;
    CHECK(!k_msgq_put(&zmk_kscan_msgq,&pos,K_NO_WAIT));
    select_link(ZMK_TRANSPORT_24G);
    k_msleep(50);CHECK(!reports);
    CHECK(!k_msgq_get(&zmk_kscan_msgq,&pos,K_NO_WAIT));
    position(pos,true);position(pos,false);
    expect_start();
    puts("STARTUP SCAN QUEUES AND SWITCHES PASS");

    custom=true;
    select_link(ZMK_TRANSPORT_USB);
    select_link(ZMK_TRANSPORT_USB);
    expect_start();
    sleep_wake();
    action(48); /* Occupied Fn+H cannot disarm conversion. */
    CHECK(b1_launcher_conflicts==1);
    custom=false;
    toggle_language(0);expect_kf();
    reports=0;
    sleep_wake();
    select_link(ZMK_TRANSPORT_NONE);
    select_link(ZMK_TRANSPORT_USB);
    k_msleep(150);CHECK(!reports);
    expect_kf();
    action(48);reports=0;
    sleep_wake();
    select_link(ZMK_TRANSPORT_USB);
    k_msleep(150);CHECK(!reports);
    escape_tap();CHECK(reports==2);expect(0,B1_ESC,0);
    action(48);expect_kf();

    /* Old pending text must not precede the only new English request. */
    reports=0;tap(14);
    ready=false;
    select_link(ZMK_TRANSPORT_BLE);
    k_msleep(130);CHECK(!reports);
    ready=true;
    expect_start();
    toggle_language(0);expect_kf();
    reports=0;
    connected=false;select_link(ZMK_TRANSPORT_BLE);
    connected=true;select_link(ZMK_TRANSPORT_BLE);
    k_msleep(150);CHECK(!reports);
    expect_kf();

    /* The requested profile changes asynchronously without a ZMK event. */
    reports=0;b1_test_switch(1,false);
    k_msleep(150);CHECK(!reports);
    profile=1;expect_start();
    b1_test_switch(1,false);k_msleep(150);CHECK(!reports);
    b1_test_switch(1,true);k_msleep(150);CHECK(!reports);
    b1_test_disconnect(1);k_msleep(150);CHECK(!reports);
    b1_test_disconnect(0);expect_start();
    b1_test_switch(2,false);
    tap(9);profile=2;k_msleep(180);
    CHECK(reports==2);expect(0,9,0);
    toggle_language(0);expect_kf();
    reports=0;

    /* Input before readiness cancels the request, even after a later
     * notification. A channel selector's key-up does not count as input. */
    ready=false;select_link(ZMK_TRANSPORT_USB);
    tap(9);ready=true;select_link(ZMK_TRANSPORT_USB);
    k_msleep(150);CHECK(reports==2);expect(0,9,0);
    reports=0;
    select_link(ZMK_TRANSPORT_BLE);
    select_link(ZMK_TRANSPORT_24G);
    position(50,false);
    expect_start();
    escape_tap();timed_sync("24G");
    reports=0;
    select_link(ZMK_TRANSPORT_USB);
    escape_tap();timed_sync("USB-EARLY");
    reports=0;
    inject_input=true;
    select_link(ZMK_TRANSPORT_24G);
    k_msleep(150);CHECK(!inject_input && reports==2);expect(0,9,0);
    reports=0;
    select_link(ZMK_TRANSPORT_USB);
    b1_test_expire();k_msleep(150);CHECK(!reports);
    toggle_language(0);expect_kf();
    reports=0;
    select_link(ZMK_TRANSPORT_24G);
    sleep_wake();k_msleep(150);CHECK(!reports);
    toggle_language(0);expect_kf();
    reports=0;
    profile=0;
    select_link(ZMK_TRANSPORT_BLE);
    uint8_t byte=0;
    while (!k_msgq_put(&zmk_hog_keyboard_msgq,&byte,K_NO_WAIT)) {}
    k_msleep(140);CHECK(!reports);
    k_msgq_purge(&zmk_hog_keyboard_msgq);
    expect_start();
    fail_next=1;
    select_link(ZMK_TRANSPORT_24G);expect_start();
    select_link(ZMK_TRANSPORT_24G);k_msleep(150);
    escape_tap();CHECK(reports==2);expect(0,41,0); /* Failure stays Native. */
    reports=0;
    select_link(ZMK_TRANSPORT_USB);expect_start();
    action(48);
    native=true;
    puts("STARTUP USB BLE 24G PASS");
}

static void check_modes_and_probes(void) {
    reports=0;
    action(48);                 /* KO -> Native */
    action(39);action(40);
    CHECK(!reports);
    action(48);
    expect_kf();
    toggle_language(0);         /* KO -> EN */
    int first=reports;
    action(48);action(48);      /* EN -> Native -> EN */
    tap(14);tap(9);
    CHECK(reports==first+4);
    expect(first,14,0);expect(first+2,9,0);
    action(48);
    first=reports;
    tap(B1_CAPS);               /* Native passes Caps through and remembers KO. */
    CHECK(reports==first+2);expect(first,57,0);
    action(48);
    expect_kf();
    reports=0;
    custom=true;
    action(39);action(40);
    custom=false;
    CHECK(!reports);
    key(225,true);action(39);action(40);key(225,false);
    CHECK(reports==2);
    reports=0;
    for (int pos=39;pos<=40;pos++) {
        first=reports;
        chord=true;
        position(pos,true);position(pos,true);position(pos,false);
        chord=false;
#ifdef CONFIG_B1_LANG_PROBE
        CHECK(reports==first+2);
        expect(first,pos==39 ? 0x90 : 0x91,0);
        expect(first+1,0,0);
        printf("LANG_PROBE %s %d %d released\n",
               transport==ZMK_TRANSPORT_BLE?"BLE":"USB",pos,logbuf[first].body.keys[0]);
#else
        CHECK(reports==first);
#endif
        clean();
    }
    expect_kf();                /* Probes do not change the converter. */
    first=reports;
    tap(41);                    /* Esc generated elsewhere, no physical position. */
    CHECK(reports==first+2);expect(first,41,0);expect(first+1,0,0);
    expect_kf();
    reports=0;
}

static void check_escape_sync(void) {
    reports=0;
    /* Consumer keys have their own report. Cover both chord orders. */
    consumer_reports=0;
    position(12,true);key(C_VOL_UP,true);
    CHECK(zmk_hid_consumer_is_pressed(HID_USAGE_CONSUMER_VOLUME_INCREMENT));
    escape_tap();
    position(12,false);key(C_VOL_UP,false);
    CHECK(reports==2);expect(0,41,0);expect(1,0,0);
    physical_esc(true);position(12,true);position(12,false);physical_esc(false);
    CHECK(consumer_reports==2 && reports==4);
    b1_test_finish();CHECK(reports==8);expect_sync(2);
    toggle_language(0);
    CHECK(!zmk_hid_consumer_is_pressed(HID_USAGE_CONSUMER_VOLUME_INCREMENT));
    expect_kf();
    /* Release Fn first, keep the H of Fn+H down while tapping Esc. */
    action(48);
    chord=true;position(48,true);chord=false;
    reports=0;
    escape_tap();position(48,false);
    CHECK(reports==2);expect(0,41,0);expect(1,0,0);
    expect_kf();
    /* An Esc failure after LANG2 must end blocking and restore Native. */
    for (int edge=1;edge<=2;edge++) {
        reports=downstream_presses=downstream_releases=0;
        fail_next=4+edge;escape_tap();b1_test_finish();
        CHECK(reports==(edge==1?6:7) && !host_key);
        expect_sync(0);
        if (edge==2) expect(6,0,0);
        CHECK(downstream_presses==1 && downstream_releases==1);
        reports=0;
        escape_tap();
        CHECK(reports==2);expect(0,41,0);expect(1,0,0);
        tap(9);expect(2,9,0);clean();
        action(48);action(42);expect_kf();
    }
    /* A second failed release must schedule a retry without another Esc. */
    reports=0;failed_esc_releases=2;escape_tap();b1_test_finish();
    CHECK(reports==7 && host_key==B1_ESC);
    k_msleep(80);
    CHECK(reports==8 && !host_key);
    expect_sync(0);expect(6,0,0);expect(7,0,0);
    tap(9);expect(8,9,0);clean();
    action(48);action(42);expect_kf();
    printf("ESC_SAFETY %s PASS\n",transport==ZMK_TRANSPORT_BLE?"BLE":"USB");
    reports=0;
    /* All eight modifiers, Fn and remapped Esc keep their stock behavior. */
    for (int mod=224;mod<=231;mod++) {
        int first=reports;
        key(mod,true);escape_tap();key(mod,false);
        CHECK(reports==first+4);
        expect(first+1,B1_ESC,1<<(mod-224));
        expect(first+2,0,1<<(mod-224));
    }
    reports=0;
    chord=true;escape_tap();chord=false;
    custom=true;escape_tap();custom=false;
    CHECK(reports==4);expect(0,41,0);expect(2,41,0);
    expect_kf();
    reports=0;
    physical_esc(true);position(50,true);position(50,false);
    CHECK(reports==2);b1_test_finish();
    CHECK(reports==6);expect_sync(0);physical_esc(false);CHECK(reports==6);
    toggle_language(0);expect_kf();
    /* A failed pending tap stops the batch before LANG2, but not Esc. */
    reports=0;tap(14);fail_next=1;escape_tap();
    CHECK(reports==4);expect(0,21,0);expect(1,0,0);expect(2,B1_ESC,0);expect(3,0,0);
    action(48);action(42);expect_kf();
    reports=0;
    tap(14); /* Pending Korean r, LANG2, then delayed Esc. */
    CHECK(!reports);
    downstream_presses=downstream_releases=0;
    physical_esc(true);
    CHECK(reports==4);
    expect(0,21,0);expect(1,0,0);expect(2,B1_LANG2,0);expect(3,0,0);
    physical_esc(false);b1_test_finish();expect_sync(2);
    CHECK(reports==8);clean();
    CHECK(downstream_presses==1 && downstream_releases==1);
    printf("ESC_SYNC %s",transport==ZMK_TRANSPORT_BLE?"BLE":"USB");
    for (int i=0;i<reports;i++) printf(" %u:%u",logbuf[i].body.modifiers,logbuf[i].body.keys[0]);
    puts("");
    /* Replay kf -> Esc x3 -> kf. Only one Esc and one LANG2 reach HID.
     * Only the initiating physical pair reaches wireless listeners. */
    toggle_language(0);
    reports=0;
    expect_kf();
    downstream_presses=downstream_releases=0;
    escape_tap();position(80,true);position(80,false);escape_tap();escape_tap();
    b1_test_finish();CHECK(reports==10 && downstream_presses==1 && downstream_releases==1);
    expect_sync(4);clean();
    tap(14);tap(9);
    CHECK(reports==14);expect(10,14,0);expect(12,9,0);
    printf("ESC_REPEAT %s",transport==ZMK_TRANSPORT_BLE?"BLE":"USB");
    for (int i=0;i<reports;i++) printf(" %u:%u",logbuf[i].body.modifiers,logbuf[i].body.keys[0]);
    puts("");
    /* The other mapping permits unrestricted repeats, including in KO. */
    set_option(0);
    toggle_language(0);
    reports=0;
    for (int i=0;i<5;i++) escape_tap();
    CHECK(reports==10);
    for (int i=0;i<10;i+=2) {expect(i,41,0);expect(i+1,0,0);}
    expect_kf();
    reports=0;
    fn_escape();b1_test_finish();
    CHECK(reports==6);expect_sync(0);
    set_option(0);
    printf("ESC_FIVE %s PASS\n",transport==ZMK_TRANSPORT_BLE?"BLE":"USB");
    /* Also recover when only the host changed language. */
    win=true;
    for(int i=0;i<3;i++) {
        int first=reports;
        escape_tap();b1_test_finish();
        expect_sync(first);CHECK(reports==first+6);
    }
    win=false;
    int first=reports;
    action(48);escape_tap();action(48);
    CHECK(reports==first+2);expect(first,41,0);expect(first+1,0,0);
    tap(14);tap(9);expect(first+2,14,0);expect(first+4,9,0);
    first=reports;
    key(9,true);escape_tap();key(9,false);
    CHECK(reports==first+4);
    toggle_language(0);
    expect_kf();
    /* Reproduce the manual kf -> LANG2 -> Fn+Caps -> kf -> Caps -> kf
     * trial with a single physical Esc replacing the two manual actions. */
    reports=0;
    expect_kf();escape_tap();b1_test_finish();tap(14);tap(9);
    CHECK(reports==14);expect_sync(4);
    expect(10,14,0);expect(12,9,0);
    toggle_language(0);expect_kf();
    /* A new shortcut remains usable immediately after synchronization. */
    reports=0;
    escape_tap();b1_test_finish();key(225,true);escape_tap();key(225,false);
    CHECK(reports==10);expect_sync(0);expect(7,B1_ESC,2);expect(8,0,2);
    toggle_language(0);expect_kf();
    reports=0;
    escape_tap();b1_test_finish();chord=true;escape_tap();chord=false;
    CHECK(reports==8);expect_sync(0);expect(6,B1_ESC,0);expect(7,0,0);
    toggle_language(0);expect_kf();
    reports=0;
    escape_tap();b1_test_finish();custom=true;escape_tap();custom=false;
    CHECK(reports==8);expect_sync(0);expect(6,B1_ESC,0);expect(7,0,0);
    toggle_language(0);expect_kf();
    /* Notes also reproduced after a committed word. No pending jamo. */
    reports=0;
    expect_kf();tap(B1_SPACE);escape_tap();b1_test_finish();tap(14);tap(9);
    CHECK(reports==16);
    expect(4,B1_SPACE,0);expect(5,0,0);expect_sync(6);
    expect(12,14,0);expect(14,9,0);
    toggle_language(0);expect_kf();
    if (transport==ZMK_TRANSPORT_BLE) {
        /* No spare slots for LANG2. Let the stock handler process Esc. */
        uint8_t byte=0;
        while (!k_msgq_put(&zmk_hog_keyboard_msgq,&byte,K_NO_WAIT)) {}
        reports=0;
        escape_tap();
        CHECK(reports==2);expect(0,41,0);expect(1,0,0);
        k_msgq_purge(&zmk_hog_keyboard_msgq);
        tap(9);expect(2,9,0);
        action(48);action(42);
        expect_kf();
    }
    /* A failed LANG2 must never eat Esc or leave conversion enabled. */
    reports=0;
    fail_next=1;escape_tap();
    CHECK(reports==4);expect(0,B1_LANG2,0);expect(1,0,0);expect(2,41,0);expect(3,0,0);
    tap(9);expect(4,9,0);clean();
    action(48);action(42);
    expect_kf();
    reports=0;
    fail_next=2;escape_tap();  /* Retry only LANG2 release, not the tap. */
    CHECK(reports==5);expect(0,B1_LANG2,0);expect(1,0,0);expect(2,0,0);
    expect(3,41,0);expect(4,0,0);clean();
    action(48);action(42);
    expect_kf();
    reports=0;
}

static void check_language_roundtrip(int shift) {
    reports=0;
    expect_kf();
    /* Pairs are (Caps,Caps), (Shift,Shift), (Caps,Shift), (Shift,Caps). */
    int pairs[][2]={{0,0},{shift,shift},{0,shift},{shift,0}};
    for(int i=0;i<8;i++) {
        toggle_language(pairs[i%4][0]);
        int first=reports;
        tap(14);tap(9);
        CHECK(reports==first+4);
        expect(first,14,0);expect(first+2,9,0); /* English kf */
        toggle_language(pairs[i%4][1]);
        expect_kf();
    }
}
#endif
void main(void) {
    setvbuf(stdout,NULL,_IOLBF,0);
#ifdef B1_ROUTER
    check_startup(); /* Finish in Native for the stock transcript. */
#endif
    key(225,true);
    for(int i=4;i<=10;i++)key(i,true);
    CHECK(adapative_nkro.nkro_bits_count==1);
    for(int i=10;i>=4;i--)key(i,false);
    key(225,false);
    tap(11);tap(57);tap(44);tap(14);tap(14);escape_tap();
    clean();
#ifdef B1_ROUTER
    native=false;
    custom=true;
    action(48);
    CHECK(b1_launcher_conflicts==1);
    reports=0;
    tap(9);expect(0,9,0);
    reports=0;
    custom=false;
    /* The common Native transcript already included one unmodified Caps. */
    action(48);
    CHECK(!b1_launcher_conflicts);
    for (int link=0;link<2;link++) {
        if(link) {
            transport=ZMK_TRANSPORT_BLE;
            tap(9); /* exercise endpoint reset before entering conversion */
            reports=0;
            tap(14);tap(9);
            CHECK(reports==4);
            expect(0,14,0);expect(2,9,0); /* new endpoint starts in English */
            toggle_language(0);
        }
        check_tab_order();
        check_modes_and_probes();
        check_escape_sync();
        for(int shift=225;shift<=229;shift+=4) {
            check_language_roundtrip(shift);
            check_digit_row(shift);
        }
    }
    transport=ZMK_TRANSPORT_USB;
    tap(9);
    action(42);
    reports=0;
    key(225,true);
    tap(27);  /* X -> qt */
    expect(1,20,0);expect(2,0,2);expect(3,23,0);expect(4,0,2);
    tap(13);expect(5,33,0);
    key(225,false);clean();
    reports=0;
    tap(31);expect(0,23,2);expect(1,0,0);
    tap(14);tap(14);tap(9);
    expect(2,21,2);expect(4,14,0);
    key(227,true);tap(6);expect(7,6,8);key(227,false);
    clean();
    reports=0;
    key(225,true);key(44,true);key(44,true);key(44,false);key(225,false);
    CHECK(reports==4);expect(1,57,0);
    tap(9);expect(4,9,0);
    action(42);tap(9);expect(6,14,0);
    tap(57);tap(9);expect(10,9,0);
    action(42);
    tap(14);k_msleep(450);expect(12,21,0);
    clean();
    reports=0;
    custom=chord=true;
    tap(9);expect(0,9,0);
    custom=chord=false;
    key(9,true);action(48);key(9,false);
    clean();
    action(48);
    reports=0;
    fail_next=2;tap(9);clean();
    CHECK(reports==3);expect(2,0,0);
    action(48);action(42);
    reports=0;
    fail_next=1;tap(9);clean();
    tap(9);expect(2,9,0);
    action(48);action(42);tap(14);
    transport=ZMK_TRANSPORT_BLE;
    ZMK_EVENT_RAISE(new_zmk_endpoint_changed((struct zmk_endpoint_changed){.endpoint=zmk_endpoints_selected()}));
    k_msleep(450);CHECK(reports==4);b1_test_finish();
    CHECK(reports==6);expect(4,B1_LANG2,0);expect(5,0,0);
    reports=0;
    action(42);tap(9);expect(0,14,0);
    profile++;
    tap(9);expect(2,9,0);
    action(42);
    uint8_t byte=0;
    while (!k_msgq_put(&zmk_hog_keyboard_msgq,&byte,K_NO_WAIT)) {}
    tap(9);CHECK(reports==4);
    tap(9);expect(4,9,0);
    clean();
    k_msgq_purge(&zmk_hog_keyboard_msgq);
    action(48);action(42);
    connected=false;
    downstream_presses=downstream_releases=reports=0;
    tap(9);
    CHECK(!reports && downstream_presses==1 && downstream_releases==1);
    connected=true;
    action(48);action(42);
    tap(9);
    CHECK(reports==2 && downstream_presses==2 && downstream_releases==2);
    reports=0;
    failed_releases=2;
    tap(9);
    CHECK(reports==3 && host_key==14);
    k_msleep(80);
    CHECK(reports==4 && !host_key);
    action(48);action(42);
    failed_releases=2;
    tap(9);
    CHECK(reports==7 && host_key==14);
    profile++;
    k_msleep(155);
    b1_test_finish();
    /* The recovery worker observes the profile change. Only the new
     * target's LANG2 may follow, never the previous release retry. */
    CHECK(reports==9 && !host_key);
    expect(7,B1_LANG2,0);expect(8,0,0);
    clean();
    puts("PROFILE_RECOVERY PASS");
#endif
    puts("HID_PASS");
    exit(0);
}
