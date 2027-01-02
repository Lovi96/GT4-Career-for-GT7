<div align="center">

# 🏁 GT4 Career for Gran Turismo 7

**The Gran Turismo 4 career, rebuilt inside GT7.**<br>
For GT7 1.73 and 1.71 on RyGT

### [⬇️ Download the latest version](https://github.com/Lovi96/GT4-Career-for-GT7/releases/latest)

[Features](#-features) • [What's different](#-whats-different-from-the-default-campaign) • [Install](#-install) • [GT4's map and music](#-optional-the-gt4-converters) • [GT7 1.71](#-gt7-173-or-171) • [Troubleshooting](#-troubleshooting) • [Changelog](CHANGELOG.txt)

</div>

You have 10,000 credits, a lot full of worn-out used cars and a map where every hall is already open. Win the Sunday Cup, take your licences and work your way up to Formula GT and twenty-four hours at Le Mans.

<div align="center">

| Event books | Races | Prize cars | Track layouts | Endurance races |
|:---:|:---:|:---:|:---:|:---:|
| **133** | **475** | **133** | **90** | **16** |

</div>

## 🏆 Features

### The career
- **One book per event series.** Win every race in it and the prize car is yours.
- **GT4's own numbers.** Lap counts, prize money, prize cars and prices follow GT4's data wherever GT7 has the track or the car.
- **All the big events.** 1000 Miles!, All Japan GT, DTM, Formula GT, one-makes for 20 car makers, dirt and snow events, and endurance races of up to 24 hours.
- **A-Spec points.** Win in a weaker car for more points like in GT4.
- **Missions and Circuit Experience at GT4 pay.** The missions GT4 had pay the same as there, and the rest follows the same idea: a track's Circuit Experience with gold everywhere pays about as much as one of GT4's missions.
- **Power Pack at GT4 pay.** If you own it, its races pay what the closest GT4 event did, and every credit reward on its map is 10,000 Cr.
- **No roulette tickets.** The daily workout gives none, and the Café's Extra Menus pay 10,000 Cr instead. The installer lets you keep them if you want.

### The cars
- **Used car dealer.** 51 cars a week on a 100-week calendar, with up to 349,999 km on the clock, needing engine and chassis repairs.
- **Rare finished cars.** In about half of the weeks the used car dealer has one of 34 tuned cars with a racing livery, made by GT7 itself for the Power Pack. Racing cars with liveries turn up among the Legend Cars, too.
- **Randomizer.** Random prize cars, hidden prizes and random dealers, all with a seed you can share with friends.

### The races
- **Honest AI.** 16 cars in every race, full pace on Hard, no rubber banding. Rivals can slip up when you pressure them.
- **Real strategy.** Faster tyre wear and fuel use in the long events, and rain on the tracks that support it.
- **Stop a long race and go on later.** The endurance races, 1000 Miles! and Formula GT save themselves every lap: quit, or close the game, and start the race again with the same car. You keep your place, laps, fuel and tyre wear, and the time of day, the weather and the wet road are as you left them.
- **GT4's time of day.** The sun stands as high as it did on that track in GT4: Route 5 is raced at night, Hong Kong and Seattle in the evening sun.
- **Gran Turismo Sophy.** If you use RyGT's Sophy AI folder, the races on the layouts she knows say (Sophy) in their name and description.

### The GT4 feeling
- **GT4's map and golden cursor** in the menus, and **GT4's music** in the menus and races, with two [optional converters](#-optional-the-gt4-converters). They need your own GT4 with its GT4.VOL unpacked, or for the music just your own FLAC or MP3 files.
- **Quick menu books.** L1 and R1 jump to the previous and next category in the Café's list of menu books, in its archive and among the races of a track.

## 🔀 What's different from the default campaign

| | With GT4 Career |
|---|---|
| **Progression** | Everything is open from day one. Only licences, money and the right car hold you back. |
| **Calendar** | Days pass by GT4's rules. A race costs a day as soon as it starts, even if you quit it. |
| **Starting money** | 10,000 Cr like in GT4. |
| **Race starts** | Rolling or standing, by GT4's rule for that track. In default GT7 nearly all are rolling, with you at the back. |
| **PP limits** | None. You only see a suggested PP. |
| **Selling cars** | Works offline, for GT4 money: about 20% of the new price, less with mileage. |
| **Collector level** | No longer locks tuning parts, engine swaps or missions. |
| **Prices** | GT4's for the cars and parts both games share, and the rest is brought in line. |

## 📥 Install

1. You need **GT7 1.73 or 1.71** set up with RyGT's *Offline mode* profile, and [Python 3.10 or newer](https://www.python.org/downloads/) with *Add python.exe to PATH* ticked.
2. Close the game and the launcher, unzip the mod and run `install.bat`.
3. Drag your RyGT folder into the window and answer the questions. The first time, GT7 opens and closes by itself for a moment.
4. For a fresh career, first move this save file somewhere safe:
   ```
   <RyGT folder>\user\savedata\CUSA24769\_sd\gt7offline\gt7save.bin
   ```
   Older RyGT versions call it `gt7s173.bin` on GT7 1.73.

**Updating:** unzip the new version over the old folder and run `install.bat` again. It remembers your answers and your seed. From a version before 1.4.1, GT7 opens and closes by itself once more.

**Removing:** `uninstall.bat` puts the original game files back. The installer never edits your save.

**Linux:** `./install.sh --rygt "/path/to/RyGT"` (not tested with this version)

## 🎶 Optional: the GT4 converters

These bring more of GT4 into GT7 1.73 and 1.71. Each one works alone, with or without the career, and in any order.

> [!IMPORTANT]
> **You have to decrypt GT4.VOL yourself first.**
>
> There are no pictures and no music of GT4 in this mod. The converters make them on your PC from your own copy of GT4, and they can only do that once you have decrypted and unpacked its GT4.VOL. Without that there is no GT4 map, no GT4 cursor and no GT4 music. The one exception: the Music Converter also takes GT4's songs as your own FLAC or MP3 files, without any GT4 files.

| | What it needs |
|---|---|
| **Map and cursor** | The unpacked GT4.VOL |
| **Menu and race music** | The unpacked GT4.VOL, your FLAC/MP3 files, or both |
| **The career** | Neither |

- **`GT4 Menu Converter.bat`:** GT4's map as the World Map, sliding along with the place you choose, and GT4's golden arrow as the cursor in the menus.
- **`GT4 Music Converter.bat`:** GT4's songs in the menus and races, going round as in GT4 and as loud as GT7's own. The label and the Showcase show their names. Where a song is missing, GT7's own music plays. It takes a few minutes and up to 700 MB.

**How to use them:**
1. Unpack GT4.VOL with a GT4 VOL extractor. You need to do that only once: both converters use the same folder.
2. Close the game and the launcher and run the converter.
3. Drop your RyGT folder and your GT4 folder into the window. It finds what it needs and only reads your GT4 files.

Run it again to convert again or to remove it.

<details>
<summary><b>Why does GT4.VOL have to be unpacked, and why does the music take so long?</b></summary>

The GT4 disc holds the game's files in this one huge archive, compressed and encrypted, so the converters can't find anything in it.

GT4 has its menu music only as notes and short instrument sounds, which the PS2 plays live. The converter has to play and record every song first.

</details>

**Linux:** `./gt4-menu-converter.sh` and `./gt4-music-converter.sh` (not tested with this version)

## 🎮 GT7 1.73 or 1.71?

The installer and the converters see which version you have. Every feature works on both, but 1.71 has no Autumn Ring, no SUGO and not every car, so there:

- 23 races run on other tracks, for about the same distance.
- The BMW Z8 stands in for the M5 '05, the Ferrari F430 for the F355 and the Renault 4 for the 2CV, and the Civic Race pays the Garage RCR Civic.
- 2CV Classics is a Renault 4 race, 4L Classics.
- The used car dealer has 24 of the 34 rare finished cars, and fewer Legend Cars have a racing livery.

> [!NOTE]
> The 1.71 version, with its endurance saves and converters, has only been checked outside the game. Nobody has tried it in the game yet, so keep a copy of your save. Bug reports are welcome!

## 🔧 Troubleshooting

| Message or problem | What to do |
|---|---|
| **"Python was not found"** | Install Python and tick *Add python.exe to PATH*. |
| **"shop_catalog_1710.json was not found"** | GT7 creates this file itself. Start GT7 from RyGTLauncher with the *Offline mode* profile once, close the game and run `install.bat` again. |
| **The installer times out while reading the tables** | Start GT7 once so its shaders can compile, close it, then run `install.bat --timeout 240`. |
| **A GT4 converter says that GT4 is still packed, or finds no map or music** | It needs the folder with the unpacked files of GT4.VOL, not the disc image and not GT4.VOL itself. |
| **"gt4music.exe is missing" or can't be started, or "Some car pictures could not be made" because of gt4pictures.exe** | Some antivirus programs block these. Allow them there and unpack the zip again. |
| **"Unsupported Gran Turismo 7.exe"** | The game isn't version 1.73 or 1.71 with RyGT's *Offline mode* profile, or another mod has changed it (uninstall that mod first). Nothing has been changed. |

Not every race has been driven yet. Saving and going on in an endurance race has been tried in the game on 1.73, but none has been driven for its full new length yet. Bug reports are welcome: [open an issue](https://github.com/Lovi96/GT4-Career-for-GT7/issues).

## 💛 Thanks

Special thanks to **Ric** for providing a solid foundation to build upon, most of the used car dealer and week logic and the inspiration for this project!

<sub>Fan project, not affiliated with Sony Interactive Entertainment or Polyphony Digital. It contains no pictures and no music from the games: the photos of the rare finished cars and the icons of the RX-8 paints are made on your PC from your own GT7. [MIT License](LICENSE). The Music Converter uses LibAtrac9 by Alex Barney (MIT License) and miniaudio by David Reid (public domain or MIT-0); their license texts are in [gt4music/native/converter](gt4music/native/converter). The installer's gt4pictures uses the BC7 decoder of texture2ddecoder by K0lb3 (MIT License) and bimg by Branimir Karadzic (BSD 2-Clause License), see [LICENSE-bc7.txt](native/pictures/LICENSE-bc7.txt), and stb_image by Sean Barrett (public domain or MIT License).</sub>
