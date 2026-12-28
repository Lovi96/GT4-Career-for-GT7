// GT4's music for GT7, from the player's own copy of GT4 or music files; the mod holds none of it. The installer runs
// this program (gt4music/convert.py).
//
//     gt4music <folder for the result> <GT4's files or ""> <music files or "">
//     gt4music "" <GT4's files or ""> <music files or "">        only tells what it finds
//
// GT7 streams its songs from files in its archives. ../gt4_music.c gives it these instead: each song of GT7's menus
// and races becomes a tune of GT4 in the same format (ATRAC9), so that the game decodes, mixes and fades it as its own.
// gt4_music.bin says which song becomes what, with the marks between which a tune goes round, its name for the label and
// its length for the Showcase. GT7's songs without a tune of GT4's stay as they are.

#include <algorithm>
#include <atomic>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <map>
#include <mutex>
#include <optional>
#include <set>
#include <string>
#include <string_view>
#include <thread>
#include <utility>
#include <vector>

#include "at9_stream.h"
#include "gt4_loop.h"
#include "gt4_race_songs.h"
#include "gt4_song.h"
#include "music_files.h"
#include "sound_file.h"

#ifdef _WIN32
#include <windows.h>

#include <shellapi.h>
#endif

namespace Gt4Music {

namespace {

namespace fs = std::filesystem;
using u8 = std::uint8_t;
using u32 = std::uint32_t;
using u64 = std::uint64_t;

// ---- What plays where. Change it here. ----

/// GT4's menu tunes: the file in its music\us folder, which of the file's tunes, the track of the first
/// official soundtrack CD with the same music (0: none), its name (the CD's, or GT4's menu), and its loudness
/// in LUFS. That is the median of GT7's own songs in the same menu, measured in 1.73. Only the cafe and the course
/// lists, which are quieter in GT7 (-12.7 and -14.8), are as loud as the map here. Last, what a file with it may
/// be called (see WantedSong).
struct Tune {
    const char* file;
    unsigned index;
    int cd;
    const char* title;
    double lufs;
    const char* names;
};
enum TuneId : u8 { Map1, Map2, Map3, Map4, Map5, HomeTune, GtAutoTune, LicenseTune, MissionTune, HallTune, PowerSpeed, ReplayTheater, ArcadeTune, Race1, Race2, Race3, Race4, Race5, TuneCount, kMostTunes = 200 }; // from TuneCount on: g_race
constexpr Tune kTunes[TuneCount] = {
    {"map", 0, 10, "Hypnosis", -11.7, "hypnosis|worldmap1"},
    {"map", 1, 9, "The Motorious Zone", -11.7, "themotoriouszone|worldmap2"},
    {"map", 2, 0, "World Map 3", -11.7, "worldmap3"},
    {"map", 3, 11, "An Old Bassman", -11.7, "anoldbassman|worldmap4"},
    {"map", 4, 0, "World Map 5", -11.7, "worldmap5"},
    {"home", 0, 14, "Be At Home", -11.4, "beathome|home"},
    {"gtauto", 0, 13, "Don't Kick Yourself", -11.6, "dontkickyourself|gtauto"},
    {"license", 0, 0, "License Center", -10.6, "licensecenter|licencecenter|licencecentre|license"},
    {"mission", 0, 12, "Mission Impossible", -10.1, "missionimpossible|mission"},
    {"hall", 0, 0, "Hall", -11.7, "hall"},
    {"powerspeed", 0, 0, "Power & Speed", -10.9, "powerandspeed|powerspeed"},
    {"replaytheater", 0, 0, "Replay Theater", -11.2, "replaytheater|replaytheatre"},
    {"arcade", 0, 17, "Light Velocity Ver.II", -10.3, "lightvelocityverii|lightvelocityver2|arcade"},
    {"race", 0, 15, "From The East To The West", -11.7, "fromtheeasttothewest|raceevents1"},
    {"race", 1, 0, "Race Events 2", -11.7, "raceevents2"},
    {"race", 2, 16, "Endless Journey Ver.I", -11.7, "endlessjourneyveri|endlessjourneyver1|raceevents3"},
    {"race", 3, 0, "Race Events 4", -11.7, "raceevents4"},
    {"race", 4, 0, "Race Events 5", -11.7, "raceevents5"},
};
constexpr double kRaceLufs = -8.8; // the median of GT7's race songs
constexpr const char* kArtist = "Gran Turismo 4";
constexpr const char* kGenre = "Lounge"; // one that GT7 has a name for; see GenreOf

/// GT7's menus and the tunes they play. The songs of a menu take turns with its tunes.
enum Menu : u8 { Home, GtAuto, License, Mission, Cafe, Circuits, Scapes, Online, Map, Dealers, Courses, Races, MenuCount };
const std::vector<TuneId> kMenuTunes[MenuCount] = {
    /* Home     */ {HomeTune},
    /* GtAuto   */ {GtAutoTune},
    /* License  */ {LicenseTune},
    /* Mission  */ {MissionTune},
    /* Cafe     */ {HallTune},
    /* Circuits */ {PowerSpeed},
    /* Scapes   */ {ReplayTheater},
    /* Online   */ {ArcadeTune},
    /* Map      */ {Map1, Map2, Map3, Map4, Map5},
    /* Dealers  */ {Map1, Map2, Map3, Map4, Map5},
    /* Courses  */ {Race1, Race2, Race3, Race4, Race5},
    /* Races    */ {}, // see ShareRaceSongs
};

// -------------------------------------------

struct Song {
    Menu menu;
    const char* name;
    u64 bytes;
    double seconds;
};
constexpr Song kSongs[] = {
#define SONG(menu, name, bytes, seconds) {menu, name, bytes, seconds},
#include "gt7_menu_songs.inc"
#include "gt7_race_songs.inc"
#undef SONG
};

std::size_t FormatOf(const Song& song) {
    const double size = static_cast<double>(song.bytes) / (song.seconds * 48000 / kSuperframeSamples);
    return size < 480 ? 0 : size < 640 ? 1 : 2;
}

constexpr std::size_t kFadeSuperframes = 234; // 5 seconds
constexpr int kMade = 6;                      // counts up when the tunes are made differently

fs::path g_notes;                           // GT4's music folder
std::optional<FoundSong> g_own[TuneCount];  // the player's music files with the menu tunes
fs::path g_store;                           // where the made tunes are kept
std::vector<RaceSong> g_race;               // GT4's race songs: the tunes from TuneCount on
std::map<const Song*, TuneId> g_race_tunes; // which of them GT7's race songs become
bool g_there[TuneCount];                    // the menu tunes that the player has
double g_loop_end[TuneCount];               // in seconds, before the tune is made; 0: it has no loop

// GT4's music folder: the given one, one at most four levels below it, or one that is beside it or above it, for a
// player who gives another folder of GT4's files.
fs::path FindNotes(const fs::path& root) {
    std::error_code error;
    if (root.empty() || fs::exists(root / "map.sqt", error)) return root;
    for (const char* below : {"us", "music/us", "extracted/music/us"}) {
        if (fs::exists(root / below / "map.sqt", error)) return root / below;
    }
    for (fs::recursive_directory_iterator it{root, fs::directory_options::skip_permission_denied, error}, end; !error && it != end; it.increment(error)) {
        if (it.depth() >= 4) it.disable_recursion_pending();
        if (it->path().filename() == "map.sqt") return it->path().parent_path();
    }
    fs::path up = fs::weakly_canonical(root, error);
    for (int i = 0; i < 3 && up.has_relative_path(); ++i) {
        up = up.parent_path();
        std::error_code none;
        for (fs::directory_iterator it{up / "music", none}, end; !none && it != end; it.increment(none)) {
            if (fs::exists(it->path() / "map.sqt", error)) return it->path();
        }
    }
    return {};
}

// GT4's folder with the race songs, which is beside its music folder: extracted\bgm\us.
fs::path FindRaceFolder(const fs::path& root) {
    std::error_code error;
    const auto has_songs = [&](const fs::path& folder) {
        for (fs::directory_iterator it{folder, error}, end; !error && it != end; it.increment(error)) {
            if (IsRaceSong(it->path())) return true;
        }
        return false;
    };
    if (!g_notes.empty()) {
        const fs::path beside = fs::weakly_canonical(g_notes, error);
        if (const fs::path folder = beside.parent_path().parent_path() / "bgm" / beside.filename(); has_songs(folder)) return folder;
    }
    if (root.empty()) return {};
    if (has_songs(root)) return root;
    for (fs::recursive_directory_iterator it{root, fs::directory_options::skip_permission_denied, error}, end; !error && it != end; it.increment(error)) {
        if (it.depth() >= 4) it.disable_recursion_pending();
        std::error_code ignored;
        if (it->is_directory(ignored) && has_songs(it->path())) return it->path();
    }
    return {};
}

// GT4's songs as they are looked for in the player's music files.
constexpr struct {
    const char *title, *artist, *genre;
    WantedSong wanted;
} kRaceSongs[] = {
#define RACE(title, artist, genre, titles, artists, versions, only_version) {title, artist, genre, {titles, artists, versions, only_version}},
#include "gt4_race_songs.inc"
#undef RACE
};

std::string Letters(std::string_view text) {
    std::string letters;
    for (const char c : text) {
        if (std::isalnum(static_cast<unsigned char>(c))) letters += static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    }
    return letters;
}

// Finds the menu tunes and, but for those of the PS2 copy, the race songs.
void FindOwnFiles(const fs::path& folder) {
    std::vector<WantedSong> wanted;
    for (const Tune& tune : kTunes) wanted.push_back({tune.names, "", "", false, tune.cd, tune.cd ? CdSeconds(tune.cd) : 0});
    for (const auto& song : kRaceSongs) wanted.push_back(song.wanted);
    std::vector<std::optional<FoundSong>> found = FindSongs(folder, wanted);
    for (int id = 0; id < TuneCount; ++id) g_own[id] = std::move(found[id]);
    const std::size_t ps2 = g_race.size();
    for (std::size_t i = 0; i < std::size(kRaceSongs); ++i) {
        const auto& song = kRaceSongs[i];
        auto& own = found[TuneCount + i];
        if (!own || std::any_of(g_race.begin(), g_race.begin() + static_cast<std::ptrdiff_t>(ps2), [&](const RaceSong& race) { return Letters(race.title) == Letters(song.title); })) continue;
        // Without the remix it is not that version.
        std::string title = song.title;
        if (*song.wanted.versions && !own->version) title.resize(title.rfind('('));
        while (title.ends_with(' ')) title.pop_back();
        g_race.push_back({std::move(own->file), std::move(title), song.artist, song.genre, own->seconds > 0 ? own->seconds : 200, true});
    }
}

std::vector<u8> ReadFile(const fs::path& path) {
    std::ifstream file{path, std::ios::binary};
    return {std::istreambuf_iterator<char>{file}, {}};
}

// What a tune is made from: the file on the CD, the notes and their sounds, or, where the CD's track is over
// too early, all three; empty when the player has neither.
struct Sources {
    fs::path cd, notes, sounds;

