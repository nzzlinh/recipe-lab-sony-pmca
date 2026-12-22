# Fork Roadmap & Backlog

> Based on [Recipe Lab](https://github.com/voxivoid/recipe-lab-sony-pmca) by André Domingues (GPL-3.0).

This document tracks the remaining film/camera look upgrades and major features planned for this fork on top of the validated 3-stage Sony A6000 CXD90014 hardware ISP pipeline (`96-knot 1D Gamma + 3×3 Q14 Matrix + 5×9×9 Companded YCbCr 3D LUT`).

---

## 1. Custom `.cube` 3D LUT Import (High Priority)

Bring **user-supplied 3D LUTs (`.cube` / HaldCLUT)** straight into the Sony A6000's native Live View, 24MP Still Capture JPEG, and Video pipeline — turning a 2014 APS-C body into a true real-time custom-LUT camera (similar to LUMIX Real Time LUT / Leica Looks).

### Planned Architecture
- **Offline / Companion Compiler (`tools/cube-to-rlpp.py`):**
  - Accepts any standard `17³` / `33³` / `65³` sRGB-to-sRGB `.cube` file (with optional exposure/white-point normalization).
  - Runs the exact 3-stage CXD90014 solver (neutral 96-knot PCHIP gamma extraction → CIEDE2000 Cholesky Levenberg-Marquardt 3×3 Q14 matrix → regularized companded `5×9×9` YCbCr residual 3D LUT).
  - Outputs a self-contained `RLPP` v2 binary (`2,052` bytes) or a `.YML` custom recipe bundle ready to drop onto the SD card under `RECIPES/LUTS/`.
- **In-Camera Loader (`CustomRecipes` + `IspProfiles`):**
  - Discover user `*.RLPP` / LUT-backed custom recipes directly from `/sdcard/RECIPES/LUTS/` (8.3 FAT filenames).
  - Preview and apply via `rlisp` using the exact same verified RAM-only `RLPP` v2 path (`F_GAMMA | F_MATRIX | F_LUT3D`), with automatic power-cycle persistence through `BootReceiver`.
  - Report offline fit $\Delta E_{00}$ metadata inside the `.YML` comment header so users know how accurately their `.cube` maps onto the 5×9×9 hardware grid before shooting.

---

## 2. Remaining Built-In Color Recipes to Upgrade to 3-Stage ISP

Currently **39 of 89** built-in recipes run on the full 3-stage hardware ISP pipeline (**11 Fujifilm Film Simulations, 5 Fuji Film Stocks, Hasselblad HNCS, 3 Leica Looks, 5 Ricoh GR Color Controls, 11 Kodak Color Stocks, 3 Canon Picture Styles**).

The remaining built-in color recipes still use stock Sony Creative Style / Picture Effect approximations and are queued for color-science fitting:

### Cine (3 color recipes)
- [ ] **Cinestill 50D (Blue Velvet)** — Kodak Vision3 50D 5203 daylight base (remjet-removed daylight cinema look, cool highlights, crisp shadows)
- [ ] **Cinestill 800T** — Kodak Vision3 500T 5219 tungsten base (keep `3200K` WB, rich cyan-blue daylight/night tungsten split)
- [ ] **Classic Cinema** — Kodak 2383 warm teal-and-amber print film curve + 3D LUT

### Nikon / Panasonic / Olympus (5 color recipes)
- [ ] **Nikon Flat** — Measured Nikon Picture Control Flat log-like tone curve & muted matrix
- [ ] **Nikon Vivid** — Measured Nikon Picture Control Vivid colorimetry
- [ ] **Pana L.ClassicNeo** — Lumix L.ClassicNeo nostalgic soft-contrast warm color profile
- [ ] **Olympus Pop Art** — OM/Olympus vivid saturation & highlight punch
- [ ] **Olympus Pale & Light** — High-key lifted pastel tones

### Other Stocks (3 color recipes)
- [ ] **Agfa Vista 200** — Pat David / RawTherapee / `t3mujinpack` Agfa Vista color negative HaldCLUT (punchy reds & cool greens)
- [ ] **Agfa Ultra 100** — `cedeber/hald-clut` `Agfa Ultra Color 100.png` (ultra-vivid high-saturation negative)
- [ ] **Polaroid / Instax** — Instant-film faded shadows, warm cyan-yellow split toning — **upgrading from `PE_RETRO` to hardware ISP unlocks full RAW+JPEG!**

### Monochrome Spectral Emulations (Optional Phase 2)
- [ ] Custom 96-knot S-curves & RGB luminance channel-mix matrices for **Acros (+Ye/+R/+G)**, **Kodak Tri-X 400 / 1600**, **T-Max**, **Leica Monochrom**, **GR Hi-Contrast B&W**, and **Ilford HP5 / FP4 / Delta 100 / Delta 3200 / Pan F 50** (replacing `PE_HCMONO` JPEG-only Picture Effect on `Acros +R`, `Tri-X 1600`, and `GR Hi-Contrast B&W` to unlock RAW+JPEG on B&W recipes too!).

---

## 3. Additional Hardware & Platform Targets

- [ ] **Port 3D LUT Still-Capture Pointer Redirect to Other BIONZ X Bodies:**
  - Currently validated on **Sony ILCE-6000 FW 3.21** (`PA 0x83c25000` static `.rodata` + 8-byte redirect at `0x4381d2fa`).
  - Research equivalent `lut_3d_wr` caller addresses in firmware dumps for **A5100 (3.10)**, **A6300 (2.01)**, **A6500 (1.06)**, and **A7 II / A7R II (4.01)**.
- [ ] **On-Camera Live Preview Sync of 3D LUT Edits:**
  - Allow per-recipe fine-tuning (strength / blend factor `0%..100%` scaling the 405 signed 7-bit deltas on the fly in `IspLut3D.java`) so users can dial a film simulation's intensity up or down directly from a chip.
