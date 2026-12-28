#include "sound_file.h"

#include <algorithm>
#include <cstdio>
#include <cstring>

#define MA_NO_DEVICE_IO
#define MA_NO_THREADING
#define MA_NO_ENCODING
#define MA_NO_GENERATION
#define MA_NO_RESOURCE_MANAGER
#define MA_NO_NODE_GRAPH
#define MA_NO_ENGINE
#include "miniaudio.h"

#ifdef _WIN32
#include <windows.h>

#include <mfapi.h>
#include <mfidl.h>
#include <mfreadwrite.h>
#endif

namespace Gt4Music {

namespace {

constexpr std::size_t kMostSeconds = 1200;

bool GoodRate(unsigned rate) {
    return rate >= 8000 && rate <= 192000;
}

// FLAC, MP3 and WAV.
std::vector<float> ReadPlain(const std::filesystem::path& path, unsigned& rate) {
    const ma_decoder_config wanted = ma_decoder_config_init(ma_format_f32, 0, 0); // channels and rate as they are
    ma_decoder decoder;
#ifdef _WIN32
    if (ma_decoder_init_file_w(path.c_str(), &wanted, &decoder) != MA_SUCCESS) return {};
#else
    if (ma_decoder_init_file(path.c_str(), &wanted, &decoder) != MA_SUCCESS) return {};
#endif
    std::vector<float> stereo;
    rate = decoder.outputSampleRate;
    if (const unsigned channels = decoder.outputChannels; (channels == 1 || channels == 2) && GoodRate(rate)) {
        std::vector<float> piece(std::size_t{65536} * channels);
        while (stereo.size() < std::size_t{rate} * 2 * kMostSeconds) {
            ma_uint64 frames = 0;
            const ma_result result = ma_decoder_read_pcm_frames(&decoder, piece.data(), 65536, &frames);
            for (std::size_t i = 0; i < frames; ++i) {
                stereo.push_back(piece[i * channels]);
                stereo.push_back(piece[i * channels + channels - 1]);
            }
            if (result != MA_SUCCESS || !frames) break;
        }
    }
    ma_decoder_uninit(&decoder);
    return stereo;
}

#ifdef _WIN32
// What else Windows can play: M4A, WMA.
template <class T>
struct Com {
    T* p = nullptr;
    ~Com() {
        if (p) p->Release();
    }
    T* operator->() const { return p; }
};

std::vector<float> ReadWithWindows(const std::filesystem::path& path, unsigned& rate) {
    constexpr DWORD kStream = static_cast<DWORD>(MF_SOURCE_READER_FIRST_AUDIO_STREAM);
    Com<IMFSourceReader> reader;
    if (FAILED(MFCreateSourceReaderFromURL(path.c_str(), nullptr, &reader.p))) return {};
    Com<IMFMediaType> wanted, given;
    if (FAILED(MFCreateMediaType(&wanted.p))) return {};
    wanted->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Audio);
    wanted->SetGUID(MF_MT_SUBTYPE, MFAudioFormat_Float);
    if (FAILED(reader->SetCurrentMediaType(kStream, nullptr, wanted.p)) || FAILED(reader->GetCurrentMediaType(kStream, &given.p))) return {};
    UINT32 channels = 0, samples = 0;
    given->GetUINT32(MF_MT_AUDIO_NUM_CHANNELS, &channels);
    given->GetUINT32(MF_MT_AUDIO_SAMPLES_PER_SECOND, &samples);
    if (channels < 1 || channels > 2 || !GoodRate(samples)) return {};
    rate = samples;
    std::vector<float> stereo;
    while (stereo.size() < std::size_t{samples} * 2 * kMostSeconds) {
        DWORD flags = 0;
        Com<IMFSample> sample;
        if (FAILED(reader->ReadSample(kStream, 0, nullptr, &flags, nullptr, &sample.p)) || (flags & (MF_SOURCE_READERF_ERROR | MF_SOURCE_READERF_CURRENTMEDIATYPECHANGED))) return {};
        if (sample.p) {
            Com<IMFMediaBuffer> buffer;
            BYTE* data = nullptr;
            DWORD size = 0;
            if (FAILED(sample->ConvertToContiguousBuffer(&buffer.p)) || FAILED(buffer->Lock(&data, nullptr, &size))) return {};
            for (std::size_t i = 0; i < size / sizeof(float); ++i) {
                float value;
                std::memcpy(&value, data + i * sizeof(float), sizeof(float));
                stereo.push_back(value);
                if (channels == 1) stereo.push_back(value);
            }
            buffer->Unlock();
        }
        if (flags & MF_SOURCE_READERF_ENDOFSTREAM) break;
    }
    return stereo;
}
#endif

} // namespace

std::vector<float> ReadSoundFile(const std::filesystem::path& path) {
    unsigned rate = 0;
    std::vector<float> stereo = ReadPlain(path, rate);
#ifdef _WIN32
    if (stereo.empty()) {
        const HRESULT com = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        if (SUCCEEDED(MFStartup(MF_VERSION, MFSTARTUP_LITE))) {
            stereo = ReadWithWindows(path, rate);
            MFShutdown();
        }
        if (SUCCEEDED(com)) CoUninitialize();
    }
#endif
    return stereo.empty() ? stereo : To48k(stereo, rate);
}

} // namespace Gt4Music
