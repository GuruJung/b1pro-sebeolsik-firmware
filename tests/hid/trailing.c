#include <zephyr/kernel.h>
#include <zmk/event_manager.h>
#include <zmk/events/keycode_state_changed.h>

/* Same position as the vendor wireless reconnect listener, after HID. */
int downstream_presses, downstream_releases;
static int after_hid(const zmk_event_t *eh) {
    if (as_zmk_keycode_state_changed(eh)->state) downstream_presses++;
    else downstream_releases++;
    return ZMK_EV_EVENT_BUBBLE;
}
ZMK_LISTENER(after_hid,after_hid);
ZMK_SUBSCRIPTION(after_hid,zmk_keycode_state_changed);
