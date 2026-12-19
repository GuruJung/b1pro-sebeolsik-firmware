// SPDX-License-Identifier: MIT
// Required ABI of the immutable 071A radio archive. No transport is
// selected, no commands are parsed and nothing is sent or persisted.
// Saturation/wrap of these RAM diagnostics cannot enable a command.
#include <stdint.h>
#include <zephyr/sys/atomic.h>

static atomic_t refused_routes;
static atomic_t refused_requests;

void via_set_path(uint8_t path) {
    (void)path;
    atomic_inc(&refused_routes);
}

void raw_hid_receive(uint8_t *data, uint8_t length) {
    (void)data;
    (void)length;
    atomic_inc(&refused_requests);
}

#ifdef B1_TEST
bool b1_refused(int routes, int requests) {
    return atomic_get(&refused_routes) == routes && atomic_get(&refused_requests) == requests;
}
#endif