    std::vector<fs::path> Files() const {
        std::vector<fs::path> files;
        for (const fs::path* path : {&cd, &notes, &sounds}) {
            if (!path->empty()) files.push_back(*path);
        }
        return files;
    }
};

std::string NameOf(int id) {
    if (id < TuneCount) return std::string{kTunes[id].file} + std::to_string(kTunes[id].index + 1);
    const RaceSong& song = g_race[id - TuneCount];
    return song.own_file ? Letters(song.title) : song.file.stem().string();
}

Sources SourcesOf(TuneId id) {
    const Tune& tune = kTunes[id];
    Sources sources;
    if (g_own[id]) sources.cd = g_own[id]->file;
    if (!sources.cd.empty() && !NeedsNotes(tune.cd)) return sources;
    std::error_code error;
    const fs::path notes = g_notes / (std::string{tune.file} + ".sqt"), sounds = g_notes / (std::string{tune.file} + ".ins");
    if (!g_notes.empty() && fs::exists(notes, error) && fs::exists(sounds, error)) sources.notes = notes, sources.sounds = sounds;
    return sources;
}

double LoopEndOf(TuneId id, const Sources& sources) {
    if (!sources.cd.empty()) {
        const int track = kTunes[id].cd;
        const bool known = track && std::abs(g_own[id]->seconds - CdSeconds(track)) < 1 && !(NeedsNotes(track) && sources.notes.empty());
        return known ? CdLoopEnd(track) : g_own[id]->seconds; // or somewhat before: see FindLoop
    }
    return SongLoopEnd(ReadFile(sources.notes), kTunes[id].index);
}

// Which of its menu's tunes a song becomes: those the player has, in turns.
std::optional<TuneId> TuneOf(const Song& song) {
    if (song.menu == Races) {
        const auto it = g_race_tunes.find(&song);
        return it == g_race_tunes.end() ? std::nullopt : std::optional{it->second};
    }
    std::vector<TuneId> there;
    for (const TuneId id : kMenuTunes[song.menu]) {
        if (g_there[id]) there.push_back(id);
    }
    if (there.empty()) return std::nullopt;
    std::size_t place = 0;
    for (const Song* s = &song; s != kSongs && s[-1].menu == song.menu; --s) ++place;
    // One that is too short for its tune's loop takes the next tune.
    for (std::size_t i = 0; i < there.size(); ++i) {
        const TuneId id = there[(place + i) % there.size()];
        if (g_loop_end[id] + 1 < song.seconds) return id;
    }
    return there[place % there.size()];
}

// Gives each of GT7's race songs one of GT4's. The few that both games have stay themselves. For the others
// the longest of the one goes with the longest of the other, so that nearly all fit; one that does not is
// faded out. GT7 has more songs, so some of GT4's get two; when the player has only a few of GT4's, the other
// places stay GT7's own.
void ShareRaceSongs() {
    std::vector<const Song*> songs;
    std::vector<int> tunes;
    bool few = false;
    for (int i = 0; i < static_cast<int>(g_race.size()); ++i) tunes.push_back(i);
    for (const Song& song : kSongs) {
        if (song.menu != Races) continue;
        std::string_view name = song.name;
        for (const std::string_view start : {"GT4_Race_", "Ando_"}) {
            if (name.starts_with(start)) name.remove_prefix(start.size());
        }
        const auto same = name.size() == std::strlen(song.name) ? tunes.end() : std::find_if(tunes.begin(), tunes.end(), [&](int i) { return Letters(g_race[i].title) == Letters(name); });
        if (same == tunes.end()) {
            songs.push_back(&song);
        } else {
            g_race_tunes[&song] = static_cast<TuneId>(TuneCount + *same);
            tunes.erase(same);
        }
    }
    if (tunes.empty()) return;
    if (tunes.size() > songs.size()) tunes.resize(songs.size());
    if (tunes.size() * 2 < songs.size()) few = true;
    std::stable_sort(songs.begin(), songs.end(), [](const Song* a, const Song* b) { return a->seconds > b->seconds; });
    std::stable_sort(tunes.begin(), tunes.end(), [](int a, int b) { return g_race[a].seconds > g_race[b].seconds; });
    std::vector<int> times(g_race.size());
    for (std::size_t i = 0; i < songs.size(); ++i) {
        int tune = i < tunes.size() ? tunes[i] : -1;
        if (tune < 0 && few) break;
        if (tune < 0) {
            // The shorter ones that are left get the longest that fits and was not given twice yet.
            for (const int t : tunes) {
                if (g_race[t].seconds <= songs[i]->seconds + 1 && (tune < 0 || times[t] < times[tune])) tune = t;
            }
            if (tune < 0) tune = tunes.back();
        }
        ++times[tune];
        g_race_tunes[songs[i]] = static_cast<TuneId>(TuneCount + tune);
    }
}

// The genre of a race song as GT7 calls it.
const char* GenreOf(std::string_view genre) {
    constexpr std::pair<std::string_view, const char*> kGenres[] = {
        {"Rock", "Rock"}, {"Fusion", "Rock"}, {"Techno", "Electronic"}, {"Breakbeat", "Electronic"}, {"Funk", "Funk"}, {"Hip Hop", "HipHop"}, {"Classical", "Classic"}};
    for (const auto& [start, name] : kGenres) {
        if (genre.starts_with(start)) return name;
    }
    return nullptr;
}

// ---- Making ----

/// How long a made tune is, and where it goes round (samples; both 0: it does not).
struct Made {
    char mark[4]{'M', 'A', 'D', 'E'};
    u32 superframes = 0, loop_start = 0, loop_end = 0;
};

/// A song of GT7 in gt4_music.bin, as ../gt4_music.c reads it. All text ends with a 0.
struct Entry {
    char song[48], file[48];
    u32 song_bytes, format;       // GT7's own song: the size of its audio, its ATRAC9 format
    u32 file_bytes;               // of the tune; behind its end it begins again
    u32 loop_start, loop_end;     // samples; both 0: it does not go round
    u32 samples, bytes;           // the length the song gets; both 0: it keeps its own
    u32 tune, milliseconds, room; // for the Showcase: which tune, how long it is heard, how long GT7's own song is
    char title[72], artist[72], genre[24];
    u32 unused[2];
};
static_assert(sizeof(Entry) == 312);

std::mutex g_mutex;
std::vector<Entry> g_entries;
std::set<std::string> g_wanted; // the files of g_entries
std::vector<std::string> g_unread;
std::atomic<bool> g_disk_full{false};
u32 g_done = 0, g_tunes = 0;

// Names every file by what it is made from.
u64 HashOf(TuneId id, const std::vector<fs::path>& sources) {
    u64 hash = 1469598103934665603ull;
    const auto add = [&](u64 value) { hash = (hash ^ value) * 1099511628211ull; };
    add(kMade);
    add(id);
    for (const fs::path& path : sources) {
        std::error_code error;
        add(fs::file_size(path, error));
        add(static_cast<u64>(fs::last_write_time(path, error).time_since_epoch().count()));
        for (const wchar_t c : path.filename().wstring()) add(static_cast<u64>(c));
    }
    return hash;
}

bool Write(const fs::path& path, const void* data, std::size_t size) {
    fs::path unfinished = path;
    unfinished += ".part";
    std::ofstream file{unfinished, std::ios::binary | std::ios::trunc};
    file.write(static_cast<const char*>(data), static_cast<std::streamsize>(size));
    file.close();
    std::error_code error;
    if (file) fs::rename(unfinished, path, error);
    if (file && !error) return true;
    fs::remove(unfinished, error);
    g_disk_full = true;
    return false;
}

FinishedTune MakeTune(TuneId id) {
    Music notes, music;
    if (id >= TuneCount) {
        const RaceSong& song = g_race[id - TuneCount];
        music.stereo = song.own_file ? ReadSoundFile(song.file) : ReadAds(song.file);
    } else {
        const Sources sources = SourcesOf(id);
        const Tune& tune = kTunes[id];
        if (!sources.notes.empty()) notes = RenderSong(ReadFile(sources.notes), ReadFile(sources.sounds), tune.index);
        if (!sources.cd.empty()) music = LoopCdTrack(tune.cd, ReadSoundFile(sources.cd), notes.stereo.empty() ? nullptr : &notes);
        else music = std::move(notes);
    }
    return music.stereo.empty() ? FinishedTune{} : FinishTune(std::move(music), id < TuneCount ? kTunes[id].lufs : kRaceLufs);
}

// The tune as long as a song it does not fit: from its beginning again while there is room, and faded out at the end.
Pcm Fitted(const Pcm& tune, std::size_t superframes) {
    Pcm pcm(superframes * kSuperframeSamples * 2);
    const std::size_t round = (tune.size() / 2 + kSuperframeSamples - 1) / kSuperframeSamples * kSuperframeSamples * 2;
    for (std::size_t i = 0; i < pcm.size(); ++i) {
        const std::size_t at = i % round;
        pcm[i] = at < tune.size() ? tune[at] : std::int16_t{0};
    }
    const std::size_t fade = std::min(pcm.size(), kFadeSuperframes * kSuperframeSamples * 2), from = pcm.size() - fade;
    for (std::size_t i = 0; i < fade; ++i) {
        const float left = 1.0f - static_cast<float>(i) / static_cast<float>(fade);
        pcm[from + i] = static_cast<std::int16_t>(static_cast<float>(pcm[from + i]) * left * left);
    }
    return pcm;
}

template <std::size_t N>
void Put(char (&to)[N], std::string_view text) {
    std::size_t size = std::min(text.size(), N - 1);
    while (size < text.size() && size && (static_cast<u8>(text[size]) & 0xc0) == 0x80) --size; // not within a letter
    std::memset(to, 0, N);
    std::memcpy(to, text.data(), size);
}

// Makes what the given songs need of a tune. `is_new`: some of it was not there from the last time.
bool Make(TuneId id, const std::vector<const Song*>& songs, bool& is_new) {
    std::vector<fs::path> sources{id < TuneCount ? SourcesOf(id).Files() : std::vector<fs::path>{g_race[id - TuneCount].file}};
    char hash[24];
    std::snprintf(hash, sizeof(hash), "-%016llx", static_cast<unsigned long long>(HashOf(id, sources)));
    const std::string name = NameOf(id).substr(0, 14) + hash;

    FinishedTune tune;
    const auto load = [&] {
        is_new = true;
        if (tune.pcm.empty()) tune = MakeTune(id);
        return !tune.pcm.empty();
    };
    Made made;
    const std::string made_name = name + ".inf";
    const std::vector<u8> kept = ReadFile(g_store / made_name);
    if (kept.size() == sizeof(made) && !std::memcmp(kept.data(), made.mark, sizeof(made.mark))) {
        std::memcpy(&made, kept.data(), sizeof(made));
    } else {
        if (!load()) return false;
        made.superframes = static_cast<u32>((tune.pcm.size() / 2 + kSuperframeSamples - 1) / kSuperframeSamples);
        made.loop_start = static_cast<u32>(tune.loop_start), made.loop_end = static_cast<u32>(tune.loop_end);
        if (!Write(g_store / made_name, &made, sizeof(made))) return false;
    }

    const bool race = id >= TuneCount;
    const RaceSong* const song_of_race = race ? &g_race[id - TuneCount] : nullptr;
    std::vector<Entry> entries;
    std::set<std::string> files{made_name};
    for (const Song* song : songs) {
        Entry entry{};
        const std::size_t format = FormatOf(*song), size = kSuperframeBytes[format];
        const u64 room = song->bytes / size, samples = room * kSuperframeSamples;
        const bool goes_round = !race && made.loop_start < made.loop_end && made.loop_end + 4 * kSuperframeSamples < samples;
        const bool shorter = race && made.superframes < room;
        const bool as_it_is = goes_round || shorter;
        const std::string file = name + "-" + std::to_string(format) + (as_it_is ? "" : "-" + std::to_string(room)) + ".at9";
        std::error_code error;
        const u64 bytes = (as_it_is ? made.superframes : room) * size;
        if (fs::file_size(g_store / file, error) != bytes || error) {
            if (!load()) return false;
            const std::vector<u8> audio = EncodeSong(as_it_is ? tune.pcm : Fitted(tune.pcm, room), format);
            if (audio.size() != bytes || !Write(g_store / file, audio.data(), audio.size())) return false;
        }
        files.insert(file);
        Put(entry.song, song->name);
        Put(entry.file, file);
        entry.song_bytes = static_cast<u32>(song->bytes);
        for (const u8 byte : kFormats[format]) entry.format = entry.format << 8 | byte;
        entry.file_bytes = static_cast<u32>(bytes);
        double seconds = std::min<double>(made.superframes, static_cast<double>(room)) * kSuperframeSamples / 48000;
        if (goes_round) {
            entry.loop_start = made.loop_start, entry.loop_end = made.loop_end;
            seconds = made.loop_end / 48000.0;
        } else if (shorter) {
            entry.samples = static_cast<u32>(made.superframes * kSuperframeSamples), entry.bytes = static_cast<u32>(bytes);
        }
        entry.tune = id;
        entry.milliseconds = static_cast<u32>(seconds * 1000);
        entry.room = static_cast<u32>(song->seconds * 1000);
        const char* const from = race ? song_of_race->own_file ? " (file)" : " (PS2)" : !g_own[id] ? " (PS2)" : kTunes[id].cd ? " (CD)" : " (file)";
        Put(entry.title, (race ? song_of_race->title : std::string{kTunes[id].title}) + from);
        Put(entry.artist, race && !song_of_race->artist.empty() ? song_of_race->artist : kArtist);
        const char* const genre = race ? GenreOf(song_of_race->genre) : kGenre;
        Put(entry.genre, genre ? genre : "");
        entries.push_back(entry);
    }
    const std::lock_guard lock{g_mutex};
    g_entries.insert(g_entries.end(), entries.begin(), entries.end());
    g_wanted.insert(files.begin(), files.end());
    return true;
}

// Tells the player what was found where.
void WriteFound(int menu_tunes) {
    std::ofstream file{g_store / "found.txt", std::ios::binary | std::ios::trunc};
    const auto text = [](const fs::path& path) {
        const std::u8string name = path.u8string();
        return std::string{name.begin(), name.end()};
    };
    file << menu_tunes << " of GT4's " << static_cast<int>(TuneCount) << " menu tunes and " << g_race.size() << " of its " << std::size(kRaceSongs) << " race songs\r\n\r\nMenus\r\n";
    for (int id = 0; id < TuneCount; ++id) {
        file << "  " << kTunes[id].title << ": " << (g_own[id] ? text(g_own[id]->file.filename()) : g_there[id] ? "PS2 copy" : "not found, GT7's own music plays") << "\r\n";
    }
    file << "\r\nRaces\r\n";
    for (const RaceSong& song : g_race) file << "  " << song.artist << " - " << song.title << ": " << (song.own_file ? text(song.file.filename()) : "PS2 copy") << "\r\n";
    for (const std::string& name : g_unread) file << "\r\nThis one could not be read: " << name << "\r\n";
    if (g_race.size() >= std::size(kRaceSongs)) return;
    file << "\r\nRace songs that were not found\r\n";
    for (const auto& song : kRaceSongs) {
        const auto same = [&](const RaceSong& race) { return Letters(race.artist) == Letters(song.artist) && Letters(song.title).starts_with(Letters(race.title)); };
        if (std::none_of(g_race.begin(), g_race.end(), same)) file << "  " << song.artist << " - " << song.title << "\r\n";
    }
}

int Run(const fs::path& out, const fs::path& gt4, const fs::path& own) {
    std::error_code error;
    if (!gt4.empty()) {
        g_notes = FindNotes(gt4);
        if (const fs::path folder = FindRaceFolder(gt4); !folder.empty()) g_race = FindRaceSongs(folder);
    }
    if (!own.empty()) FindOwnFiles(own);
    if (g_race.size() > kMostTunes - TuneCount) g_race.resize(kMostTunes - TuneCount);
    ShareRaceSongs();
    int menu_tunes = 0;
    for (int id = 0; id < TuneCount; ++id) {
        const Sources sources = SourcesOf(static_cast<TuneId>(id));
        if (sources.Files().empty()) continue;
        g_there[id] = true;
        g_loop_end[id] = LoopEndOf(static_cast<TuneId>(id), sources);
        ++menu_tunes;
    }
    std::printf("found %d %d %zu %zu\n", menu_tunes, static_cast<int>(TuneCount), g_race.size(), std::size(kRaceSongs));
    std::fflush(stdout);
    if (out.empty() || menu_tunes + g_race.size() == 0) return 0;

    g_store = out / "gt4_music";
    fs::create_directories(g_store, error);
    fs::remove(out / "gt4_music.bin", error); // GT7's own music while this one is not complete
    std::map<TuneId, std::vector<const Song*>> needed;
    for (const Song& song : kSongs) {
        if (const auto id = TuneOf(song)) needed[*id].push_back(&song);
    }
    std::vector<std::pair<TuneId, std::vector<const Song*>>> work{needed.begin(), needed.end()};
    g_tunes = static_cast<u32>(work.size());
    std::atomic<std::size_t> next{0};
    const auto worker = [&] {
        for (std::size_t i; (i = next++) < work.size() && !g_disk_full;) {
            const TuneId id = work[i].first;
            bool good = false, is_new = false;
            try {
                good = Make(id, work[i].second, is_new);
            } catch (const std::exception&) {
            }
            const std::lock_guard lock{g_mutex};
            if (!good && !g_disk_full) {
                g_unread.push_back(NameOf(id));
                std::printf("unreadable %s\n", g_unread.back().c_str());
            }
            // The song, and what it was made from: gt4music/convert.py has the words for the player.
            const bool race = id >= TuneCount;
            const RaceSong* const song = race ? &g_race[id - TuneCount] : nullptr;
            const char* const from = !good ? "unreadable" : !is_new ? "kept" : race ? song->own_file ? "file" : "disc" : g_own[id] ? "file" : "notes";
            std::printf("made %u %u %s %s\n", ++g_done, g_tunes, from, race ? (song->artist + " - " + song->title).c_str() : kTunes[id].title);
            std::fflush(stdout);
        }
    };
    std::vector<std::thread> threads;
    // Each has up to 300 MB of music in memory.
    for (unsigned i = std::clamp(std::thread::hardware_concurrency(), 2u, 7u) - 1; i > 0; --i) threads.emplace_back(worker);
    for (std::thread& thread : threads) thread.join();
    if (g_disk_full) {
        std::printf("failed\n");
        return 1;
    }

    WriteFound(menu_tunes);
    for (fs::directory_iterator it{g_store, error}, end; !error && it != end; it.increment(error)) {
        const auto type = it->path().extension();
        if ((type == ".at9" || type == ".inf" || type == ".part") && !g_wanted.contains(it->path().filename().string())) {
            std::error_code ignored;
            fs::remove(it->path(), ignored);
        }
    }
    if (g_entries.empty()) return 0;
    std::sort(g_entries.begin(), g_entries.end(), [](const Entry& a, const Entry& b) { return std::strcmp(a.song, b.song) < 0; });
    const u32 head[4]{0x4d345447, 1, static_cast<u32>(g_entries.size()), sizeof(Entry)}; // GT4M
    std::vector<u8> table(sizeof(head) + g_entries.size() * sizeof(Entry));
    std::memcpy(table.data(), head, sizeof(head));
    std::memcpy(table.data() + sizeof(head), g_entries.data(), g_entries.size() * sizeof(Entry));
    if (!Write(out / "gt4_music.bin", table.data(), table.size())) {
        std::printf("failed\n");
        return 1;
    }
    std::printf("songs %zu\n", g_entries.size()); // of GT7 that are GT4's now
    return 0;
}

} // namespace

} // namespace Gt4Music

int main(int argc, char** argv) {
    std::vector<std::filesystem::path> args;
#ifdef _WIN32
    // The names of folders in full: main has only what fits the system's old code page.
    (void)argv;
    LPWSTR* const wide = CommandLineToArgvW(GetCommandLineW(), &argc);
    for (int i = 1; wide && i < argc; ++i) args.emplace_back(wide[i]);
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
#else
    for (int i = 1; i < argc; ++i) args.emplace_back(argv[i]);
#endif
    if (args.size() != 3) {
        std::puts("gt4music <folder for the result> <GT4's files or \"\"> <music files or \"\">");
        return 2;
    }
    try {
        return Gt4Music::Run(args[0], args[1], args[2]);
    } catch (const std::exception& e) {
        std::printf("failed %s\n", e.what());
        return 1;
    }
}
