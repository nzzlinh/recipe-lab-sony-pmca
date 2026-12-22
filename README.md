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
    Modified 2026-12-22 ·
    <a href="docs/BACKLOG.md">Roadmap &amp; Backlog</a>
  </sub>
</p>

---

> **GPL-3.0 &amp; Attribution Notice:** This repository is a modified fork **based on Recipe Lab by André Domingues** ([voxivoid/recipe-lab-sony-pmca](https://github.com/voxivoid/recipe-lab-sony-pmca)), released under the **GNU General Public License v3.0** ([LICENSE](LICENSE)) in accordance with GPL-3.0 sections 5 and 7(b). Upstream installation, compatibility, custom-recipe, and Wi-Fi transfer foundations belong to André Domingues, `ma1co`, and `ivica00` (see [Credits &amp; License](#credits--license)).

---

## Breakthrough Findings in This Fork

Stock Sony A6000 cameras (2014, FW 3.21) have **no Picture Profile menu**, no tone-curve editor, and no native film simulations. Previously, in-camera "recipes" could only approximate other brands with Creative Style sliders (`±3` saturation/contrast/sharpness) and white-balance shifts — unable to reproduce non-linear hue rotations (e.g., Fujifilm Classic Negative's red-orange/cyan-shadow split, Leica Classic's −24° blue-to-cyan shift, or Canon Portrait's rosy skin separation).

This fork unlocks the **hidden 3-stage hardware color pipeline inside Sony's CXD90014 (BIONZ X) ISP** on real A6000 FW 3.21 silicon — **100% RAM-only** (zero flash writes; power off and the camera is stock):

```
Linear Sensor RGB ──▶ [1] 3×3 Q14 Color Matrix ──▶ [2] 96-Knot 1D Gamma LUT ──▶ [3] Hardware 5×9×9 Companded YCbCr 3D LUT ──▶ Live View + 24MP JPEG
                       (0xF3215600, row-sum=1)      (0xF3215400, 10-bit)        (0xF3217000..7880 + Still Capture redirect)    (RAW untouched!)
```

### Key Hardware & Reverse-Engineering Discoveries (`jni/rlisp/rlisp.c`)

1. **CXD90014 Hardware `5×9×9` Companded YCbCr 3D LUT Decoded & Proven on Silicon:**
   - Reverse-engineered from A6000 FW 3.21 `av-cam.bin`:
     - **8-bank parity-interleaved SRAM scatter (`PERM`, `0x43bef2ac`):** 405 nodes (`5 Y × 9 Cb × 9 Cr`), each packing three signed 7-bit deltas `(dY, dCb, dCr ∈ [-64, +63])` mapped into `0xF3217000..0xF3217880` across 8 parity banks `(y&1)<<2 | (cb&1)<<1 | (cr&1)` (sizes `75, 60, 60, 48, 50, 40, 40, 32`).
     - **Chroma decompanding curve (`A6000_CHROMA_T2`, `0x43bef5f2`):** Hardware applies a non-linear 129-entry chroma companding table (`0..128 → 0..512`) with empirical `0.75×` residual delta gain — validated on real A6000 silicon to **~99% accuracy** (synthetic test patch `dCb=+48, dCr=-48`: forward model predicted RGB `(163.9, 193.5, 218.6)` vs real silicon `(165.3, 195.5, 215.8)`).
2. **24MP Still Capture 3D LUT Solved with an 8-Byte Pointer Redirect (No `lut_3d_wr` NOP!):**
   - *The trap:* Simply patching Sony's `lut_3d_wr` (`0x43b67a68`) to `bx lr` (the standard trick for gamma/matrix) breaks Still Capture on the A6000 because the Still Capture pipeline resets and reloads its 3D LUT SRAM through `lut_3d_wr` via caller `0x4381d294` — blocking it leaves uninitialized SRAM garbage (cyan shadows / green mids / peach highlights).
   - *The breakthrough:* Leave **both** `lut_ctrl_wr` and `lut_3d_wr` **100% original**. Instead, write our 405-word hardware table into a verified static `.rodata` UART debug-string page (`PA 0x83c25000` / `VA 0x43c25000`, `O_RDWR | O_SYNC` + `dsb sy`) and patch **only 8 bytes** at `0x4381d2fa` (`movw r3, #0x5000; movt r3, #0x43c2`) immediately before the untouched `bl 0x43b67a68`. Sony's own `lut_3d_wr` now loads *our* 3D LUT cleanly on every 24MP Still Capture frame, giving **1:1 Live View ↔ Still Capture parity** with zero stale cache when switching profiles!
3. **Boot-Race `STATE.BIN` Identity-Matrix Guard:**
   - Fixed a subtle cold-boot race where early hardware ISP reset temporarily leaves `0xF3215600` as an identity matrix `(1024, 0, 0 / 0, 1024, 0 / 0, 0, 1024)` during `BootReceiver` reapply, which previously overwrote the saved stock matrix and washed out ~22% chroma. `stock_ok()` now requires non-zero off-diagonal coefficients and `cmd_reapply()` verifies the live matrix against `state.bin`.
4. **Full RAW+JPEG Unlocked on Previously JPEG-Only Recipes:**
   - Recipes such as **GR Retro** no longer rely on Sony's destructive `Picture Effect` (`Retro Photo`), which forced JPEG-only mode and disabled RAW. They now run entirely inside the hardware ISP with **full 24MP RAW + JPEG** capture.
5. **ARMv7 Cortex-A9 Soft-Float Safety:**
   - `librlisp.so` is compiled freestanding with GNU `arm-linux-gnueabi-gcc` (`-msoft-float -mfloat-abi=soft`, verified `0` VFP/NEON instructions via `objdump` and `RESULT PONG` under `qemu-arm-static -cpu cortex-a9`), avoiding Cortex-A9 kernel/RTOS FPU traps.

---

## Real-Silicon Validation on Sony A6000 FW 3.21

Every upgraded group was first fitted via exact signed 3D Cholesky-factored **CIEDE2000 Levenberg–Marquardt** (`tools/fit-fuji-isp.py`, `tools/fit-extended-isp.py`, `tools/fit-kodak-canon-isp.py`) and then validated with **handheld RAW+JPEG test shots on a real Sony ILCE-6000 FW 3.21**, comparing the camera's straight-out-of-camera (SOOC) 24MP JPEG pixel-for-pixel against the ground-truth reference LUT applied to the matching `.ARW` file.

### 1. Fujifilm Classic Negative — RAW → Old Recipe Lab → New 3-Stage Hardware ISP vs Official Fuji LUT
*Real handheld A6000 shot (`DSC09697`): **Median $\Delta E_{00} = 1.08$, Mean $\Delta E_{00} = 1.58$** vs Fujifilm's official `Provia to Classic Neg sRGB.cube`.*

<p align="center">
  <img src="docs/images/fuji-classic-neg-comparison.jpg" width="900" alt="Sony A6000 Classic Negative comparison: RAW vs Old Recipe Lab vs New 3-stage ISP vs Official Fuji LUT">
</p>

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
| **Fuji Sim** | 11 | Provia, Velvia, Astia, Classic Chrome, Classic Negative, Nostalgic Neg, Reala Ace, Pro Neg Std, Pro Neg Hi, Eterna, Eterna Bleach Bypass | 5.75 → **0.94** | **0.77** | Fujifilm X-Trans camera profile HaldCLUTs &amp; tone curves (`abpy/FujifilmCameraProfiles`) |
| **Fuji Film** | 5 | Fuji Pro 400H, Fuji Fortia 50, Fuji Superia 400, Fuji C200, Fuji Natura 1600 | 6.38 → **1.31** | **1.38** | Pat David / RawTherapee (`cedeber/hald-clut`, GPL-3.0) &amp; `t3mujinpack` (MIT) $144^3$ HaldCLUTs |
| **Hasselblad** | 1 | Hasselblad HNCS Natural | 1.79 → **0.48** | **0.44** | Phocus-measured `HNCS-Hasselblad-X2D-II.dcp` (29-knot `ProfileToneCurve` + `36×8×8` HSV `ProfileLookTable`, MIT) |
| **Leica** | 3 | Leica Contemporary, Leica Classic, Leica Eternal | 7.23 → **1.12** | **0.92** | Official Leica Q3 43 LUT telemetry (`Rla102277/LeicaLab`, MIT) + 244-pair Leica RAW+JPEG base (`Hncs`, MIT) |
| **Ricoh GR** | 5 | GR Positive Film, GR Negative Film, GR Bleach Bypass, GR Retro, GR Cross Process | 6.54 → **1.56** | **1.21** | `yunmin311/nikon-np3-recipes` $33^3$ sRGB GR LUTs &amp; `bastibe` ColorChecker-measured Ricoh GR `.dtstyle` profiles |
| **Kodak** | 11 | Portra 160 / 400 / 800, Gold 200, Ultra Max 400, Color Plus 200, Ektar 100, Ektachrome E100, Kodachrome 64, Vision3 500T (3200K), Vision 200T (Asteroid City) | 7.27 → **1.22** | **1.09** | Pat David / RawTherapee ($144^3$/$256^3$), `t3mujinpack` (MIT), `sjclijie/grmod-origin-luts` ($65^3$ CUBE), `hstockeb` (CC-BY 4.0) |
| **Canon** | 3 | Canon Standard, Canon Portrait, Canon Faithful | 3.37 → **0.47** | **0.56** | 115-SOOC Canon EOS R5/R6/R8/R3/R population (`Hncs`, MIT) &amp; Canon EOS Picture Style colorimetry |
| **Total** | **39** | **All 39 color looks running 3-stage hardware ISP** | **~6.1 → ~1.1** | **~0.98** | *No third-party LUT files are redistributed; only newly fitted Sony ISP hardware tables are stored.* |

> **Hardware support note:** The 3-stage `5×9×9` 3D LUT hardware pipeline (`F_LUT3D` + Still Capture pointer redirect) is currently validated and enabled on **Sony ILCE-6000 FW 3.21**. On other PlayMemories bodies where `rlisp` supports gamma+matrix (A5000, A5100, A6300, A7, A7R II), the app continues to work safely without applying A6000-specific 3D LUT memory addresses.

---

## Roadmap &amp; Backlog

See **[docs/BACKLOG.md](docs/BACKLOG.md)** for the detailed backlog, including:
- **Custom `.cube` 3D LUT Import:** Compile any user-provided `17³`/`33³`/`65³` `.cube` LUT directly into a `2,052`-byte `RLPP` v2 hardware profile (`96-knot Gamma + 3×3 Matrix + 5×9×9 3D LUT`) and load it from the SD card (`RECIPES/LUTS/`).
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
# Run full camera-free unit test suite (717/717 tests passing on JDK 21)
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
- **Color-Science Reference Benchmarks:** Pat David / RawTherapee Film Simulation Collection (`cedeber/hald-clut`, GPL-3.0), `t3mujinpack` (MIT), `ThomasHMD/hncs-lightroom-profile` (MIT), `songjiun10-collab/Hncs` (MIT), `Rla102277/LeicaLab` (MIT), `hstockeb/film-simulations-and-presets` (CC-BY 4.0), `bastibe/Darktable-Film-Simulation-Panel`, `yunmin311/nikon-np3-recipes`, `sjclijie/grmod-origin-luts`, and `abpy/FujifilmCameraProfiles`.
- **Bundled Libraries:** OpenMemories-Platform (MIT, © 2017 ma1co), Project Nayuki QR Code generator (MIT), ZXing 3.3.3 subset (Apache-2.0), Inter / Archivo / Space Mono fonts (SIL OFL 1.1).

**License:** [GNU General Public License v3.0](LICENSE) (© 2026 André Domingues; fork modifications © 2026 Linh D Nguyen).
Per GPL-3.0 section 7(b), any copy or modified version must preserve the attribution `"Based on Recipe Lab by André Domingues"` in its source notices and interactive Appropriate Legal Notices.
