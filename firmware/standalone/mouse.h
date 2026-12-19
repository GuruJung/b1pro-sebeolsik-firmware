// SPDX-License-Identifier: MIT
#pragma once
#include <zmk/hid.h>

// HID ID, eight buttons, X, Y, wheel and AC Pan. GATT omits the ID.
static const uint8_t b1_idle_mouse[6] = {ZMK_HID_REPORT_ID_MOUSE};
