#pragma once
#include <cstdint>

void decode_bc7(const uint8_t *block, uint32_t rgba[16]);  // 16 bytes -> 4 x 4 pixels
