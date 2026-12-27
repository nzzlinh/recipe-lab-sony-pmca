<p align="center">
  <img src="dist/icon-512.png" width="96" alt="Recipe Lab icon">
</p>

<h1 align="center">Recipe Lab — Hardware 3D LUT &amp; Color-Science Fork</h1>

<p align="center">
  <b>Turn a 2014 Sony α6000 into a real-time hardware 3D LUT camera — straight out of camera, zero post-processing.</b><br>
  Full 3-stage BIONZ X (<code>CXD90014</code>) ISP pipeline: <b>3×3 Q14 Matrix + 96-Knot 10-Bit Gamma SRAM + Hardware <code>5×9×9</code> Companded YCbCr 3D LUT</b><br>
  running live in <b>Viewfinder/LCD + 24MP Still JPEG + Video</b>, 100% RAM-only, with full 24MP RAW+JPEG intact.<br><br>
  <sub>
    Based on <a href="https://github.com/voxivoid/recipe-lab-sony-pmca"><b>Recipe Lab</b></a> by André Domingues ·
    Licensed under <a href="LICENSE"><b>GPL-3.0</b></a> ·
    Modified 2026-12-27 ·
    <a href="https://github.com/nzzlinh/ChromaLUT"><b>ChromaLUT Android Companion</b></a> ·
    <a href="https://nzzlinh.github.io/recipe-lab-sony-pmca/"><b>Interactive Color Comparison Gallery</b></a> ·
    <a href="docs/BACKLOG.md">Roadmap &amp; Backlog</a>
  </sub>
</p>

<p align="center">
  <a href="https://github.com/nzzlinh/ChromaLUT/releases">
    <img src="https://img.shields.io/badge/ChromaLUT_Android_App-Sync_.cube_LUTs_via_Wi--Fi_%26_USB--OTG-2dd4bf?style=for-the-badge&logo=android&logoColor=0e1117" alt="Download ChromaLUT Android Companion App">
  </a>
  <a href="https://nzzlinh.github.io/recipe-lab-sony-pmca/">
    <img src="https://img.shields.io/badge/Interactive_Before%2FAfter_Gallery-Compare_All_39_ISP_Looks-f0b44c?style=for-the-badge" alt="Interactive Color Comparison Gallery">
  </a>
  <a href="https://ko-fi.com/linhnguyenduy">
    <img src="https://img.shields.io/badge/Support_Fork_on_Ko--fi-Buy_Me_a_Coffee-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white" alt="Support this fork on Ko-fi">
  </a>
</p>

<table align="center">
  <tr>
    <td align="center"><b>Full 3-Stage Hardware ISP</b><br><sub>Matrix + 96-Knot Gamma + 5×9×9 3D LUT</sub></td>
    <td align="center"><b>0% Tonal Comb-Gaps</b><br><sub>14b → 10b HW SRAM → single 8b JPEG</sub></td>
    <td align="center"><b>~1.0 ΔE₀₀ Offline · 2.14 Real Silicon</b><br><sub>CIEDE2000 verified on ILCE-6000 FW 3.21</sub></td>
    <td align="center"><b><a href="https://github.com/nzzlinh/ChromaLUT">ChromaLUT</a> + Fuji Dual-Roll</b><br><sub>Hold C1 QR Wi-Fi sync · Android USB-OTG</sub></td>
  </tr>
</table>

---

