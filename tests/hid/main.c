#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zmk/event_manager.h>
#include <zmk/events/keycode_state_changed.h>
#include <zmk/events/position_state_changed.h>
#include <zmk/events/endpoint_changed.h>
#include <zmk/endpoints.h>
#include <zmk/hid.h>
#include <dt-bindings/zmk/keys.h>
#include "sebeol.h"
#include <zmk/behavior.h>
LOG_MODULE_REGISTER(zmk, CONFIG_ZMK_LOG_LEVEL);
#define CHECK(x) do {if (!(x)) {printf("FAIL line %d %s\n",__LINE__,#x);exit(1);}}while(0)
K_MSGQ_DEFINE(zmk_hog_keyboard_msgq, 1, 16, 1);
static int profile, reports, fail_next;
static bool chord;
static bool connected=true;
static int failed_releases, host_key;
extern int downstream_presses, downstream_releases;
extern volatile uint8_t b1_launcher_conflicts;
static enum zmk_transport transport = ZMK_TRANSPORT_USB;
uint8_t macro_running;
bool get_fn_win_lock(void) {return false;}
static bool custom;
uint8_t zmk_keymap_highest_layer_active(void) {return chord ? 1 : 0;}
struct zmk_behavior_binding *get_zmk_keymap(uint8_t layer,uint8_t pos) {
    static struct zmk_behavior_binding fn, base;
    fn.behavior_dev=custom?"KEY_PRESS":"TRANS";
    base.behavior_dev="KEY_PRESS";
    base.param1=pos==48 ? H : CAPS;
    return layer?&fn:&base;
}
int zmk_ble_active_profile_index(void) {return profile;}
uint8_t zmk_ble_is_connected(void) {return connected;}
struct zmk_endpoint_instance zmk_endpoints_selected(void) {
    return (struct zmk_endpoint_instance){.transport=transport};
}
static struct zmk_hid_keyboard_report logbuf[256];
extern struct zmk_adapative_nkro adapative_nkro;
static bool native=true;
int zmk_endpoints_send_report(uint16_t page) {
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
static void clean(void) {
    CHECK(!adapative_nkro.kb_keys_count && !adapative_nkro.nkro_bits_count);
    CHECK(!zmk_hid_get_keyboard_report()->body.modifiers);
}
static void expect(int first,int code,int mods) {
    CHECK(first<reports);
    CHECK(logbuf[first].body.keys[0]==code);
    CHECK(logbuf[first].body.modifiers==mods);
}
void main(void) {
    setvbuf(stdout,NULL,_IOLBF,0);
    key(225,true);
    for(int i=4;i<=10;i++)key(i,true);
    CHECK(adapative_nkro.nkro_bits_count==1);
    for(int i=10;i>=4;i--)key(i,false);
    key(225,false);
    tap(11);tap(57);tap(44);tap(14);tap(14);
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
    action(48);
    CHECK(!b1_launcher_conflicts);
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
    action(48);
    reports=0;
    fail_next=1;tap(9);clean();
    tap(9);expect(2,9,0);
    action(48);tap(14);
    transport=ZMK_TRANSPORT_BLE;
    ZMK_EVENT_RAISE(new_zmk_endpoint_changed((struct zmk_endpoint_changed){.endpoint=zmk_endpoints_selected()}));
    k_msleep(450);
    CHECK(reports==4);
    action(48);tap(9);expect(4,14,0);
    profile++;
    tap(9);expect(6,9,0);
    action(48);
    uint8_t byte=0;
    while (!k_msgq_put(&zmk_hog_keyboard_msgq,&byte,K_NO_WAIT)) {}
    tap(9);CHECK(reports==8);
    tap(9);expect(8,9,0);
    clean();
    k_msgq_purge(&zmk_hog_keyboard_msgq);
    action(48);
    connected=false;
    downstream_presses=downstream_releases=reports=0;
    tap(9);
    CHECK(!reports && downstream_presses==1 && downstream_releases==1);
    connected=true;
    action(48);
    tap(9);
    CHECK(reports==2 && downstream_presses==2 && downstream_releases==2);
    reports=0;
    failed_releases=2;
    tap(9);
    CHECK(reports==3 && host_key==14);
    k_msleep(80);
    CHECK(reports==4 && !host_key);
    action(48);
    failed_releases=2;
    tap(9);
    CHECK(reports==7 && host_key==14);
    profile++;
    k_msleep(80);
    CHECK(reports==7);
    clean();
#endif
    puts("HID_PASS");
    exit(0);
}
