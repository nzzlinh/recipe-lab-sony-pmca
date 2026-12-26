<p align="center">
  <img src="dist/icon-512.png" width="96" alt="Recipe Lab icon">
</p>

<h1 align="center">Recipe Lab — Hardware 3D LUT &amp; Color-Science Fork</h1>

<p align="center">
  <b>True 3-stage hardware ISP film simulations on Sony ILCE-6000 (BIONZ X / CXD90014)</b>:<br>
  96-knot 1D Gamma LUT + 3×3 Q14 Color Matrix + Hardware <code>5×9×9</code> Companded YCbCr 3D LUT — in <b>both Live View and 24MP Still Capture JPEG</b>, RAM-only, with full RAW+JPEG intact.<br><br>
  <sub>
    Based on <a href="https://github.com/voxivoid/recipe-lab-sony-pmca"><b>Recipe Lab</b></a> by André Domingues ·
    Licensed under <a href="LICENSE"><b>GPL-3.0</b></a> ·
    Modified 2026-12-26 ·
    <a href="https://nzzlinh.github.io/recipe-lab-sony-pmca/"><b>Interactive Color Comparison Gallery</b></a> ·
    <a href="docs/BACKLOG.md">Roadmap &amp; Backlog</a>
  </sub>
</p>

<p align="center">
  <a href="https://nzzlinh.github.io/recipe-lab-sony-pmca/">
    <img src="https://img.shields.io/badge/Interactive_Before%2FAfter_Gallery-Compare_All_39_ISP_Looks-f0b44c?style=for-the-badge" alt="Interactive Color Comparison Gallery">
  </a>
</p>

---

