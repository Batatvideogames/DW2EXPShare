# Digimon World 2 – EXP Share

**PlayStation / USA / SLUS-01193**

Every living Digimon aboard the Digi-Beetle gets the full battle EXP and moves learned in reserve also pop up.

## Learning moves

After the active team, reserves that leveled up get the usual move selection menu when the game has a move to offer and you can replace an old move if all 12 slots are full.

## Install the PPF

1. Make a copy of your clean US BIN/CUE and back up your memory card.
2. Open [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/). Select the BIN as the ROM file and the extracted PPF as the patch file.
3. Check that the original BIN's SHA-1 matches `D9CB009BC0006E901D8AB1365F764AB71DA02115`. The PPF won't detect a different version.
4. Apply the patch and put the patched BIN and a copy of the CUE in a new folder. Rename the patched BIN to match the filename inside the CUE.
5. Boot the copied CUE and load a memory-card save. An old save state can restore the original game code (srm good, old savestates before this patch was applied bad)

## Build from source

The builder uses Python 3. Place your original BIN at `Digimon World 2/Digimon World 2.bin` or set the `DW2_BIN` environment variable to its full path. From the repository folder, run

```sh
python build.py
```

The script verifies the input and writes a patched BIN, matching CUE and standalone PPF3 to the working directory and it stops if the output BIN already exists.
