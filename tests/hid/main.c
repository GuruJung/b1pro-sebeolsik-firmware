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
static bool custom,win;
uint8_t zmk_keymap_highest_layer_active(void) {return (win ? 2 : 0)+(chord ? 1 : 0);}
struct zmk_behavior_binding *get_zmk_keymap(uint8_t layer,uint8_t pos) {
    static struct zmk_behavior_binding fn, base;
    fn.behavior_dev=custom?"KEY_PRESS":"TRANS";
    base.behavior_dev="KEY_PRESS";
    base.param1=pos==48 ? H : pos==39 ? LEFT_BRACKET : pos==40 ? RIGHT_BRACKET : CAPS;
    if (!pos) base.param1=custom ? A : ESC;
    return (layer & 1)?&fn:&base;
}
int zmk_ble_active_profile_index(void) {return profile;}
uint8_t zmk_ble_is_connected(void) {return connected;}
struct zmk_endpoint_instance zmk_endpoints_selected(void) {
    return (struct zmk_endpoint_instance){.transport=transport};
}
static struct zmk_hid_keyboard_report logbuf[256];
extern struct zmk_adapative_nkro adapative_nkro;
static bool native=true;
static int consumer_reports;
int zmk_endpoints_send_report(uint16_t page) {
    if (page==HID_USAGE_CONSUMER) {
        consumer_reports++;
        return 0;
    }
    CHECK(page==HID_USAGE_KEY && reports<256);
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
    ZMK_EVENT_RAISE(new_zmk_position_state_changed((struct zmk_position_state_changed){
        .position=pos,.state=down,.timestamp=k_uptime_get()}));
}
static void action(int pos) {chord=true;position(pos,true);chord=false;position(pos,false);}
/* Mirror the pinned keymap's KEY_PRESS binding which forwards the
 * original position timestamp to the keycode event. */