> **GPL-3.0 &amp; Attribution Notice:** This repository is a modified fork **based on Recipe Lab by André Domingues** ([voxivoid/recipe-lab-sony-pmca](https://github.com/voxivoid/recipe-lab-sony-pmca)), released under the **GNU General Public License v3.0** ([LICENSE](LICENSE)) in accordance with GPL-3.0 sections 5 and 7(b). Upstream installation, compatibility, custom-recipe, and Wi-Fi transfer foundations belong to André Domingues, `ma1co`, and `ivica00` (see [Credits &amp; License](#credits--license)).

---

## Breakthrough Findings in This Fork

Stock Sony A6000 cameras (2014, FW 3.21) have **no Picture Profile menu**, no tone-curve editor, and no native film simulations. Previously, in-camera "recipes" could only approximate other brands with Creative Style sliders (`±3` saturation/contrast/sharpness) and white-balance shifts — unable to reproduce non-linear hue rotations (e.g., Fujifilm Classic Negative's red-orange/cyan-shadow split, Leica Classic's −24° blue-to-cyan shift, or Canon Portrait's rosy skin separation).

This fork unlocks the **hidden 3-stage hardware color pipeline inside Sony's CXD90014 (BIONZ X) ISP** on real A6000 FW 3.21 silicon — **100% RAM-only** (zero flash writes; power off and the camera is stock):

```
Linear Sensor RGB ──▶ [1] 3×3 Q14 Color Matrix ──▶ [2] 96-Knot 1D Gamma LUT ──▶ [3] Hardware 5×9×9 Companded YCbCr 3D LUT ──▶ Live View + 24MP JPEG
```

### How it works (`jni/rlisp/rlisp.c`)

1. **Hardware `5×9×9` 3D LUT:** each look adds 405 small colour corrections on top of its matrix and tone curve.
2. **Still capture matches Live View:** the same table is used for the 24MP JPEG.
3. **Boot-Race `STATE.BIN` Identity-Matrix Guard:**
   - Fixed a subtle cold-boot race where early hardware ISP reset temporarily leaves `0xF3215600` as an identity matrix `(1024, 0, 0 / 0, 1024, 0 / 0, 0, 1024)` during `BootReceiver` reapply, which previously overwrote the saved stock matrix and washed out ~22% chroma. `stock_ok()` now requires non-zero off-diagonal coefficients and `cmd_reapply()` verifies the live matrix against `state.bin`.
4. **Full RAW+JPEG Unlocked on Previously JPEG-Only Recipes:**
   - Recipes such as **GR Retro** no longer rely on Sony's destructive `Picture Effect` (`Retro Photo`), which forced JPEG-only mode and disabled RAW. They now run entirely inside the hardware ISP with **full 24MP RAW + JPEG** capture.
5. **ARMv7 Cortex-A9 Soft-Float Safety:**
   - `librlisp.so` is compiled freestanding with GNU `arm-linux-gnueabi-gcc` (`-msoft-float -mfloat-abi=soft`, verified `0` VFP/NEON instructions via `objdump` and `RESULT PONG` under `qemu-arm-static -cpu cortex-a9`), avoiding Cortex-A9 kernel/RTOS FPU traps.
6. **Saturation-Consistent 3D LUT Scaling:**
   - `IspProfiles.lut3dDeltas()` scales Stage-3 `dCb`/`dCr` deltas proportionally with `color-saturation` (`1 + sat/32`), zeroing chroma deltas cleanly at `sat = -32` so B&amp;W conversions stay pure neutral without residual neutral-column tint bleed.

---

## Fujifilm-Style Dual-Roll Translucent UI (Sony A6000 Dual-Dial)

This fork introduces a **translucent Fujifilm-inspired dual vertical film-roll HUD** drawn directly over Live View (`PickerView.java` + `FujiRoll.java`), designed around the Sony A6000's 3.0" 16:9 LCD and its **two independent hardware rotary dials**:

<p align="center">
  <img src="docs/images/fuji-dual-roll-ui.jpg" width="840" alt="Fujifilm-style dual vertical film-roll translucent HUD on Sony A6000 Live View">
</p>

- **Outer Right Roll (`DIAL` — Top Control Dial `525/526` or `◄ / ►`):** Switches cleanly across **7 major category rolls** covering 100% of built-in recipes and custom LUTs with zero overlap: `FAV` (Favorites), `LUT` (Custom SD-card `.RLT`/`.YML` LUTs), `FUJI` (Fujifilm color sims), `FILM` (Fuji Film, Kodak, Cine, Agfa, Polaroid), `BRND` (Hasselblad, Leica, Ricoh GR, Canon/Nikon, Pana/Olympus), `B&W` (Acros, Tri-X, T-Max, Ilford, Leica/GR Monochrom), and `SONY` (Creative Looks &amp; Picture Profiles).
- **Inner Right Roll (`WHEEL` — Rear Control Wheel `528/529` or `▲ / ▼`):** Scrolls film-canister badges (`STD`, `V`, `S`, `CC`, `NC`, `NN`, `RA`, `L01..L16`, `HNCS`, `P400`...) with live instant ISP color preview across ~75% unobstructed Live View and a floating callout card (`3D` tag, `★` favorite, summary, `ACTIVE` state).
- **Direct Shooting &amp; Quick Controls:** `OK` applies immediately · hold `OK` toggles `★ FAV` · `Fn` jumps to the detailed chip editor (`WB / A-B / G-M / Exposure / DRO`) · `TRASH` hides/shows the HUD · `SHUTTER` autofocuses and captures directly · hold `MENU` opens the App Menu · short `MENU` exits.
- **Instant Switch Back to Classic UI:** Hold `MENU` → **`Picker style`** → toggle between **`Fuji Roll`** and **`Classic`** at any time (persisted across restarts).

---

## Custom `.cube` / HaldCLUT External LUT Loader &amp; Wi-Fi QR Sync

Drop any user-supplied `.cube` (3D LUT) or HaldCLUT `.png` onto your Sony A6000 as a validated `1,528`-byte CRC32-checked **`RLLT` v1** binary (`/LUTS/*.RLT`) — supporting both **built-in overrides** (e.g. overriding `fuji-classic-neg`) and **16 standalone custom slots (`lut-01`..`lut-16`)**:

- **In-Camera Loader (`ExternalLuts.java`):** Loads `/LUTS/*.RLT` (DOS 8.3 filenames), mirrors validated LUTs to internal storage so they survive SD card formatting, reloads automatically on exiting Transfer/Sync, and restores on cold boot via `BootReceiver`.
- **Wi-Fi Direct LUT API + Scannable Wi-Fi QR Code (`LinkServer.java` + `MenuView.java`):**
  - Open **App Menu (hold `MENU`) → `Sync recipes`** (or `Transfer to phone`): once `Ready`, the camera displays a **standard scannable Wi-Fi QR code (`WIFI:T:WPA;S:...;P:...;;`)** beside the SSID &amp; password.
  - Exposes `GET /api/luts`, `PUT /files/LUTS/<NAME>.RLT` (strict magic/version/monotone/row-sum/7-bit/CRC32 validation + atomic `SAVING.TMP` write), and `DELETE /files/LUTS/<NAME>.RLT` on `192.168.122.1:8080`.
- **Offline CLI Converter &amp; Wi-Fi Uploader (`tools/import-lut.py`):**
  ```bash
  # Convert a creative .cube LUT to standalone slot lut-01 (supports still, srgb-lin, srgb-lin-018, rec709)
  python3 tools/import-lut.py Kodak2383.cube --slot 1 --name "Kodak 2383" -o KODAK238.RLT

  # Or push directly over Wi-Fi while Transfer / Sync is open on the A6000
  python3 tools/import-lut.py Kodak2383.cube --slot 1 --name "Kodak 2383" --push 192.168.122.1:8080
  ```

---

## Real-Silicon Validation on Sony A6000 FW 3.21

> **[Open the Interactive Before/After Gallery (GitHub Pages) →](https://nzzlinh.github.io/recipe-lab-sony-pmca/)** — drag-compare 9 real handheld indoor A6000 SOOC JPEGs against both Sony Stock RAW and reference LUTs, plus cross-compare all **39 hardware ISP looks** on the same indoor scene.

Every upgraded group was first fitted via exact signed 3D Cholesky-factored **CIEDE2000 Levenberg–Marquardt** (`tools/fit-fuji-isp.py`, `tools/fit-extended-isp.py`, `tools/fit-kodak-canon-isp.py`) and then validated with **handheld RAW+JPEG test shots on a real Sony ILCE-6000 FW 3.21**, comparing the camera's straight-out-of-camera (SOOC) 24MP JPEG pixel-for-pixel against the ground-truth reference LUT applied to the matching `.ARW` file.

### 1. Fujifilm simulations

The eleven Fuji Sim looks were refitted on 2026-12-22 from a public-domain reference (`bastibe/Darktable-Film-Simulation-Panel`) calibrated against real A6000 hardware gamma and chroma companding curves (offline CC24 avg $\Delta E_{00} = \mathbf{0.81}$ vs reference). Preview all 11 on our indoor frame in the [interactive gallery](https://nzzlinh.github.io/recipe-lab-sony-pmca/#all-39).

### 2. Fuji Film, Hasselblad HNCS, Leica Classic, Ricoh GR Positive &amp; GR Retro (Real A6000 Silicon)
*5 real handheld A6000 RAW+JPG shots (`DSC09701`–`DSC09705`), evaluated with a single fixed global RAW scale (`1.080`, zero per-shot tuning): **Average Median $\Delta E_{00} = 2.14$**.*

<p align="center">
  <img src="docs/images/a6000-silicon-ext-5looks.jpg" width="900" alt="Real Sony A6000 5-look validation: Fuji Pro 400H, Hasselblad HNCS, Leica Classic, GR Positive Film, GR Retro">
</p>

### 3. Kodak Film Stocks &amp; Canon Portrait Skin Separation (Real A6000 Silicon)
*4 real handheld A6000 RAW+JPG shots (`DSC09706`–`DSC09709`, same global RAW scale `1.080`): **Average Median $\Delta E_{00} = 2.56$**. Note Row 4 (`Canon Portrait` on real skin): early Sony's olive/yellow-green skin cast disappears completely into clean, luminous Canon rosy-peach skin (`(102.8, 88.8, 82.8)` vs reference `(102.3, 90.2, 82.5)`).*

<p align="center">
  <img src="docs/images/a6000-silicon-kodak-canon-4looks.jpg" width="900" alt="Real Sony A6000 4-look validation: Kodak Portra 400, Kodak Gold 200, Kodak Vision 200T Asteroid City, Canon Portrait">
</p>

---

## 39 Color-Science-Fitted Hardware ISP Looks (Summary)

All 39 looks below encode as `RLPP` v2 (`2,052` bytes: `F_GAMMA | F_MATRIX | F_LUT3D`), apply in Live View + 24MP Still Capture + Video, persist across power cycles via `BootReceiver`, and preserve full RAW+JPEG:

| Brand Group | Count | Upgraded Recipes | Offline CC24 Avg $\Delta E_{00}$ (Old → New) | Skin Avg $\Delta E_{00}$ | Reference Data Source |
|---|---:|---|---:|---:|---|
| **Fuji Sim** | 11 | Provia, Velvia, Astia, Classic Chrome, Classic Negative, Nostalgic Neg, Reala Ace, Pro Neg Std, Pro Neg Hi, Eterna, Eterna Bleach Bypass | **0.81** (offline vs PD ref) | **0.79** | `bastibe/Darktable-Film-Simulation-Panel` Fuji styles (released into the public domain) |
| **Fuji Film** | 5 | Fuji Pro 400H, Fuji Fortia 50, Fuji Superia 400, Fuji C200, Fuji Natura 1600 | 6.38 → **1.31** | **1.38** | Pat David / RawTherapee (`cedeber/hald-clut`, CC BY-SA 4.0 collection) &amp; `t3mujinpack` (MIT) $144^3$ HaldCLUTs |
| **Hasselblad** | 1 | Hasselblad HNCS Natural | 1.79 → **0.48** | **0.44** | Phocus-measured `HNCS-Hasselblad-X2D-II.dcp` (29-knot `ProfileToneCurve` + `36×8×8` HSV `ProfileLookTable`, MIT) |
| **Leica** | 3 | Leica Contemporary, Leica Classic, Leica Eternal | 7.23 → **1.12** | **0.92** | Official Leica Q3 43 LUT telemetry (`Rla102277/LeicaLab`, MIT) + 244-pair Leica RAW+JPEG base (`Hncs`, MIT) |
| **Ricoh GR** | 5 | GR Positive Film, GR Negative Film, GR Bleach Bypass, GR Retro, GR Cross Process | 6.54 → **1.56** | **1.21** | `yunmin311/nikon-np3-recipes` $33^3$ sRGB GR LUTs &amp; `bastibe` ColorChecker-measured Ricoh GR `.dtstyle` profiles |
| **Kodak** | 11 | Portra 160 / 400 / 800, Gold 200, Ultra Max 400, Color Plus 200, Ektar 100, Ektachrome E100, Kodachrome 64, Vision3 500T (3200K), Vision 200T (Asteroid City) | 7.27 → **1.22** | **1.09** | Pat David / RawTherapee ($144^3$/$256^3$), `t3mujinpack` (MIT), `sjclijie/grmod-origin-luts` ($65^3$ CUBE), `hstockeb` (CC-BY 4.0) |
| **Canon** | 3 | Canon Standard, Canon Portrait, Canon Faithful | 3.37 → **0.47** | **0.56** | 115-SOOC Canon EOS R5/R6/R8/R3/R population (`Hncs`, MIT) &amp; Canon EOS Picture Style colorimetry |
| **Total** | **39** | **All 39 color looks running 3-stage hardware ISP** | **~1.0** (new) | **~1.0** | *No third-party LUT files are redistributed; only newly fitted Sony ISP hardware tables are stored.* |

> **Hardware support note:** The 3-stage `5×9×9` 3D LUT hardware pipeline (`F_LUT3D` + Still Capture pointer redirect) is currently validated and enabled on **Sony ILCE-6000 FW 3.21**. On other PlayMemories bodies where `rlisp` supports gamma+matrix (A5000, A5100, A6300, A7, A7R II), the app continues to work safely without applying A6000-specific 3D LUT memory addresses.

---

## Disclaimer

This is an independent, unofficial project. It is **not affiliated with, endorsed or sponsored by** Sony, Fujifilm, Kodak, Leica, Canon, Ricoh, Hasselblad or any other company. Their names are trademarks of their owners and are used only to say which look a recipe approximates.

The app changes how the camera's own software runs. Sony's end user license agreement restricts modifying and reverse engineering that software, and this project has no permission from Sony. You use it **at your own risk**.

---

## Roadmap &amp; Backlog

See **[docs/BACKLOG.md](docs/BACKLOG.md)** for the detailed backlog, including:
- ~~**Custom `.cube` 3D LUT Import**~~ — **Implemented!** (`ExternalLuts.java`, `LinkServer.java` `/api/luts` + `/files/LUTS/*.RLT`, Transfer Wi-Fi QR code, and `tools/import-lut.py`).
- **Remaining Built-In Color Recipes:** Cine (*Cinestill 50D, Cinestill 800T, Classic Cinema*), Nikon (*Flat, Vivid*), Panasonic/Olympus (*L.ClassicNeo, Pop Art, Pale &amp; Light*), Other Stocks (*Agfa Vista 200, Agfa Ultra 100, Polaroid / Instax* with RAW+JPEG unlocked), and spectral B&amp;W curves.
- **Multi-Body 3D LUT Porting:** Extending the Still Capture pointer-redirect hook beyond ILCE-6000 FW 3.21 to A5100, A6300, A6500, and A7 II / A7R II.

---

## Installing &amp; Building

### Install onto Your Sony Camera
1. Follow upstream's 10-minute USB install guide using [PMCA-RE RELOADED](https://github.com/masterflai/pmca-re-reloaded) or [Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE):
   ```bash
   python3 pmca-console.py install -f RecipeLab.apk
   ```
2. Set `Setup → USB Connection → Auto` (macOS: `MTP`), connect USB, wait for `Task completed successfully.`, unplug, power cycle, and launch `MENU → Application → Application List → Recipe Lab`.
3. For full usage instructions, key bindings, custom recipes, QR sharing, Wi-Fi phone transfer, compatibility matrix, and troubleshooting, see [docs/FAQ.md](docs/FAQ.md), [docs/PICTURE-PROFILES.md](docs/PICTURE-PROFILES.md), and [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

### Run Unit Tests &amp; Build From Source
```bash
# Run full camera-free unit test suite (run on JDK 17)
./tools/test.sh

# Build v1-signed APK for Android 2.3.7 (SDK 10)
# Note: rlisp.c MUST be compiled soft-float (-msoft-float -mfloat-abi=soft, 0 VFP/NEON instructions)
./build.sh
```

To re-fit or inspect the color-science tables:
- [tools/fit-fuji-isp.py](tools/fit-fuji-isp.py) — 11 Fujifilm Film Simulations
- [tools/fit-extended-isp.py](tools/fit-extended-isp.py) — Fuji Film (5), Hasselblad HNCS (1), Leica Q3 (3), Ricoh GR (5)
- [tools/fit-kodak-canon-isp.py](tools/fit-kodak-canon-isp.py) — Kodak (11), Canon Picture Styles (3)

---

## Credits &amp; License

- **Upstream Author:** **Based on Recipe Lab by [André Domingues (voxivoid)](https://github.com/voxivoid)** ([voxivoid/recipe-lab-sony-pmca](https://github.com/voxivoid/recipe-lab-sony-pmca)) — original app architecture, A6000 settings-store reverse engineering, custom recipes, QR sharing, Wi-Fi transfer, and initial 1D gamma + 3×3 matrix picture-profile pipeline.
- **Platform Reverse Engineering:** [ma1co](https://github.com/ma1co) ([Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE), [OpenMemories-Platform](https://github.com/ma1co/OpenMemories-Platform)), [masterflai](https://github.com/masterflai) ([PMCA-RE RELOADED](https://github.com/masterflai/pmca-re-reloaded)), and [ivica00](https://github.com/ivica00) ([bionz-x-research](https://github.com/ivica00/bionz-x-research), MIT).
- **Color-Science Reference Benchmarks:** Pat David / RawTherapee Film Simulation Collection (`cedeber/hald-clut`, CC BY-SA 4.0 collection), `t3mujinpack` (MIT), `ThomasHMD/hncs-lightroom-profile` (MIT), `songjiun10-collab/Hncs` (MIT), `Rla102277/LeicaLab` (MIT), `hstockeb/film-simulations-and-presets` (CC-BY 4.0), `bastibe/Darktable-Film-Simulation-Panel`, `yunmin311/nikon-np3-recipes`, `sjclijie/grmod-origin-luts` (the Gold 200 and Vision3 LUTs used are CC BY-SA 4.0, from `spektrafilm` by Andrea Volpato, rebuilt with `GRKit` recipes by ahonn). Full notices: [THIRD_PARTY_LICENSES.txt](assets/THIRD_PARTY_LICENSES.txt).
- **Bundled Libraries:** OpenMemories-Platform (MIT, © 2017 ma1co), Project Nayuki QR Code generator (MIT), ZXing 3.3.3 subset (Apache-2.0), Inter / Archivo / Space Mono fonts (SIL OFL 1.1).

**License:** [GNU General Public License v3.0](LICENSE) (© 2026 André Domingues; fork modifications © 2026 Linh D Nguyen).
Per GPL-3.0 section 7(b), any copy or modified version must preserve the attribution `"Based on Recipe Lab by André Domingues"` in its source notices and interactive Appropriate Legal Notices.
