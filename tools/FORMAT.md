# Translation tools — Chou Jikuu Yousai Macross (PS2)

Scripts to translate *Chou Jikuu Yousai Macross* (SLPM-654.05) into any language that uses the Latin alphabet. They are the tools used for the English and Spanish translations, cleaned up so they can be reused. **No game text is included**: the text is extracted from your own ISO.

**License:** the scripts in this folder are MIT licensed (see [LICENSE](LICENSE)). The license covers only the scripts, not the game, its text, its images or the ISO, which belong to their owners.

## Contents

| File | What it does |
|---|---|
| `translate.py` | Full pipeline: `extract` (ISO → CSV spreadsheets) and `build` (spreadsheets → ISO). |
| `config.json` | All parameters: offsets, character table, box sizes, executable patches. |
| `bootdat.py` | Extracts and inserts the text in `BOOTDAT.CMP` (dialogue, menus, missions). |
| `exe_patch.py` | Executable patches: letter advance, proportional letters, system strings and the patches in `config.json`. |
| `font.py` | Adds accented letters to the font and computes the width of each letter. |
| `cricmp.py` | CRICMP 2.10 decompressor and compressor (`.CMP` files). |
| `iso_patch.py` | Writes the new files into a copy of the ISO (and into the `.CVM` files). |
| `common.py` | Shared helpers (config, MRG format, encoding). |
| `graphics.py`, `tim2.py` | Extract and reinsert the TIM2 images of the `.CMP` files as PNG. |
| `loading_screens.py` | Reinserts the 20 loading screens (`LOAD_xx.CMP`) from PNG, with a new 256-color palette. |

Requirements: Python 3.8 or newer. `graphics.py`, `tim2.py` and `loading_screens.py` also need Pillow (`pip install pillow`). For the final patch: `xdelta3`.

## From the original ISO to an xdelta patch, step by step

1. **Extract the text** from your Japanese ISO (MD5 `026bd41c9f3b0d55346ad634251eed51`):
   ```bash
   python3 translate.py extract "Chou Jikuu Yousai Macross (Japan).iso" work
   ```
   This creates:
   - `work/text_bootdat.csv`: 3,081 strings, with the columns `id`, `code`, `original` and `translation`.
   - `work/text_exe.csv`: 70 system strings, with the columns `address`, `original`, `max_bytes` and `translation`.
   - `work/original/`: the ISO files that will be modified.
2. **Translate**: fill in only the `translation` column (UTF-8). An empty cell keeps the original text. Don't change `id`, `code` or `address`. You can edit it with LibreOffice Calc (when opening: UTF-8, comma separated) or any editor.
3. **Adapt `config.json`** to your language if needed: accented letters (`font.map`), box sizes (`bootdat.boxes`) and optional patches (`exe_patches`).
4. **Build the ISO**:
   ```bash
   python3 translate.py build "Chou Jikuu Yousai Macross (Japan).iso" work "Macross (translated).iso"
   ```
   Check every `WARNING ... does not fit`: that line doesn't fit in its box and must be shortened.
5. **(Optional) Images**: `python3 translate.py extract <iso> work --all` copies every file of `JPN.CVM` and `BIN.CVM`. Use `graphics.py extract` to get the images as PNG; edit them and build the new `.CMP` with `graphics.py insert`. If you put it in `work/patched/JPN/` (or `BIN/`), step 4 puts it into the ISO.
   - **Loading screens**: the 20 final screens are in `art/loading_screens/` (1024×768, 4:3) as an editable base. There are no versions without the "Loading..." text: cover it and write over it. To reinsert them: `python3 loading_screens.py work/original/BIN ../art/loading_screens work/patched/BIN`. The script scales each PNG to 512×392, puts it in rows 28–419 of the 512×512 texture and builds a new 256-color palette (`graphics.py` is not suitable here because it keeps the original palette).
