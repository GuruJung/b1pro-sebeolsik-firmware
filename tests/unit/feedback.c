/* Drive the production overlay one timer expiry at a time. */
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
enum { LED_PEER_STATE_RECOVER, LED_PEER_STATE_BAT_LOW, LED_BAT_LOW=3, LED_BAT=4 };
struct led_color { uint8_t c[3]; };
static int led_peer_state_effect[2];
static struct led { const int *effect; } leds[5];
static struct led_color rgb[5];
static int charge;
static int get_charge_led_state(void) { return charge; }
static void b1_driver_color(struct led *led, struct led_color *c) {
    for (int i=0;i<3;i++) assert(c->c[i]<=100);
    rgb[led-leds]=*c;
}

typedef int k_spinlock_key_t;
struct k_spinlock { int locked; };
static int k_spin_lock(struct k_spinlock *s) { assert(!s->locked); return ++s->locked; }
static void k_spin_unlock(struct k_spinlock *s,int key) { assert(s->locked==key); s->locked=0; }
struct k_timer { int delay; };
#define K_TIMER_DEFINE(name,fn,stop) struct k_timer name={-1}
#define K_NO_WAIT 0
#define K_MSEC(x) (x)
#define k_timer_start(timer,ms,period) ((timer)->delay=(ms))
#define k_timer_stop(timer) ((timer)->delay=-1)
#include "../../firmware/zmk/feedback.inc"

static void tick(int delay) {
    assert(b1_blink.delay==delay);
    k_timer_stop(&b1_blink);
    b1_tick(&b1_blink);
}
int main(void) {
    struct led *bat=&leds[LED_BAT];
    struct led_color red={{100,0,0}}, green={{0,100,0}};
    for (int color=B1_RED;color<=B1_BLUE;color++) {
        b1_feedback(color);
        tick(0);
        for (int blink=0;blink<(color==B1_BLUE?3:2);blink++) {
            tick(150);
            for (int i=0;i<3;i++) assert(rgb[4].c[i]==(i==color-1?100:0));
            tick(150);
            for (int i=0;i<3;i++) assert(!rgb[4].c[i]);
        }
        tick(150);
        assert(b1_blink.delay==-1);
    }
    set_color(bat,&red);
    b1_feedback(B1_GREEN);
    tick(0);
    assert(!rgb[4].c[0]);
    tick(150);
    assert(rgb[4].c[1]==100);
    set_color(bat,&green);
    set_color(&leds[1],&red);
    assert(rgb[1].c[0]==100);
    tick(150);tick(150);tick(150);
    assert(!rgb[4].c[1]);
    tick(150);
    assert(rgb[4].c[1]==100 && b1_blink.delay==-1);
    b1_feedback(B1_BLUE);
    tick(0);
    bat->effect=&led_peer_state_effect[LED_PEER_STATE_RECOVER];
    set_color(bat,&red);
    tick(150);
    assert(rgb[4].c[0]==100);
    b1_feedback(B1_GREEN);
    assert(b1_blink.delay==-1);
    bat->effect=NULL;
    charge=LED_BAT_LOW;
    b1_feedback(B1_RED);
    assert(b1_blink.delay==-1);
    charge=0;
    b1_feedback(B1_BLUE);
    b1_cancel_feedback();
    assert(b1_blink.delay==-1);
    puts("Battery LED overlay, restore and priority OK");
}