static void physical_esc(bool down) {
    int64_t when=k_uptime_get();
    ZMK_EVENT_RAISE(new_zmk_position_state_changed((struct zmk_position_state_changed){
        .position=0,.state=down,.timestamp=when}));
    ZMK_EVENT_RAISE(zmk_keycode_state_changed_from_encoded(B1_ESC,down,when));
}
static void escape_tap(void) {physical_esc(true);physical_esc(false);}
static void clean(void) {
    CHECK(!adapative_nkro.kb_keys_count && !adapative_nkro.nkro_bits_count);
    CHECK(!zmk_hid_get_keyboard_report()->body.modifiers);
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

static void expect_start(void) {
    k_msleep(155);
    CHECK(reports==2);
    expect(0,B1_LANG2,0);expect(1,0,0);clean();
    reports=0;
}

static void check_startup(void) {
    native=false;
    ready=true;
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
    escape_tap();CHECK(reports==4);expect(0,B1_LANG2,0);expect(2,41,0);
    reports=0;
    select_link(ZMK_TRANSPORT_USB);
    escape_tap();k_msleep(150);CHECK(reports==4);
    expect(0,B1_LANG2,0);expect(2,41,0);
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
    physical_esc(true);key(C_VOL_UP,true);key(C_VOL_UP,false);physical_esc(false);
    CHECK(consumer_reports==4 && reports==6);
    expect(2,B1_LANG2,0);expect(4,B1_ESC,0);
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
    /* An Esc failure after LANG2 must clear the guard and restore Native. */
    for (int edge=1;edge<=2;edge++) {
        reports=downstream_presses=downstream_releases=0;
        fail_next=2+edge;escape_tap();
        CHECK(reports==(edge==1?4:5) && !host_key);
        expect(0,B1_LANG2,0);expect(1,0,0);
        expect(2,41,0);expect(3,0,0);
        if (edge==2) expect(4,0,0);
        CHECK(downstream_presses==1 && downstream_releases==1);
        reports=0;
        escape_tap();
        CHECK(reports==2);expect(0,41,0);expect(1,0,0);
        tap(9);expect(2,9,0);clean();
        action(48);action(42);expect_kf();
    }
    /* A second failed release must schedule a retry without another Esc. */
    reports=0;failed_esc_releases=2;escape_tap();
    CHECK(reports==5 && host_key==B1_ESC);
    k_msleep(80);
    CHECK(reports==6 && !host_key);
    expect(0,B1_LANG2,0);expect(1,0,0);expect(2,41,0);expect(3,0,0);
    expect(4,0,0);expect(5,0,0);
    tap(9);expect(6,9,0);clean();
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
    /* A later key cancels the guard, not the English request. */
    physical_esc(true);key(225,true);key(225,false);physical_esc(false);
    CHECK(reports==6);expect(0,B1_LANG2,0);expect(2,B1_ESC,0);
    escape_tap();CHECK(reports==10);
    toggle_language(0);reports=0;
    physical_esc(true);position(50,true);position(50,false);physical_esc(false);
    CHECK(reports==4);expect(0,B1_LANG2,0);expect(2,B1_ESC,0);
    escape_tap();CHECK(reports==8);
    toggle_language(0);expect_kf();
    /* A failed pending tap stops the batch before LANG2, but not Esc. */
    reports=0;tap(14);fail_next=1;escape_tap();
    CHECK(reports==4);expect(0,21,0);expect(1,0,0);expect(2,B1_ESC,0);expect(3,0,0);
    action(48);action(42);expect_kf();
    reports=0;
    tap(14); /* Pending Korean r, LANG2, then stock Esc. */
    CHECK(!reports);
    downstream_presses=downstream_releases=0;
    physical_esc(true);
    CHECK(reports==5);
    expect(0,21,0);expect(1,0,0);expect(2,B1_LANG2,0);expect(3,0,0);expect(4,41,0);
    CHECK(host_key==41);
    physical_esc(false);
    CHECK(reports==6);expect(5,0,0);clean();
    CHECK(downstream_presses==1 && downstream_releases==1);
    printf("ESC_SYNC %s",transport==ZMK_TRANSPORT_BLE?"BLE":"USB");
    for (int i=0;i<reports;i++) printf(" %d",logbuf[i].body.keys[0]);
    puts("");
    /* Replay kf -> Esc x3 -> kf. Only one Esc and one LANG2 reach HID.
     * Wireless listeners still get each edge. A vi command ends the run. */
    toggle_language(0);
    reports=0;
    expect_kf();
    downstream_presses=downstream_releases=0;
    escape_tap();position(80,true);position(80,false);escape_tap();escape_tap();
    CHECK(reports==8 && downstream_presses==3 && downstream_releases==3);
    expect(4,B1_LANG2,0);expect(5,0,0);expect(6,41,0);expect(7,0,0);
    clean();
    tap(14);tap(9);
    CHECK(reports==12);expect(8,14,0);expect(10,9,0);
    printf("ESC_REPEAT %s",transport==ZMK_TRANSPORT_BLE?"BLE":"USB");
    for (int i=0;i<reports;i++) printf(" %d",logbuf[i].body.keys[0]);
    puts("");
    /* Five presses straddling the former 1 s cutoff, as seen in Notes. */
    toggle_language(0);
    reports=0;
    expect_kf();
    downstream_presses=downstream_releases=0;
    for (int i=0;i<5;i++) {
        if (i) k_msleep(260);
        escape_tap();
    }
    CHECK(reports==8 && downstream_presses==5 && downstream_releases==5);
    expect(4,B1_LANG2,0);expect(5,0,0);expect(6,41,0);expect(7,0,0);
    tap(14);tap(9);
    CHECK(reports==12);expect(8,14,0);expect(10,9,0);clean();
    printf("ESC_FIVE %s",transport==ZMK_TRANSPORT_BLE?"BLE":"USB");
    for (int i=0;i<reports;i++) printf(" %d",logbuf[i].body.keys[0]);
    puts("");
    /* Also recover when only the host changed language. */
    win=true;
    for(int i=0;i<3;i++) {
        int first=reports;
        escape_tap();
        expect(first,B1_LANG2,0);expect(first+1,0,0);
        expect(first+2,41,0);expect(first+3,0,0);
        CHECK(reports==first+4);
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
    expect_kf();escape_tap();tap(14);tap(9);
    CHECK(reports==12);
    expect(4,B1_LANG2,0);expect(5,0,0);expect(6,41,0);expect(7,0,0);
    expect(8,14,0);expect(10,9,0);
    toggle_language(0);expect_kf();
    /* A new shortcut remains usable immediately after synchronization. */
    reports=0;
    escape_tap();key(225,true);escape_tap();key(225,false);
    CHECK(reports==8);expect(5,B1_ESC,2);expect(6,0,2);
    toggle_language(0);expect_kf();
    reports=0;
    escape_tap();chord=true;escape_tap();chord=false;
    CHECK(reports==6);expect(4,B1_ESC,0);expect(5,0,0);
    toggle_language(0);expect_kf();
    reports=0;
    escape_tap();custom=true;escape_tap();custom=false;
    CHECK(reports==6);expect(4,B1_ESC,0);expect(5,0,0);
    toggle_language(0);expect_kf();
    /* Notes also reproduced after a committed word. No pending jamo. */
    reports=0;
    expect_kf();tap(B1_SPACE);escape_tap();tap(14);tap(9);
    CHECK(reports==14);
    expect(4,B1_SPACE,0);expect(5,0,0);expect(6,B1_LANG2,0);expect(7,0,0);
    expect(8,41,0);expect(9,0,0);expect(10,14,0);expect(12,9,0);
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
    k_msleep(450);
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
