================================================================================
  GT4 CAREER FOR GRAN TURISMO 7
  The Gran Turismo 4 career, rebuilt inside GT7
  Version 1.2.0, for GT7 1.73 and 1.71 on RyGT
================================================================================

You have 10,000 credits, a lot full of worn-out used cars and a map where every
hall is already open. Win the Sunday Cup, take your licences and work your way
up to Formula GT and (twenty)four hours at Le Mans.

  111 event books  |  475 races  |  133 prize cars
  90 track layouts  |  16 endurance races


FEATURES
--------------------------------------------------------------------------------

* One book per event series. Win every race in it and the prize car is yours.

* GT4's own numbers. Lap counts, prize money, prize cars and prices follow
  GT4's data wherever GT7 has the track or the car.

* All the big events. 1000 Miles!, All Japan GT, DTM, Formula GT, one-makes for
  20 car makers, dirt and snow events, and endurance races of up to four hours.

* Used car dealer. 51 cars a week on a 100-week calendar, with up to 349,999 km
  on the clock, needing engine and chassis repairs.

* Rare finished cars. In about half of the weeks the used car dealer has one of
  34 tuned cars with a racing livery, made by GT7 itself for the Power Pack.
  Racing cars with liveries turn up among the Legend Cars, too.

* Honest AI. 16 cars in every race, full pace on Hard, no rubber banding.
  Rivals can slip up when you pressure them.

* Real strategy. Faster tyre wear and fuel use in the long events, and rain on
  the tracks that support it.

* A-Spec points. Win in a weaker car for more points like in GT4.

* Randomizer. Random prize cars, hidden prizes and random dealers, all with a
  seed you can share with friends.

* Gran Turismo Sophy. If you use RyGT's Sophy AI folder, the races on the
  layouts she knows say (Sophy) in their name and description.

* No roulette tickets. The daily workout gives none, and the Cafe's Extra Menus
  pay 10,000 Cr instead. The installer lets you keep them if you want.


WHAT'S DIFFERENT FROM THE DEFAULT CAMPAIGN
--------------------------------------------------------------------------------

* Calendar: days pass by GT4's rules. A race costs a day as soon as it starts,
  even if you quit it.

* Progression: everything is open from day one. Only licences, money and the
  right car hold you back.

* Starting money: 10,000 Cr like in GT4.

* Race starts: rolling or standing, by GT4's rule for that track. In default
  GT7 nearly all are rolling, with you at the back.

* PP limits: none. You only see a suggested PP.

* Selling cars: works offline.

* Collector level: no longer locks tuning parts, engine swaps or missions.

* Prices: GT4's for the cars and parts both games share, and the rest is
  brought in line.


INSTALL
--------------------------------------------------------------------------------

1. You need GT7 1.73 or 1.71 set up with RyGT's Offline mode profile, and
   Python 3.10 or newer with "Add python.exe to PATH" ticked:
   https://www.python.org/downloads/

2. Close the game and the launcher, unzip the mod and run install.bat.

3. Drag your RyGT folder into the window and answer the questions. The first
   time, GT7 opens and closes by itself for a moment.

4. For a fresh career, first move this save file somewhere safe:
   <RyGT folder>\user\savedata\CUSA24769\_sd\gt7offline\gt7save.bin
   (older RyGT versions call it gt7s173.bin on GT7 1.73)

uninstall.bat puts the original game files back. The installer never edits your
save.

Updating:  unzip the new version over the old folder and run install.bat again.
           It remembers your answers and your seed.

Linux:     ./install.sh --rygt "/path/to/RyGT"
           (not tested with this version)


GT7 1.73 OR 1.71?
--------------------------------------------------------------------------------

The installer sees which version you have and builds the career for it. 1.73 is
the full one. 1.71 has no Autumn Ring, no SUGO and not every car, so there:

* 23 races run on other tracks, for about the same distance.

* The BMW Z8 stands in for the M5 '05, the Ferrari F430 for the F355 and the
  Renault 4 for the 2CV, and the Civic Race pays the Garage RCR Civic.

* 2CV Classics is a Renault 4 race, 4L Classics.

The 1.71 version has not been tried in the game yet. Bug reports are welcome!


TROUBLESHOOTING
--------------------------------------------------------------------------------

* "Python was not found"
  Install Python and tick "Add python.exe to PATH".

* "shop_catalog_1710.json was not found"
  GT7 creates this file itself. Start GT7 from RyGTLauncher with the Offline
  mode profile once, close the game and run install.bat again.

* The installer times out while reading the tables
  Start GT7 once so its shaders can compile, close it, then run:
  install.bat --timeout 240

* "Unsupported Gran Turismo 7.exe"
  The game isn't version 1.73 or 1.71 with RyGT's Offline mode profile, or
  another mod has changed it (uninstall that mod first). Nothing has been
  changed.

Not every race has been driven yet, and the long endurance races are the least
tested. Bug reports are welcome!


THANKS
--------------------------------------------------------------------------------

Special thanks to Ric for providing a very good base to start on, most of the
used car dealer and week logic and the inspiration for this project!

Fan project, not affiliated with Sony Interactive Entertainment or Polyphony
Digital. The 34 dealer photos are edited from GT7's own pictures; apart from
them it contains no game files. MIT License for everything else, see the LICENSE
file.
