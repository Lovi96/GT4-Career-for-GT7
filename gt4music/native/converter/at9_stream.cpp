#include "at9_stream.h"

#include <algorithm>

#include "at9_encoder.h"

namespace Gt4Music {

std::vector<std::uint8_t> EncodeSong(std::span<const std::int16_t> pcm, std::size_t format) {
    At9Encoder encoder{kFormats[format]};
    const std::size_t count = (pcm.size() / 2 + kSuperframeSamples - 1) / kSuperframeSamples;
    std::vector<std::uint8_t> out(count * kSuperframeBytes[format]);
    std::vector<std::int16_t> piece((kSuperframeSamples + At9Encoder::kFrame) * 2);
    for (std::size_t i = 0; i < count; ++i) {
        const std::size_t from = i * kSuperframeSamples * 2, n = std::min(piece.size(), pcm.size() - from);
        std::fill(piece.begin(), piece.end(), std::int16_t{0});
        std::copy_n(pcm.begin() + static_cast<std::ptrdiff_t>(from), n, piece.begin());
        encoder.Encode(piece, std::span{out}.subspan(i * kSuperframeBytes[format], kSuperframeBytes[format]));
    }
    return out;
}

} // namespace Gt4Music