6. **Test** the ISO on PCSX2 and on a real PS2.
7. **Create the patch** to publish without distributing the game:
   ```bash
   xdelta3 -e -9 -S djw -B 1610612736 -s "Chou Jikuu Yousai Macross (Japan).iso" "Macross (translated).iso" Macross_translated.xdelta
   ```
   `-B 1610612736` (1.5 GB) makes xdelta see the whole ISO as its window, because the modified ISO moves files to the end.

## Disc layout

| File | What it is |
|---|---|
| `SLPM_654.05` | Executable (MIPS ELF, little endian, **with symbols**: the function names in this document come from it). |
| `CRSDAT.MRG` | Text font and pieces of the memory card screen. There is an identical copy in `JPN.CVM`; both are replaced. |
| `JPN.CVM` | Container with everything localizable: text (`BOOTDAT.CMP`), menus, briefings, title, HUD. |
| `BIN.CVM` | Loading screens `LOAD_xx.CMP` and other data. |
| `MOV.CVM` | Sofdec videos (`TTL01.SFD` = title background). |
| `ADXJ.CVM` | Voices (ADX). No text. |
| `ETC.CVM` | Empty (zeros). |

**`.CVM` (CRI ROFS):** a 0x1800-byte header followed by a normal, unencrypted ISO9660 image. The header holds three big-endian sizes (0x20 = total size, 0x808 = total − 0x80C, 0x834 = total − 0x1800). `iso_patch.py` writes each file in place if it fits in its sectors. If it doesn't, it puts it at the end of the CVM and updates the directory and those sizes. If the CVM grows, it moves it to the end of the ISO.

**`.CMP` (CRICMP 2.10):** CRI's LZ compression, the one in the executable's `CMP_DecSlideStd` and `CMP_DecSdBlkStd` functions. The header has the `CRICMP` signature and version `2.10`. At 0x14 is the decompressed size (u32 LE) and at 0x18 the start of the data. The data comes in blocks of 16 two-byte units, with 16 big-endian flag bits:
- Flag 1: 2 literal bytes.
- Flag 0: BE word `w`.
  - If `w < 0x1000`, the previous byte is repeated `w+3` times.
  - Otherwise, `(w>>12)+2` bytes are copied from distance `w & 0xFFF`.

`cricmp.py` decompresses and compresses compatibly.

**MRG:** `[n][off_0 … off_n-1]` (u32 LE, relative to the start of the MRG). Right before each entry is a u32 with its real size. See `common.read_mrg` / `write_mrg`.

## The text

### BOOTDAT.CMP (JPN.CVM): dialogue, menus and missions

Decompressed, it is an MRG with 6 entries:
- Entry 0 is another MRG with **11 string tables**.
- Entry 5 is the per-line lip sync.
- The rest is data that must not be touched, except for what is listed under "Changes made to the game".

| Table | Contents | Box (`bootdat.boxes`) |
|---|---|---|
| 0 | Briefings (briefing room) | 57 letters × 2 lines |
| 1 | In-flight radio | 55 × 2 (strip), see patches |
| 2 | Tutorial, assignments and promotions | 57 × 2 |
| 3 | Instructions | no fixed limit |
| 4 | Prologue and stories | 70 × 3 |
| 5–10 | Episode titles, menus, mission names, objectives | no automatic wrapping |

- **Pointers:** each table starts with one u32 LE per string, relative to the start of the table. The first pointer tells how many there are (`first_pointer / 4`). Strings are null-terminated and the game reads them byte by byte, so they don't need alignment. `bootdat.py` rewrites them unaligned and, if one string equals the end of another, both share memory.
- **6-character code** (tables 0–4, `code` column): priority (2), display attribute (1) and portrait number (3). It is kept as is. In the in-flight radio the attribute was `0` (voice only); `bootdat.py` changes it to `1` to show the text as a subtitle (`enable_radio_text`). The function is `STR_GetDispAttr`, and `NAVI_DispNarrationExec` shows the line if `attr & 1`.
- **Briefing dates:** table 0 strings start with `YYYYMMDD` + "standard time" + `HHMM` + a Japanese comma. The game reads that part separately; `bootdat.py` keeps it in front of your translation.
- **Size limit:** decompressed BOOTDAT is loaded into a fixed buffer of **0x50000 bytes** (`main_static_guibuff`). If it is larger, the game hangs while loading. The original takes 316,988 bytes, so the margin is small. If `bootdat.py` stops because of this, shorten some text.
- **Line breaks:** write `\n` (Enter inside the cell) where you want a break. Besides, `bootdat.py` wraps by words using the real pixel width, because the game wraps letter by letter. `...` is turned into a single ellipsis character.
- **Table 2**, ids 2-34 to 2-40 (promotions): that window shows 3 lines, even if the `WARNING` says 2.

