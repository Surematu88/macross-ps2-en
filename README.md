# Chou Jikuu Yousai Macross (PS2) — English Translation

🇬🇧 English | 🇪🇸 [Versión en español](https://github.com/Surematu88/macross-ps2-es)

English translation of **Chou Jikuu Yousai Macross** (超時空要塞マクロス), the 2003 PlayStation 2 game based on *The Super Dimension Fortress Macross*.

Translation by **Surematu88**, with AI assistance (Claude).

![Title screen](screenshots/title_screen.png)

**About this project:** I made this translation because I love the Macross saga, and this game was only released in Japan. After the Spanish version, I wanted English-speaking fans to be able to enjoy it too. I hope you like it!

## 🚀 Next big update: 2-player co-op mode

We're building a split-screen co-op mode from scratch, something the original game never had: its files only held a few mentions of players 3 and 4 and an unused screen mode.

- **Split screen:** each player gets their own camera and HUD.
- **Your own fighter and controller**, in your own colors from takeoff onward.
- **Tougher enemies:** they attack both players.

| ![Co-op mode menu](screenshots/coop/en_1_menu.png) | ![Select fighter P1](screenshots/coop/en_2_select_fighter.png) |
|---|---|
| ![Split-screen takeoff](screenshots/coop/en_3_takeoff.png) | ![Split-screen combat](screenshots/coop/en_4_combat.png) |

**What's next?** We're still running gameplay tests and tuning everything for the second player: their HUD, their in-game logic and how each half of the screen behaves. We're also working on the radio, player interactions and audio, making sure the PS2 has enough resources for it all. Every step is tested on real PS2 hardware. More news soon!

## What's new in v3

- Fixed the ship descriptions on the SELECT FIGHTER screen (Free Battle), which were cut off at the edge of the screen. Ships unlock as you progress through the game.
- Fixed the lowercase p and q in the text font, whose tails looked cut off (for example, on the memory card screen).
- Improved compression of the loading screens, as there was some slowness in transitions on real hardware.

## What's included

- Story dialogue, briefings and in-flight radio (with subtitles), translated directly from Japanese.
- Menus, options, stage select with episode titles and descriptions, records and card collection.
- Control screens for TYPE A, B and C (FIGHTER, GERWALK and BATTROID).
- Memory card messages and save screens.
- Redesigned title screen and 21 loading screens.

## Screenshots

| | |
|---|---|
| ![Briefing room](screenshots/briefing_earth.png) | ![Briefing room](screenshots/briefing_emergency.png) |
| ![Briefing room](screenshots/briefing_valkyrie.png) | ![In-flight radio subtitles](screenshots/radio_subtitles.png) |

## What you need

This patch **does not include the game**. You need your own copy of the Japanese ISO:

| | |
|---|---|
| Game | Chou Jikuu Yousai Macross (Japan) |
| Serial | SLPM-654.05 |
| Size | 1,230,897,152 bytes |
| CRC32 | `F26325E2` |
| MD5 | `026bd41c9f3b0d55346ad634251eed51` |
| SHA-1 | `6b05ceb347cf16d687c3a247c7164dd9ce844227` |

If your ISO doesn't match these values, the patch won't apply.

## How to apply the patch

Download `Macross_PS2_English_v3.xdelta` from the **Releases** section of this repository.

### Windows (Delta Patcher)

1. Open [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher).
2. Under **Original file**, select the Japanese ISO.
3. Under **XDelta patch**, select `Macross_PS2_English_v3.xdelta`.
4. Click **Apply patch**.

### Linux, macOS or Windows (xdelta3)

```bash
xdelta3 -d -s "Chou Jikuu Yousai Macross (Japan).iso" Macross_PS2_English_v3.xdelta "Macross (English).iso"
```

The resulting ISO is 1,254,105,088 bytes and its MD5 is `5ec7d9c05b9bf8e102ad0d459bd9502d`.

## Work done

- Translation from Japanese to English, using the official English names from the Macross series.
- New title screen: English logo **The Super Dimension Fortress SDF-1 Macross** and a new background (the title video rebuilt from an original image).
- In-game images containing Japanese text re-edited into English (stage select, episode titles, control screens, records, save screens, loading screens).
- A disabled game feature was found and re-enabled to show the in-flight radio dialogue as subtitles; their position was also adjusted and the background strip improved for better readability, without clashing with the HUD.
- Executable (ELF) modified to insert the text.

**Internal HDD and USB:** from the internal HDD it works with Neutrino from the **master** branch (v1.9.0-beta3-19-g603b9ba or later); over USB it also works with stable releases from 1.8 onwards ([reference](https://github.com/ps2max32/neutrino/issues/142#issuecomment-7600422100)).

## Artwork

The images were redesigned from the game's originals, staying faithful to them.

<img src="art/loading_screens/LOAD_10.png" width="320" alt="Loading screen">
<img src="art/loading_screens/LOAD_12.png" width="320" alt="Loading screen">
<img src="art/loading_screens/LOAD_13.png" width="320" alt="Loading screen">
<img src="art/loading_screens/LOAD_14.png" width="320" alt="Loading screen">

All images are in the [art](art/) folder. The 21 final loading screens are in [art/loading_screens](art/loading_screens/) (1024x768). To put them back into the game use [tools/loading_screens.py](tools/loading_screens.py) (details in [FORMAT.md](tools/FORMAT.md)).

**256x256 cover for PSBBN/OPL:** [art/cover/SLPM_654.05.png](art/cover/SLPM_654.05.png). With the PSBBN Definitive Project installer, copy it to `icons/art/SLPM_654.05.png` inside the project folder before installing or syncing games; the installer uses it as the game's cover in PSBBN and does not download another one.

## Status

- Tested on **PCSX2 2.8.2**.
- Tested on a **real PS2** with **PSBBN v5** (internal drive, exFAT) and over **USB**, using **Neutrino from the master branch**.

Want to translate it into another language? See the [tools and guide](tools/FORMAT.md).

## Credits

- Translation and testing: **@Surematu88**, with AI assistance (Claude)
- Original game: © 1982, 1984, 1987 BIG WEST · © BANDAI 2003 · © SEGA / SEGA-AM2 2003

This is a free fan project. No ISO or game files are distributed: only the patch.

## Support the project

[![Support me on Ko-fi](https://img.shields.io/badge/Ko--fi-Support%20me-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/surematu88)

This project does not include or distribute the game; donations support the translation work and the improvements built from scratch.
