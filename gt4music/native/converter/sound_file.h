#pragma once

#include <filesystem>

#include "gt4_song.h"

namespace Gt4Music {

/// A FLAC, MP3 or WAV file, on Windows also an M4A, as 48 kHz stereo. Empty when it cannot be read.
std::vector<float> ReadSoundFile(const std::filesystem::path& path);

/// Stereo from one sample rate to 48 kHz.
std::vector<float> To48k(const std::vector<float>& stereo, unsigned rate);

} // namespace Gt4Music
