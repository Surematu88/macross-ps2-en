Chou Jikuu Yousai Macross (PS2) - English Translation
=====================================================
Translation by Surematu88, with AI assistance (Claude)

This patch turns the original Japanese ISO into the English version.
It does not include the game: you need your own Japanese ISO.

REQUIRED ORIGINAL ISO
---------------------
Name:   Chou Jikuu Yousai Macross (Japan).iso   (SLPM-654.05)
Size:   1,230,897,152 bytes
CRC32:  F26325E2
MD5:    026bd41c9f3b0d55346ad634251eed51
SHA-1:  6b05ceb347cf16d687c3a247c7164dd9ce844227

If your ISO doesn't match these values, the patch won't apply.

RESULTING ISO
-------------
Size:   1,496,018,944 bytes
MD5:    818d709cc7eb9ba48744a3b76f4db48c

HOW TO APPLY THE PATCH
----------------------
Windows (Delta Patcher):
  1. Open Delta Patcher.
  2. "Original file": select the Japanese ISO.
  3. "XDelta patch": select Macross_PS2_English_v1.0.xdelta.
  4. Click "Apply patch". Uncheck "Backup original file" first if you don't want a copy.

Linux / macOS / Windows (xdelta3 in a terminal):
  xdelta3 -d -s "Chou Jikuu Yousai Macross (Japan).iso" Macross_PS2_English_v1.0.xdelta "Macross (English).iso"

WORK DONE
---------
- Translation from Japanese to English, using the official English names
  from the Macross series.
- New title screen: English logo "The Super Dimension Fortress SDF-1
  Macross" and a new background (title video rebuilt from an original image).
- In-game images with Japanese text re-edited into English (stage select,
  episode titles, control screens, records, save screens, loading screens).
- A disabled game feature was found and re-enabled to show the in-flight
  radio dialogue as subtitles; their position was adjusted and the
  background strip improved for better readability.
- Executable (ELF) modified to insert the text.

Spanish version: https://github.com/Surematu88/macross-ps2-es