> **GPL-3.0 &amp; Attribution Notice:** This repository is a modified fork **based on Recipe Lab by André Domingues** ([voxivoid/recipe-lab-sony-pmca](https://github.com/voxivoid/recipe-lab-sony-pmca)), released under the **GNU General Public License v3.0** ([LICENSE](LICENSE)) in accordance with GPL-3.0 sections 5 and 7(b). Upstream installation, compatibility, custom-recipe, and Wi-Fi transfer foundations belong to André Domingues, `ma1co`, and `ivica00` (see [Credits &amp; License](#credits--license)).

---

## Why This Fork Is Architecturally Different

Most in-camera Sony "film recipes" only nudge stock Creative Style sliders (`±3` contrast/saturation) and WB shifts. Even advanced 2-stage ISP mods stop at a **1D Gamma curve + 3×3 linear color matrix** — which can change global contrast and tilt the entire color plane, **but mathematically cannot perform selective, non-linear hue rotations** (such as Fujifilm Classic Negative's green-to-teal / red-to-rust separation, Leica Classic's cyan skies, or Canon Portrait's rosy skin shift without tainting neutrals).

This fork introduces the **first complete, hardware-verified 3-stage color pipeline on Sony ILCE-6000 FW 3.21** — pairing **exact 3-stage CIEDE2000 optimization** with **in-camera custom `.cube` / HaldCLUT loading**, **Wi-Fi QR transfer**, and a **Fujifilm-inspired dual-dial Live View HUD**:

```
14-bit Sensor RAW ─▶ [1] 3×3 Q14 Matrix ─▶ [2] 96-Knot 10-bit Gamma SRAM ─▶ [3] 5×9×9 Companded YCbCr 3D LUT ─▶ Live View + 24MP JPEG
                                                                              (405 nodes · 8 parity SRAM banks)     (RAW file untouched)
```

| Capability | Stock Creative Style | 8-Bit Post-LUT App | 2-Stage ISP Mod *(Gamma + Matrix)* | **This Fork (3-Stage Hardware ISP)** |
|---|---|---|---|---|
| **Selective non-linear hue &amp; split-toning** | No | Yes (post only) | No (affine matrix limit) | **Yes — Hardware `5×9×9` YCbCr 3D LUT** |
| **Live View WYSIWYG before shutter** | Basic sliders | No | Linear color only | **Full 3-stage Live View = 24MP JPEG** |
| **Tonal gradation / banding resistance** | 10-bit HW | **8-bit double-quantized** | 10-bit HW | **10-bit HW pre-JPEG (0 comb gaps)** |
| **User custom `.cube` / HaldCLUT import** | No | Yes | No (hardcoded presets) | **Yes — 16 custom slots + overrides (SD &amp; Wi-Fi QR)** |
| **Persistence &amp; daily usability** | Native | Post-processing | RAM script (re-inject each boot) | **PMCA app (install once, RAM-only safe, dual-dial HUD)** |
| **24MP RAW + JPEG preserved** | Except Picture Effects | N/A | Depends on hook | **Yes — unlocked even on GR Retro** |

---

## Measured Technical Proof (Real Hardware Tables &amp; Real α6000 Silicon)

Rather than relying on subjective claims, every engineering advantage of this pipeline is measured directly from the shipped `CXD90014` hardware tables (`IspProfiles.java`, `IspLut3D.java`) and real handheld 24MP RAW+JPEG captures on Sony ILCE-6000 FW 3.21.

### 1. Non-Linear Color Accuracy: Why 3 Stages Beat 2 Stages

A 3×3 matrix is a linear transformation: shifting greens toward teal inevitably pulls neighboring yellows and skin tones along the same axis. In **Panel A** below, removing Stage 3 (`5×9×9` 3D LUT) leaves **2.68 to 7.19 mean ΔE₀₀** of unrecoverable non-linear color error across ColorChecker 24 (and up to **15.8–20.5 max ΔE₀₀** across saturated gamut corners). Adding our hardware Stage-3 residual LUT collapses that error down to **0.57–1.80 ΔE₀₀** — inside or right at the human perceptual JND (~2.0 ΔE₀₀).

**Panel B** visualizes the exact CIELAB `(a*, b*)` displacement vector field executed by Stage 3 on **Fuji Classic Negative**: greens rotate cleanly into cool teal, reds shift toward warm rust, and blues compress into muted cyan — while the neutral grey axis `(0, 0)` and midtone skin remain tightly anchored.

<p align="center">
  <img src="docs/images/tech-3stage-nonlinear-ablation.png" width="960" alt="3-Stage Hardware ISP vs 2-Stage Gamma+Matrix ablation and CIELAB a*b* non-linear hue vector field">
</p>

### 2. Differential Tonal Smoothness (`dY/dEV`) &amp; Zero 8-Bit Comb-Gap Banding

Smooth filmic roll-off depends not just on where a curve goes, but on its **first derivative** $dY / d(\text{EV})$ (local contrast) and the **bit depth** where the transform executes:

- **Continuous differential contrast (Panels A &amp; B):** Because our 96-knot hardware SRAM curves are log-spaced (highest knot density in shadows and midtones where human vision follows Weber–Fechner sensitivity) and fitted with monotone smoothness constraints, their local contrast derivative $dY/d(\text{EV}) \ge 0$ forms a clean, kink-free bell curve — delivering crisp midtone micro-contrast (e.g., *Classic Neg*) and smooth filmic highlight shoulder roll-off (*Portra 400*, *HNCS*) with zero knee steps or tonal inversions.
- **Zero quantization banding (Panel C):** Applying a stylized film LUT to an already-encoded 8-bit JPEG forces double quantization — across a smooth sky/skin exposure ramp graded to *Classic Negative*, an 8-bit post-LUT drops **42 out of 167 tonal codes (25.1% histogram comb gaps)** with 2-code step jumps. Executing the exact same film transform inside the α6000's **14-bit → 10-bit hardware ISP before the single final 8-bit JPEG encode** produces **0 missing tonal codes (100% continuous gradation)** and a strict `≤ 1` code step ceiling.

<p align="center">
  <img src="docs/images/tech-tone-differential-smoothness.png" width="960" alt="Hardware 96-knot tone curves, first derivative dY/dEV continuity, and 10-bit hardware vs 8-bit post-LUT comb-gap banding proof">
</p>

### 3. Per-Pixel Spatial Error Maps &amp; CDF on Real Sony α6000 Silicon

Offline simulations mean little unless real silicon agrees. We evaluated **9 handheld indoor 24MP RAW+JPEG captures** (`DSC09701`–`DSC09709`) on a physical **Sony ILCE-6000 FW 3.21** using one fixed global RAW exposure scale (`1.080`, zero per-shot tuning), comparing the camera's **unmodified straight-out-of-camera (SOOC) JPEG** pixel-for-pixel against the ground-truth reference LUT applied to the matching `.ARW` file:

- **Spatial ΔE₀₀ error collapse (Panel A):** On *Kodak Vision 200T* (`DSC09708`), stock Sony Standard deviates by **8.94 median / 16.68 P95 ΔE₀₀** across the frame; our 3-stage hardware SOOC JPEG drops that to **2.54 median / 6.40 P95 ΔE₀₀** with zero post-processing.
- **Aggregate per-pixel CDF across all 9 real captures (Panel B &amp; C):** The share of real-world pixels landing within `ΔE₀₀ ≤ 3.0` jumps from **38.1% (Stock Sony)** to **66.9% (Our 3-Stage Hardware SOOC)**, with stylized stocks like *GR Positive Film* reaching **1.57 median ΔE₀₀** (`74.8% ≤ 3.0`) and *Fuji Pro 400H* reaching **1.75 median ΔE₀₀** (`71.0% ≤ 3.0`).

<p align="center">
  <img src="docs/images/tech-silicon-pixel-heatmap.png" width="960" alt="Real Sony A6000 FW 3.21 spatial per-pixel CIEDE2000 heatmap, cumulative pixel accuracy CDF, and per-capture median Delta E00">
</p>

---

## Real-Silicon Visual Side-by-Side (Sony α6000 FW 3.21)

> **[Open the Interactive Before/After Gallery (GitHub Pages) →](https://nzzlinh.github.io/recipe-lab-sony-pmca/)** — drag-compare 9 real handheld A6000 SOOC JPEGs against both Stock RAW and reference LUTs, plus cross-compare all **39 hardware ISP looks** on the same indoor scene.

### Fuji Film, Hasselblad HNCS, Leica Classic, Ricoh GR Positive &amp; GR Retro
*5 real handheld A6000 RAW+JPG captures (`DSC09701`–`DSC09705`, fixed global RAW scale `1.080`): **Average Median $\Delta E_{00} = 2.14$**.*

<p align="center">
  <img src="docs/images/a6000-silicon-ext-5looks.jpg" width="900" alt="Real Sony A6000 5-look validation: Fuji Pro 400H, Hasselblad HNCS, Leica Classic, GR Positive Film, GR Retro">
</p>

### Kodak Film Stocks &amp; Canon Portrait Skin Separation
*4 real handheld A6000 RAW+JPG captures (`DSC09706`–`DSC09709`, same global RAW scale `1.080`): **Average Median $\Delta E_{00} = 2.56$**. Note Row 4 (`Canon Portrait` on real skin): early Sony's yellow-green cast resolves cleanly into luminous Canon rosy-peach skin (`(102.8, 88.8, 82.8)` vs. reference `(102.3, 90.2, 82.5)`).*

<p align="center">
  <img src="docs/images/a6000-silicon-kodak-canon-4looks.jpg" width="900" alt="Real Sony A6000 4-look validation: Kodak Portra 400, Kodak Gold 200, Kodak Vision 200T Asteroid City, Canon Portrait">
</p>

---

## Fujifilm-Style Dual-Roll Translucent UI (Sony α6000 Dual-Dial)

This fork pairs the 3-stage ISP engine with a **translucent Fujifilm-inspired dual vertical film-roll HUD** (`PickerView.java` + `FujiRoll.java`), engineered specifically for the Sony α6000's 3.0" 16:9 LCD and its **two independent hardware rotary dials**:

<p align="center">
  <img src="docs/images/fuji-dual-roll-ui.jpg" width="840" alt="Fujifilm-style dual vertical film-roll translucent HUD on Sony A6000 Live View">
</p>

- **Outer Right Roll (`DIAL` — Top Control Dial `525/526` or `◄ / ►`):** Switches cleanly across **7 disjoint category rolls** covering 100% of built-in recipes and custom LUTs: `FAV` (Favorites), `LUT` (Custom `.RLT`/`.YML` LUTs), `FUJI` (Fujifilm color sims), `FILM` (Fuji Film, Kodak, Cine, Agfa, Polaroid), `BRND` (Hasselblad, Leica, Ricoh GR, Canon/Nikon, Pana/Olympus), `B&W` (Acros, Tri-X, T-Max, Ilford, Monochrom), and `SONY` (Creative Looks &amp; Picture Profiles).
- **Inner Right Roll (`WHEEL` — Rear Control Wheel `528/529` or `▲ / ▼`):** Scrolls film-canister badges (`STD`, `V`, `S`, `CC`, `NC`, `NN`, `RA`, `L01..L16`, `HNCS`, `P400`...) with live hardware ISP preview across ~75% unobstructed Live View and a floating callout card (`3D` tag, `★` favorite, summary, `ACTIVE` state).
- **Direct Shooting &amp; Quick Controls:** `OK` applies immediately · hold `OK` toggles `★ FAV` · `Fn` opens the chip editor (`WB / A-B / G-M / Exposure / DRO`) · `TRASH` hides/shows the HUD · `SHUTTER` autofocuses and captures directly · hold `MENU` opens the App Menu · short `MENU` exits.
- **Instant Switch Back to Classic UI:** Hold `MENU` → **`Picker style`** → toggle between **`Fuji Roll`** and **`Classic`** at any time (persisted across restarts).

---

## Wireless `.cube` LUT Sync &amp; Phone Workflow with [ChromaLUT](https://github.com/nzzlinh/ChromaLUT) (Android)

You do **not** need a PC, Python scripts, or card readers to load custom `.cube` or HaldCLUT looks onto your Sony α6000. **[ChromaLUT](https://github.com/nzzlinh/ChromaLUT)** is the dedicated Android companion app (Android 10+, no account, no ads, no tracking) built specifically for this fork:

<p align="center">
  <img src="docs/images/guide-hold-c1-wifi-sync.png" width="840" alt="Hold C1 on Sony α6000 for 0.6s to open Wi-Fi Sync QR code for ChromaLUT">
</p>

### 3-Step Workflow (Camera ↔ Android Phone)
1. **Install straight from Android (USB-OTG):** Download the latest signed APK from **[ChromaLUT Releases](https://github.com/nzzlinh/ChromaLUT/releases)**, plug your Sony α6000 into your phone via a USB-OTG cable, and tap **Check FW &amp; install Recipe Lab** — ChromaLUT verifies `ILCE-6000 FW 3.21` and SHA-256 checksums before installing.
2. **Hold `C1` (`0.6s`) on the α6000:** Directly from Live View or the Fuji Dual-Roll HUD, holding **`C1`** (`K_C1 = 622`, or dedicated `C2 = 623` on A7/A6300 bodies) launches **Wi-Fi Sync** with a scannable QR code (`WIFI:T:WPA;...`). *(Also available via **App Menu (hold `MENU`) → `Sync recipes`**.)*
3. **Scan QR &amp; Sync `.cube` / HaldCLUTs Over Wi-Fi:**
   - Import `.cube` 3D LUTs or HaldCLUT `.png` images into your offline phone library.
   - Preview each look through the **3-stage α6000 ISP simulator** with tone curve and estimated CIEDE2000 error — and optionally **self-calibrate** the preview to your own camera from a single RAW+JPEG pair.
   - Push looks wirelessly into any of the **16 custom LUT slots (`lut-01`..`lut-16`)** or override built-in profiles. Press **`MENU`** on the α6000 to close Wi-Fi, auto-reload the new `.RLT` tables, and shoot immediately.

<p align="center">
  <a href="https://github.com/nzzlinh/ChromaLUT/releases">
    <img src="https://img.shields.io/badge/Download_ChromaLUT_APK-GitHub_Releases_(Android_10%2B)-2dd4bf?style=for-the-badge&logo=github&logoColor=0e1117" alt="Download ChromaLUT APK">
  </a>
</p>

### Under the Hood: External LUT Engine &amp; CLI (`ExternalLuts.java`, `LinkServer.java`, `tools/import-lut.py`)
Every custom LUT is stored as a validated `1,528`-byte IEEE-CRC32 **`RLLT` v1** binary (`/LUTS/*.RLT`) — supporting both **16 standalone custom slots (`lut-01`..`lut-16`)** and **built-in profile overrides** (e.g. `fuji-classic-neg`):

- **In-Camera Loader (`ExternalLuts.java`):** Loads `/LUTS/*.RLT` (DOS 8.3 filenames), mirrors validated LUTs to internal storage so they survive SD card formatting, reloads automatically when exiting Wi-Fi Sync, and restores on cold boot via `BootReceiver`.
- **Wi-Fi Direct LUT API (`LinkServer.java`):** Exposes `GET /api/luts`, `PUT /files/LUTS/<NAME>.RLT` (strict magic/version/monotone/row-sum/7-bit/CRC32 validation + atomic `SAVING.TMP` write), and `DELETE /files/LUTS/<NAME>.RLT` on `192.168.122.1:8080`.
- **Desktop CLI Alternative (`tools/import-lut.py`):** Prefer a computer? Convert and push `.cube` / HaldCLUT files from the command line:
  ```bash
  # Convert a creative .cube LUT to standalone slot lut-01 (supports still, srgb-lin, srgb-lin-018, rec709)
  python3 tools/import-lut.py Kodak2383.cube --slot 1 --name "Kodak 2383" -o KODAK238.RLT

  # Or push directly over Wi-Fi while Transfer / Sync is open on the A6000
  python3 tools/import-lut.py Kodak2383.cube --slot 1 --name "Kodak 2383" --push 192.168.122.1:8080
  ```

---

## Core Hardware &amp; Systems Engineering (`jni/rlisp/rlisp.c`)

1. **Hardware `5×9×9` 3D LUT (8 Parity SRAM Banks):** Each look injects 405 signed 7-bit `(dY, dCb, dCr)` residual corrections across the CXD90014's companded YCbCr lattice (`0xF3217000..0xF3217880`) on top of its Q14 matrix and 96-knot 10-bit gamma table.
2. **Exact Live View ↔ 24MP Still Capture Parity:** Still capture uses the same active 3D LUT table as Live View, eliminating the live-preview vs. saved-JPEG color divergence.
3. **Cold-Boot `STATE.BIN` Identity-Matrix Guard:** Prevents an early hardware ISP reset race where an uninitialized identity matrix at `0xF3215600` could overwrite the saved stock matrix during `BootReceiver` reapply (`stock_ok()` enforces non-zero off-diagonal coefficients and `cmd_reapply()` verifies against `state.bin`).
4. **Full RAW+JPEG Unlocked on Previously JPEG-Only Looks:** Recipes like **GR Retro** no longer fall back to Sony's destructive `Picture Effect` (`Retro Photo`), restoring full 24MP RAW+JPEG capture.
5. **ARMv7 Cortex-A9 Soft-Float ABI Safety:** `librlisp.so` is compiled freestanding with `-msoft-float -mfloat-abi=soft` (verified `0` VFP/NEON instructions via `objdump` and `RESULT PONG` under `qemu-arm-static -cpu cortex-a9`), avoiding RTOS/kernel FPU traps.
6. **Saturation-Consistent Stage-3 Scaling:** `IspProfiles.lut3dDeltas()` scales Stage-3 `dCb`/`dCr` deltas proportionally with `color-saturation` (`1 + sat/32`), zeroing chroma cleanly at `sat = -32` so B&amp;W conversions stay strictly neutral.

---

## 39 Color-Science-Fitted Hardware ISP Looks (Summary)

All 39 looks below encode as `RLPP` v2 (`2,052` bytes: `F_GAMMA | F_MATRIX | F_LUT3D`), apply across Live View + 24MP Still Capture + Video, persist across power cycles via `BootReceiver`, and keep full RAW+JPEG intact:

| Brand Group | Count | Upgraded Recipes | Offline CC24 Avg $\Delta E_{00}$ (Old → New) | Skin Avg $\Delta E_{00}$ | Reference Data Source |
|---|---:|---|---:|---:|---|
| **Fuji Sim** | 11 | Provia, Velvia, Astia, Classic Chrome, Classic Negative, Nostalgic Neg, Reala Ace, Pro Neg Std, Pro Neg Hi, Eterna, Eterna Bleach Bypass | **0.81** (offline vs PD ref) | **0.79** | `bastibe/Darktable-Film-Simulation-Panel` Fuji styles (public domain) |
| **Fuji Film** | 5 | Fuji Pro 400H, Fuji Fortia 50, Fuji Superia 400, Fuji C200, Fuji Natura 1600 | 6.38 → **1.31** | **1.38** | Pat David / RawTherapee (`cedeber/hald-clut`, CC BY-SA 4.0) &amp; `t3mujinpack` (MIT) $144^3$ HaldCLUTs |
| **Hasselblad** | 1 | Hasselblad HNCS Natural | 1.79 → **0.48** | **0.44** | Phocus-measured `HNCS-Hasselblad-X2D-II.dcp` (29-knot `ProfileToneCurve` + `36×8×8` HSV `ProfileLookTable`, MIT) |
| **Leica** | 3 | Leica Contemporary, Leica Classic, Leica Eternal | 7.23 → **1.12** | **0.92** | Official Leica Q3 43 LUT telemetry (`Rla102277/LeicaLab`, MIT) + 244-pair Leica RAW+JPEG base (`Hncs`, MIT) |
| **Ricoh GR** | 5 | GR Positive Film, GR Negative Film, GR Bleach Bypass, GR Retro, GR Cross Process | 6.54 → **1.56** | **1.21** | `yunmin311/nikon-np3-recipes` $33^3$ sRGB GR LUTs &amp; `bastibe` ColorChecker-measured Ricoh GR `.dtstyle` profiles |
| **Kodak** | 11 | Portra 160 / 400 / 800, Gold 200, Ultra Max 400, Color Plus 200, Ektar 100, Ektachrome E100, Kodachrome 64, Vision3 500T (3200K), Vision 200T (Asteroid City) | 7.27 → **1.22** | **1.09** | Pat David / RawTherapee ($144^3$/$256^3$), `t3mujinpack` (MIT), `sjclijie/grmod-origin-luts` ($65^3$ CUBE), `hstockeb` (CC-BY 4.0) |
| **Canon** | 3 | Canon Standard, Canon Portrait, Canon Faithful | 3.37 → **0.47** | **0.56** | 115-SOOC Canon EOS R5/R6/R8/R3/R population (`Hncs`, MIT) &amp; Canon EOS Picture Style colorimetry |
| **Total** | **39** | **All 39 color looks running 3-stage hardware ISP** | **~1.0** (new) | **~1.0** | *No third-party LUT files are redistributed; only newly fitted Sony ISP hardware tables are stored.* |

> **Hardware support note:** The 3-stage `5×9×9` 3D LUT hardware pipeline (`F_LUT3D` + Still Capture pointer redirect) is validated and enabled on **Sony ILCE-6000 FW 3.21**. On other PlayMemories bodies where `rlisp` supports gamma+matrix (A5000, A5100, A6300, A7, A7R II), the app continues to work safely without writing A6000-specific 3D LUT addresses.

---

## Disclaimer

This is an independent, unofficial project. It is **not affiliated with, endorsed or sponsored by** Sony, Fujifilm, Kodak, Leica, Canon, Ricoh, Hasselblad or any other company. Their names are trademarks of their owners and are used only to say which look a recipe approximates.

The app changes how the camera's own software runs. Sony's end user license agreement restricts modifying and reverse engineering that software, and this project has no permission from Sony. You use it **at your own risk**.

---

## Roadmap &amp; Backlog

See **[docs/BACKLOG.md](docs/BACKLOG.md)** for the detailed backlog, including:
- ~~**Custom `.cube` 3D LUT Import**~~ — **Implemented!** (`ExternalLuts.java`, `LinkServer.java` `/api/luts` + `/files/LUTS/*.RLT`, Transfer Wi-Fi QR code, and `tools/import-lut.py`).
- ~~**Fujifilm-Style Dual-Roll Translucent Live View HUD**~~ — **Implemented!** (`FujiRoll.java`, `PickerView.java`, dual A6000 rotary dial mapping, toggleable with Classic UI).
- **Remaining Built-In Color Recipes:** Cine (*Cinestill 50D, Cinestill 800T, Classic Cinema*), Nikon (*Flat, Vivid*), Panasonic/Olympus (*L.ClassicNeo, Pop Art, Pale &amp; Light*), Other Stocks (*Agfa Vista 200, Agfa Ultra 100, Polaroid / Instax* with RAW+JPEG unlocked), and spectral B&amp;W curves.
- **Multi-Body 3D LUT Porting:** Extending the Still Capture pointer-redirect hook beyond ILCE-6000 FW 3.21 to A5100, A6300, A6500, and A7 II / A7R II.

---

## Installing &amp; Building

### Install onto Your Sony Camera

#### Option A — From Android Phone via [ChromaLUT](https://github.com/nzzlinh/ChromaLUT/releases) (No PC Needed)
1. Install the latest APK from **[ChromaLUT Releases](https://github.com/nzzlinh/ChromaLUT/releases)** (Android 10+).
2. Connect your Sony α6000 (`Setup → USB Connection → Auto` or `MTP`) to your phone with a USB-OTG cable and tap **Check FW &amp; install Recipe Lab** (verifies `ILCE-6000 FW 3.21` automatically before installing).
3. Unplug, power cycle, launch `MENU → Application → Application List → Recipe Lab`, and hold **`C1`** anytime to sync `.cube` LUTs wirelessly from ChromaLUT.

#### Option B — From Desktop via USB (`pmca-console.py`)
1. Download `RecipeLab.apk` from [Releases](https://github.com/nzzlinh/recipe-lab-sony-pmca/releases) and install using [PMCA-RE RELOADED](https://github.com/masterflai/pmca-re-reloaded) or [Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE):
   ```bash
   python3 pmca-console.py install -f RecipeLab.apk
   ```
2. Set `Setup → USB Connection → Auto` (macOS: `MTP`), connect USB, wait for `Task completed successfully.`, unplug, power cycle, and launch `MENU → Application → Application List → Recipe Lab`.
3. For full usage instructions, key bindings, custom recipes, QR sharing, Wi-Fi phone transfer, compatibility matrix, and troubleshooting, see [docs/FAQ.md](docs/FAQ.md), [docs/PICTURE-PROFILES.md](docs/PICTURE-PROFILES.md), and [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

### Run Unit Tests &amp; Build From Source
```bash
# Run full camera-free unit test suite (730 tests, run on JDK 17)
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

## Support This Research

If the **3-Stage Hardware 3D LUT pipeline**, **39 color-science-fitted film looks**, **custom `.cube` / Wi-Fi QR loader**, or **Fujifilm-style Dual-Roll HUD** brought new life to your Sony α6000, you can support ongoing hardware research and multi-body porting here:

- **Support this fork (3D LUT research &amp; new features):** [![Ko-fi](https://img.shields.io/badge/Ko--fi-linhnguyenduy-FF5E5B?style=flat-square&logo=ko-fi&logoColor=white)](https://ko-fi.com/linhnguyenduy) — [ko-fi.com/linhnguyenduy](https://ko-fi.com/linhnguyenduy)
- **Support upstream Recipe Lab (original foundation):** Built on [Recipe Lab](https://github.com/voxivoid/recipe-lab-sony-pmca) by André Domingues — please also consider supporting the original creator at [ko-fi.com/voxivoid](https://ko-fi.com/voxivoid).

---

## Credits &amp; License

- **Upstream Author:** **Based on Recipe Lab by [André Domingues (voxivoid)](https://github.com/voxivoid)** ([voxivoid/recipe-lab-sony-pmca](https://github.com/voxivoid/recipe-lab-sony-pmca)) — original app architecture, A6000 settings-store reverse engineering, custom recipes, QR sharing, Wi-Fi transfer, and initial 1D gamma + 3×3 matrix picture-profile pipeline.
- **Platform Reverse Engineering:** [ma1co](https://github.com/ma1co) ([Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE), [OpenMemories-Platform](https://github.com/ma1co/OpenMemories-Platform)), [masterflai](https://github.com/masterflai) ([PMCA-RE RELOADED](https://github.com/masterflai/pmca-re-reloaded)), and [ivica00](https://github.com/ivica00) ([bionz-x-research](https://github.com/ivica00/bionz-x-research), MIT).
- **Color-Science Reference Benchmarks:** Pat David / RawTherapee Film Simulation Collection (`cedeber/hald-clut`, CC BY-SA 4.0 collection), `t3mujinpack` (MIT), `ThomasHMD/hncs-lightroom-profile` (MIT), `songjiun10-collab/Hncs` (MIT), `Rla102277/LeicaLab` (MIT), `hstockeb/film-simulations-and-presets` (CC-BY 4.0), `bastibe/Darktable-Film-Simulation-Panel`, `yunmin311/nikon-np3-recipes`, `sjclijie/grmod-origin-luts` (the Gold 200 and Vision3 LUTs used are CC BY-SA 4.0, from `spektrafilm` by Andrea Volpato, rebuilt with `GRKit` recipes by ahonn). Full notices: [THIRD_PARTY_LICENSES.txt](assets/THIRD_PARTY_LICENSES.txt).
- **Bundled Libraries:** OpenMemories-Platform (MIT, © 2017 ma1co), Project Nayuki QR Code generator (MIT), ZXing 3.3.3 subset (Apache-2.0), Inter / Archivo / Space Mono fonts (SIL OFL 1.1).

**License:** [GNU General Public License v3.0](LICENSE) (© 2026 André Domingues; fork modifications © 2026 Linh D Nguyen).
Per GPL-3.0 section 7(b), any copy or modified version must preserve the attribution `"Based on Recipe Lab by André Domingues"` in its source notices and interactive Appropriate Legal Notices.