### Executable strings (`text_exe.csv`)

These are 70 system strings: memory card messages, controller disconnected, yes/no, MISSION START and tutorial help. They are in the executable, at the virtual addresses listed in `executable.strings` in `config.json`, between 0x3B7C00 and 0x3CBBE0. They are translated **in place**: the translation can't be longer than `max_bytes`, which is the gap up to the next string. Address `3b7c98` ("MISSION") **must not be touched**: changing it turns the briefing room black. Write `<empty>` to blank a string. If you translate something with `%s` or `%d`, keep those codes.

### Encoding and font

- The text is **Shift-JIS (cp932)**. Single-byte letters (0x20–0x7E) are drawn with half-width glyphs and two-byte letters with full-width glyphs.
- **Font:** `CRSDAT.MRG`, from offset `0x3ECD8` (`font.offset`). Each glyph is 20×20 px, 4 bits per pixel (low nibble first), and takes 200 bytes. They are in JIS order. The glyph of a single-byte letter is `0x12F7 + code`.
- **Letters that don't exist in half-width Shift-JIS** (á, é, ñ, ¿, ¡…): `font.py` draws them over the glyphs of ASCII symbols the text doesn't use, as set in `font.map`. English needs none, so `font.map` is empty here. The Spanish version used this table:

  | á | é | í | ó | ú | ñ | Á | É | Í | Ó | Ú | Ñ | ü | ¿ | ¡ | … |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
  | `#` | `$` | `&` | `*` | `<` | `=` | `>` | `@` | `[` | `\` | `]` | `^` | `_` | 0x60 (backtick) | `{` | `\|` |

  For another language, change `font.map`. Use only symbols your translation doesn't need. `font.py` can draw the letters in its `BASE`/`MARK` lists: acute and grave accents, circumflex, diaeresis and tilde. For others (ç, ß…), add them there.
- **Letter advance:** the game advanced 10 px per single-byte letter. `exe_patch.py` changes it to proportional letters (`widths.json`): the width of each letter + 1 px, and 5 px for the space.

## Images and video (not text)

The images are **TIM2** inside the `.CMP` files (offsets are inside the decompressed file).
- 8 bpp images use a swizzled CSM1 CLUT.
- 4 bpp images are uploaded as CT32 with a width that depends on the image.

`graphics.py` converts them to PNG and back. When reinserting, each pixel is matched to the original palette.

| File | What it holds (TIM2 offset) |
|---|---|
| `JPN/MENU_AUTH.CMP` | Menus, options, player data, stage select (0x105020 names; 0x1357A0 and 0x1559A0 descriptions), song names (0xF0A20), control screens (0x1A01A0, 0x1C03A0, 0x1E05A0, 0x2007A0, 0x2209A0), sound options (0x19DFA0), records (0x250DA0), plane descriptions (0x2721A0, 0xD4020, 0xDC220, 0xE4420, 0xEC620) |
| `JPN/MENU_AUTH_RSLT.CMP` | Results and records (0x78EE0) |
| `JPN/BRF_AUTH_*.CMP` (12) | Briefing room, map and planets. The same texture repeats in several files. |
| `JPN/GLB_AUTH_*.CMP` (21) | Global report, CONTINUE/SKIP buttons (0x24A20) |
| `JPN/SBTTL_*.CMP` (20) | Stage titles (TIM2 at 0) |
| `JPN/TTL.CMP` | Title: logo and menu (512×512 texture, 8 bpp) |
| `JPN/RSLT.MRG` (uncompressed) | Save dialog, plane select, OK/CANCEL, yes/no (0x81E0) and the NO DATA card (0x18700) |
| `JPN/FLT_DATA.CMP` | In-flight HUD. Its entry 1 is another CRICMP with 7 TIM2. The one at 0x10560 (256×256, 4 bpp) holds MISSILE, YOU HAVE CONTROL, RETURN TO AREA, AUTO PILOT, DEMO, AREA OVER and MISSION (already in English in the original game). |
| `CRSDAT.MRG` | Pieces of the memory card screen (8 bpp 512×256 TIM2 at 0x16C0) |
| `BIN/LOAD_xx.CMP` (20) | Loading screens: 512×512, 8 bpp. The visible image takes rows 28–419 and the game stretches it to full screen. |
| `MOV/TTL01.SFD` | Animated title background |

`TTL01.SFD` is a **Sofdec** video: 640×448 MPEG-2 at 29.97 frames per second, 900 frames, no audio. To change it:
1. Encode an elementary MPEG-2 stream with ffmpeg using the same parameters. For example: `-r 30000/1001 -frames:v 900 -vf format=yuv420p,setsar=14/15 -aspect 4:3 -c:v mpeg2video -g 15 -bf 2 -b:v 5500k -minrate 5500k -maxrate 5500k -bufsize 1835008`.
2. Spread that video over the 2,048-byte packets of the original SFD. Keep sectors 0–2 and the header of each video packet (`00 00 01 E0`), and change only the payload.

---

## Changes made to the game (English v1.0)

File offsets are used for the executable; virtual addresses are the ones Ghidra shows with the executable's symbols. To convert: offset = virtual − 0x100000 + 0x80. Values are bytes as stored in the file (little endian). The exact bytes of every patch are in `config.json`.

### In the executable `SLPM_654.05`

The `bootServer` call from `CRSBUP_GuiExecServer` (offset 0x1EAB30, `94 b6 0b 0c` = `jal bootServer`) **is not touched**: the memory card check at boot works as in the original.

| # | What | Where (function · offset) | Original → new | Why | How it is applied or tuned |
|---|---|---|---|---|---|
| 1 | Fixed advance of single-byte letters | `createHn` · 0x1FF718 and 0x1FF720 | `43 10 03 00` / `43 10 02 00` (`sra v0,v1,1` / `sra v0,v0,1`) → `08 00 02 24` (`addiu v0,zero,8`) | The game advanced half the font width (10 px); with 8 more letters fit. | `exe_patch.advance()`, `executable.half_width_advance_px` |
| 2 | Proportional letters: new code | `ADXF_AddPartition` (never called) · 0x13B2D0–0x13B323 | original code → 2 routines of 10 instructions (commented in `exe_patch.py`) | They compute the advance of each letter from the width table. | `exe_patch.proportional()`, `executable.code_cave` |
| 3 | Width table | 0x13B380 (256 bytes, virtual 0x23B300) | original padding → width in px of each byte 0–255 | Width of each letter, computed by `font.py` | `widths.json`, `executable.width_table` |
| 4 | Hook in `strPrint` | 0x1FF234 | `bc 01 41 c6 b0 01 40 c6` → `94 ec 08 08 00 00 00 00` (`j 0x23B250; nop`) | Dialogue text | `exe_patch.proportional()` |
| 5 | Hook in `CRSSTR_WinPrint` | 0x1FEA20 | `ff 00 f1 30 46 bd 00 46` → `a0 ec 08 08 ff 00 f1 30` (`j 0x23B280; andi s1,a3,0xff`) | Window text: advance and line wrapping | `exe_patch.proportional()` |
| 6 | System strings | 0x2B7C83–0x2CBCAC (virtual 0x3B7C03–0x3CBC2C) | Japanese text → translation, padded with zeros | Memory card messages, controller, MISSION START, tutorial help | `text_exe.csv` → `exe_patch.strings()` |
| 7 | Centering of objectives and pause help | `flt_DispMissionMessage` 0x78124, `flt_DispPauseChoice` 0x7F27C, `flt_DispPauseMainMenu` 0x7F580 | `28 41` → `00 41` (constant 10.5 → 8.0 in a `lui`) | The game centers text assuming 10.5 px per letter; with the new advance it was off-center. | `config.json` → `ascii_centering` |
| 8 | In-flight radio box as a strip | `navi_dispWinMsg` (mode 0) · 0x91B28, 0x91B38, 0x91B40, 0x91B4C | `8c 43`, `34 43`, `8f 43`, `b0 42` → `dc 43`, `c0 41`, `5c 43`, `30 42` (float constants: width 280→440, x 180→24, y 286→220, height 88→44) | The original box covered the plane. The 440×44 px strip, with 2 lines of 55 letters, sits above the portrait and the radar. | `radio_strip`. If you change its size, adjust `bootdat.boxes["1"]`. |
| 9 | Text box transparency | `MSP_InitMsgSys` · 0x91810 | `40 00` → `14 00` (alpha 0x40 → 0x14) | More transparent background, like movie subtitles | `radio_alpha` (try 0x28 for a darker one) |
| 10 | Title without the dark veil | `menu_DispTitleBg` · 0x83508 | `2c 89 06 0c` (`jal UTL_TransScreen`) → `00 00 00 00` (`nop`) | The game darkened the title background; the new background shows as is. | `title_no_veil` |
| 11 | HUD labels at the bottom | `flt_DispNormalHud` · 0x740B8, 0x740D0, 0x740EC: AUTO PILOT at x=247, y=414 and YOU HAVE CONTROL at y=414. `flt_DispOverArea` · 0x77294, 0x7729C, 0x772BC: RETURN TO AREA and AREA OVER at y=414. | instructions that read x and y → constants (details in `config.json`) | So they don't clash with the radio subtitle strip. MISSION and MISSILE stay at the top. | `hud_labels_bottom` (`hud_labels_bottom_es` is the Spanish layout, disabled) |

### In the other files

| File | What changed | How to reproduce it |
|---|---|---|
| `CRSDAT.MRG` (root and `JPN.CVM`) | Font: punctuation and ellipsis redrawn, letters shifted left for proportional spacing (from 0x3ECD8). Memory card screen: labels MEMORY CARD, SLOT, free and Back (TIM2 at 0x16C0). | Font: `font.py`. Memory card: by hand with `tim2.py` (the file is not compressed). |
| `JPN/BOOTDAT.CMP` | All the text (tables 0–10). Display attribute of the in-flight radio set to `1`. | `bootdat.py` |
| `JPN/MENU_AUTH.CMP` | Stage names and descriptions, plane descriptions, song names, records, sound options and the control screens (TYPE A, B and C) | `graphics.py` + image editing |
| `JPN/SBTTL_*.CMP` (20) | Stage titles | `graphics.py` |
| `JPN/TTL.CMP` | Logo and copyright made transparent (they are now part of the background video) | `graphics.py` |
| `MOV/TTL01.SFD` | Title background: new still image with the English logo, the copyright and the translation credit | See the video section |
| `BIN/LOAD_10` to `LOAD_37.CMP` (20) | Redesigned loading screens with "Loading..." (new 256-color palette) | Image in rows 28–419 of the 512×512 texture. Editable sources in `art/loading_screens/`, reinsert with `loading_screens.py` |

`translate.py build` reproduces everything in the executable, the font and the text. Tested: with the English translation and the patches enabled in `config.json`, the executable and `BOOTDAT.CMP` come out **byte-identical** to v1.0. The images and the video are not reproduced, because they are image-editing work.
