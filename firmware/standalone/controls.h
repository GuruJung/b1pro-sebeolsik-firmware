// SPDX-License-Identifier: MIT
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

int b1_read_setting(const char *key, void *dest, size_t size);
void b1_controls_load(void);
int b1_controls_reset(void);
void b1_controls_cancel(void);
void b1_control_edge(bool win_lock, bool down);
uint8_t b1_binding_layer(uint8_t layer, uint32_t position, bool pressed);
bool b1_block_win(uint8_t layer, uint32_t position, bool pressed);
