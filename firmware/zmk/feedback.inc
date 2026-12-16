/* Included in the generated leds.c after the original output function.
 * The vendor timer keeps advancing. Only its final RGB output is masked. */
#include "b1_controls.h"

static struct k_spinlock b1_led_lock;
static enum b1_color b1_signal;
static unsigned b1_step;
static struct led_color b1_latest;
static void b1_tick(struct k_timer *timer);
static K_TIMER_DEFINE(b1_blink, b1_tick, NULL);

static void b1_cancel_feedback(void) {
    k_spinlock_key_t key=k_spin_lock(&b1_led_lock);
    b1_signal=B1_DARK;
    k_timer_stop(&b1_blink);
    k_spin_unlock(&b1_led_lock,key);
}

static bool b1_priority(const struct led *led) {
    return led->effect==&led_peer_state_effect[LED_PEER_STATE_RECOVER] ||
           led->effect==&led_peer_state_effect[LED_PEER_STATE_BAT_LOW];
}

static void set_color(struct led *led, struct led_color *color) {
    if (led != &leds[LED_BAT]) {
        b1_driver_color(led,color);
        return;
    }
    k_spinlock_key_t key=k_spin_lock(&b1_led_lock);
    b1_latest=*color;
    if (b1_priority(led))
        b1_signal=B1_DARK;
    if (!b1_signal) b1_driver_color(led,color);
    k_spin_unlock(&b1_led_lock,key);
}

static void b1_tick(struct k_timer *timer) {
    k_spinlock_key_t key=k_spin_lock(&b1_led_lock);
    if (b1_signal) {
        enum b1_color frame=b1_frame(b1_signal,b1_step++);
        if (frame==B1_RESTORE) {
            b1_signal=B1_DARK;
            b1_driver_color(&leds[LED_BAT],&b1_latest);
        } else {
            struct led_color color={0};
            /* led_color holds percentages after the vendor's RGB conversion. */
            if (frame) color.c[frame-1]=100;
            b1_driver_color(&leds[LED_BAT],&color);
            k_timer_start(timer,K_MSEC(B1_BLINK_MS),K_NO_WAIT);
        }
    }
    k_spin_unlock(&b1_led_lock,key);
}

void b1_feedback(enum b1_color color) {
    if (get_charge_led_state()==LED_BAT_LOW) return;
    k_spinlock_key_t key=k_spin_lock(&b1_led_lock);
    if (b1_priority(&leds[LED_BAT])) {
        k_spin_unlock(&b1_led_lock,key);
        return;
    }
    b1_signal=color;
    b1_step=0;
    k_timer_start(&b1_blink,K_NO_WAIT,K_NO_WAIT);
    k_spin_unlock(&b1_led_lock,key);
}
