#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace Gt4Music {

/// The three ATRAC9 formats of GT7's songs, and the size of a superframe in each. All have 1024 samples in one, so a
/// place in the file is a place in the music.
inline constexpr std::array<std::array<std::uint8_t, 4>, 3> kFormats{{
    {0xfe, 0x74, 0x0d, 0xf0}, {0xfe, 0x74, 0x0f, 0xf0}, {0xfe, 0x74, 0x17, 0xf0}}};
inline constexpr std::array<std::size_t, 3> kSuperframeBytes{448, 512, 768};
inline constexpr std::size_t kSuperframeSamples = 1024;

/// Interleaved stereo at 48 kHz as whole superframes; the last one ends in silence.
std::vector<std::uint8_t> EncodeSong(std::span<const std::int16_t> pcm, std::size_t format);

} // namespace Gt4Music
