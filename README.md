<p align="center">
  <img src="dist/icon-512.png" width="92" alt="Recipe Lab++ icon">
</p>

<h1 align="center">Recipe Lab++ — In-Camera 3D LUT &amp; Film Simulation for Sony</h1>

<p align="center">
  <b>Bring real Fujifilm, Kodak, Leica, Hasselblad &amp; custom <code>.cube</code> 3D LUTs straight inside your Sony camera.</b><br>
  Zero shutter lag · Works in <b>Live View, 24MP Photos &amp; Video</b> · Keeps <b>Sony's full native Autofocus &amp; RAW+JPEG</b> · Auto EXIF Look Tags.<br>
  <i>Works with <b>MacBook, Windows, Linux, iPhone/iPad</b> (via SD card &amp; Web Converter), and <b>Android</b> (via <b>ChromaLUT</b> Wi-Fi).</i>
</p>

<p align="center">
  <a href="https://chromalut.dlinhvn.io.vn/">
    <img src="https://img.shields.io/badge/Official_Website-chromalut.dlinhvn.io.vn-E86E34?style=for-the-badge" alt="Official Website chromalut.dlinhvn.io.vn">
  </a>
  <a href="https://chromalut.dlinhvn.io.vn/film-looks/">
    <img src="https://img.shields.io/badge/Try_60_Film_Looks-On_Your_Own_Photo-1C1B19?style=for-the-badge" alt="Try 60 Film Looks in Browser">
  </a>
  <a href="https://github.com/nzzlinh/recipe-lab-pp/releases">
    <img src="https://img.shields.io/badge/Download_APK-Recipe_Lab++-F2EFE9?style=for-the-badge&logo=github&logoColor=0E0E0D" alt="Download Recipe Lab++ APK">
  </a>
  <a href="https://nzzlinh.github.io/recipe-lab-pp/converter.html">
    <img src="https://img.shields.io/badge/.cube_→_.RLT_Converter-Mac_%2F_iPhone_%2F_PC-1C1B19?style=for-the-badge" alt="Online .cube to .RLT Converter">
  </a>
  <a href="https://ko-fi.com/linhnguyenduy">
    <img src="https://img.shields.io/badge/Support_on_Ko--fi-Buy_Me_a_Coffee-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white" alt="Support on Ko-fi">
  </a>
</p>

<p align="center">
  <sub>
    <b>Official Website:</b> <a href="https://chromalut.dlinhvn.io.vn/"><b>chromalut.dlinhvn.io.vn</b></a> (<a href="https://chromalut.dlinhvn.io.vn/">English</a> · <a href="https://chromalut.dlinhvn.io.vn/vi/">Tiếng Việt</a>) ·
    <a href="https://github.com/nzzlinh/ChromaLUT"><b>ChromaLUT (Android)</b></a> ·
    <a href="https://nzzlinh.github.io/recipe-lab-pp/compare.html"><b>Camera Compare Lab</b></a> ·
    <a href="docs/FAQ.md">FAQ</a><br>
    <b>100% Free &amp; Open Source (<a href="LICENSE">GPL-3.0</a>)</b> · Based on <a href="https://github.com/voxivoid/recipe-lab-sony-pmca"><b>Recipe Lab</b></a> by André Domingues
  </sub>
</p>

> ### 🌐 Try It Online Before Installing — **[chromalut.dlinhvn.io.vn](https://chromalut.dlinhvn.io.vn/)**
> | What You Can Do Online | Link |
> |---|---|
> | **Official Website &amp; Overview** *(English &amp; Tiếng Việt)* | [**chromalut.dlinhvn.io.vn**](https://chromalut.dlinhvn.io.vn/) · [**Bản Tiếng Việt**](https://chromalut.dlinhvn.io.vn/vi/) |
> | **Try 60 Film Looks on Your Own Photo** *(WebGL2 3D LUT, 100% offline in browser)* | [**chromalut.dlinhvn.io.vn/film-looks/**](https://chromalut.dlinhvn.io.vn/film-looks/) |
> | **Visual Step-by-Step Install Guide** *(Android USB-OTG, Mac, Windows, Linux)* | [**chromalut.dlinhvn.io.vn/install/**](https://chromalut.dlinhvn.io.vn/install/) |
> | **Convert Your Own `.cube` LUT → SD Card ZIP** *(visual 16-slot picker + live preview)* | [**Online `.cube` → `.RLT` Converter**](https://nzzlinh.github.io/recipe-lab-pp/converter.html) |
> | **Real Sony α6000 SOOC &amp; ΔE₀₀ Proof Gallery** *(interactive before/after sliders)* | [**Camera Comparison Lab**](https://nzzlinh.github.io/recipe-lab-pp/compare.html) |

---

## 1. Supported Sony Cameras &amp; Your Computer / Phone

> **Why is the camera app called `.apk`? Do I need an Android phone?**
> **No!** Older Sony PlayMemories cameras secretly run a tiny Android system *inside the camera itself*. You install `RecipeLab.apk` **onto your Sony camera** from a **Mac, Windows PC, Linux PC, or Android phone** — once installed, all **56 hardware film looks** (39 color 3D LUTs + 17 B&W stocks) run **100% inside the camera** with no phone needed.

### Supported Sony Cameras

| Sony Camera Model | Required Firmware | What Works Today | Status |
|---|---|---|---|
| **Sony α6000** (`ILCE-6000`) | **`3.21`** | **Full 3D LUT Engine:** Built-in color & B&W hardware film looks + custom `.cube` LUTs (`.RLT`) + Fuji Dual-Dial UI + Hold `C1` Wi-Fi sync + Photos & Video | **Fully Verified** |
| **Sony α6300** (`2.01`), **α6500** (`1.06`), **α7** (`3.20`), **α5100** (`3.10`), **α5000** (`1.10`) | Latest Sony FW listed | **Full 3D LUT Engine (built into main release):** Tone Curve + Color Matrix + 3D LUT + Fuji Dual-Dial UI *(single-wheel support on α5000 / α5100)* — [Testing & Report Guide](docs/EXPERIMENTAL-CXD90014.md) | **Community-Tested Working** |
| **Sony α7R / α7S** (`3.20`), **α7 II / α7R II** (`4.01`), **α7S II** (`3.01`), **RX100 III / IV / V** (`2.00`), **HX60 / HX60V** (`2.10`) | Latest Sony FW listed | **Full 3D LUT Engine (built into main release):** Static firmware offsets included — try it and share `RECIPLAB/REPORT.TXT` to confirm your body! ([Guide](docs/EXPERIMENTAL-CXD90014.md)) | **Experimental (Ready to Test)** |
| **NEX-5R, NEX-5T, NEX-6** &amp; other PlayMemories cameras | Any | Standard Sony Creative Style &amp; White Balance recipes (no hardware 3D LUT) | **Basic Recipes Only** |

*(Note: Newer Sony cameras from **α6100 / α6400 / α6600 / α7 III** onward removed Sony's PlayMemories app system and cannot install `.apk` camera apps.)*

### Works With Your Setup (Mac, Windows, iPhone, or Android)

| Your Setup | Install Camera App | Use All 56 Built-In Hardware Looks | Add Custom `.cube` LUTs |
|---|---|---|---|
| **MacBook + iPhone / iPad** | Plug camera into Mac via USB | Runs inside camera (no phone needed) | Convert in Safari/Chrome via **[Online `.cube` → `.RLT` Converter](https://nzzlinh.github.io/recipe-lab-pp/converter.html)** → copy `LUTS/` + `RECIPES/` to SD card |
| **Windows / Linux PC** | Plug camera into PC via USB | Runs inside camera (no phone needed) | Convert in browser via **[Online `.cube` → `.RLT` Converter](https://nzzlinh.github.io/recipe-lab-pp/converter.html)** → copy `LUTS/` + `RECIPES/` to SD card |
| **Android Phone (No PC)** | Plug camera into phone via USB-OTG ([ChromaLUT](https://github.com/nzzlinh/ChromaLUT)) | Runs inside camera (no phone needed) | Beam `.cube` wirelessly over Wi-Fi QR via **[ChromaLUT](https://github.com/nzzlinh/ChromaLUT)** (or SD card) |

---

## 2. How Is Recipe Lab++ Different From Original Recipe Lab?

Original [**Recipe Lab**](https://github.com/voxivoid/recipe-lab-sony-pmca) is a fantastic app, and its built-in film recipes work by adjusting Sony's normal menu settings (**Creative Style Contrast/Saturation** + **White Balance tint**).

The catch? **Basic menu sliders affect the entire photo at once.** If a recipe shifts White Balance toward blue-green to make leaves look like Fujifilm *Classic Negative*, **it also turns human skin greenish-blue** and washes out every color equally.

**Recipe Lab++ unlocks a hidden 3D Color LUT processor built directly into Sony's BIONZ X image chip.** Instead of tinting the whole photo, the camera hardware can now **shift individual colors independently** — rotating green leaves into rich Fujifilm emerald-teal while keeping skin tones warm and shadows matte — **in real time before the JPEG is even created**:

<p align="center">
  <img src="docs/images/compare-classic-neg-upstream-vs-fork.jpg" width="960" alt="Classic Negative comparison: Original Sony Standard vs Upstream Recipe Lab sliders vs Recipe Lab++ Hardware 3D LUT">
</p>

<p align="center">
  <a href="https://nzzlinh.github.io/recipe-lab-pp/compare.html"><b>Drag the Interactive Before / After Slider Yourself →</b></a>
</p>

### At a Glance: Why Shooters Use Recipe Lab++

| Feature | Original Recipe Lab *(Menu Sliders)* | Post-Capture Software LUT Apps | **Recipe Lab++ *(Hardware 3D LUT)*** |
|---|---|---|---|
| **True film color separation** *(e.g. teal leaves + warm skin)* | No — sliders tint the whole photo | Yes (processed after shooting) | **Yes — real 3D LUT inside Sony's image chip** |
| **Shutter speed &amp; burst shooting** | Instant | Slow CPU queue / heat pause after shots | **Instant (0ms lag, full native burst speed)** |
| **Live View &amp; Video support** | Basic sliders | Approximated preview; **no Video** | **Exact 1:1 color in Live View, 24MP Photos &amp; Video** |
| **Sony Autofocus &amp; normal shooting UI** | Exit app &amp; shoot normally | Must stay inside app viewfinder | **Exit app &amp; shoot in Sony's normal UI with full AF tracking** |
| **Load your own `.cube` LUTs** | No | Yes | **Yes — via Browser + SD card or Android Wi-Fi QR** |
| **24MP RAW + JPEG saved together** | Disabled on Picture Effect recipes | JPEG only | **Always keeps untouched 24MP RAW + graded JPEG** |
| **Safety &amp; Price** | Free &amp; Open Source | Often paid / closed-source / account required | **100% Free, Open Source, Offline &amp; RAM-only safe** |

---

## 3. Load Any Custom `.cube` LUT (Mac, iPhone, Windows, or Android)

Want to load your own `.cube` LUTs (from Fujifilm/Kodak packs, DaVinci Resolve, Lightroom, etc.) onto your camera? Pick whichever workflow fits your devices:

### Way A — Browser + SD Card (MacBook, Windows, iPhone, iPad — No App Needed!)

1. Open the **[Online `.cube` → `.RLT` Converter](https://nzzlinh.github.io/recipe-lab-pp/converter.html)** in Safari, Chrome, or Firefox *(runs 100% offline in your browser — nothing is uploaded)*.
2. Drop your **`.cube`** (or HaldCLUT `.png`) file, check the live Sony viewfinder preview, tap a free slot (`01`–`16`, auto-advances after each export), and click **Download SD Card ZIP**.
3. Unzip the download and copy **both** folders (`LUTS/` and `RECIPES/`) to the root of your camera's SD card *(merge if those folders already exist)*:
   ```text
   SD Card/
   ├── LUTS/
   │   ├── KODAK238.RLT
   │   └── CINETEAL.RLT
   └── RECIPES/
       ├── KODAK238.YML
       └── CINETEAL.YML
   ```
4. Put the SD card back in your camera, **reopen Recipe Lab++**, and turn the top dial to **`LUT`** — your custom look appears right in the roll! *(Recipe Lab++ automatically backs up your LUTs and custom recipes inside the camera so they stay even if you swap cards.)*
   - *Only copied an `.RLT` file without a `.YML` recipe?* Open any recipe, press **`Fn`** to open the chips panel, and pick your custom LUT in the **`GAMMA`** row (or if you created an override `.RLT`, simply select the built-in look it overrides).

### Way B — Wireless QR Sync From Android ([ChromaLUT](https://github.com/nzzlinh/ChromaLUT))

Have an Android phone? You don't even need to take out the SD card:

<p align="center">
  <img src="docs/images/guide-hold-c1-wifi-sync.png" width="820" alt="Hold C1 on Sony α6000 to open Wi-Fi QR code and sync .cube LUTs wirelessly from ChromaLUT">
</p>

1. Install **[ChromaLUT](https://github.com/nzzlinh/ChromaLUT/releases)** (Android 10+, no account, no ads, 100% offline).
2. Inside **Recipe Lab++** on your camera, **hold the `C1` button for 0.6 seconds** — a Wi-Fi QR code pops right up on screen.
3. Scan the QR code in ChromaLUT, preview your `.cube` LUT, and tap **Send to Camera**. Press `MENU` on the camera and shoot immediately!
4. **Automatic EXIF Film Look Tagging:** Recipe Lab++ stamps `RL:<Look Name>` directly into each photo's EXIF `ImageDescription` (`0x010E`, 0-byte size change) and `RECIPLAB/PROFILES.TXT`, so ChromaLUT's Film Frame Studio automatically knows which film look each photo was shot with!

---

## 4. Fujifilm-Style Dual-Dial Interface + 56 Built-In Hardware Looks

We redesigned the camera screen around a **translucent Fujifilm-inspired dual film-roll HUD** so 75% of your Live View stays clear while you preview film stocks in real time:

<p align="center">
  <img src="docs/images/fuji-dual-roll-ui.jpg" width="840" alt="Fujifilm-style dual vertical film-roll HUD on Sony A6000 Live View">
</p>

- **Top Dial (`DIAL` or `◄ / ►`):** Switches film categories — `FAV` (Favorites), `LUT` (Your Custom `.RLT` LUTs), `FUJI` (11 Fujifilm Simulations), `FILM` (Kodak &amp; Fuji Film Stocks), `BRND` (Hasselblad, Leica, Ricoh GR, Canon), `B&W` (17 Hardware B&W Film Stocks), and `SONY`.
- **Rear Wheel (`WHEEL` or `▲ / ▼`):** Scrolls individual film rolls with instant live preview on screen.
- **On-Camera LUT Strength (`10%–100%`) &amp; Instant Before/After Compare:** Press **`AEL`** *(or **`PLAY ▶`** on α5000 / α5100)* anytime to toggle a live **Before / After** comparison against stock Sony Standard (`BEFORE: SONY STD`). Press **`Fn`** *(or the red **`MOVIE/REC`** button on α5000 / α5100)* to open the chips strip and dial **`STRENGTH`** (`10%` to `100%` in `10%` steps) on any built-in or custom `.cube` LUT — blending all 3 hardware ISP stages cleanly in real time!
- **Quick Buttons:** `OK` applies · hold `OK` stars `★ FAV` · `AEL` / `PLAY` Before/After compare · `Fn` / `REC` fine-tunes `STRENGTH` / WB / Exposure · `C1` (hold) opens Wi-Fi QR Sync *(or hold `MENU` on α5000/α5100)* · `MENU` exits back to Sony's normal shooting screen with your look active!
- *(Prefer the classic list layout? Hold `MENU` → `Picker style` → switch between **`Fuji Roll`** and **`Classic`** anytime.)*

### Real Straight-Out-of-Camera Samples (Unedited 24MP JPEGs from Sony α6000)

<p align="center">
  <img src="docs/images/a6000-silicon-ext-5looks.jpg" width="900" alt="Real Sony A6000 SOOC JPEG samples: Fuji Pro 400H, Hasselblad HNCS, Leica Classic, Ricoh GR Positive Film, GR Retro">
</p>

<p align="center">
  <img src="docs/images/a6000-silicon-kodak-canon-4looks.jpg" width="900" alt="Real Sony A6000 SOOC JPEG samples: Kodak Portra 400, Kodak Gold 200, Kodak Vision 200T, Canon Portrait">
</p>

**All 56 Upgraded Built-In Hardware Looks Included Out of the Box (39 Color 3D LUTs + 17 B&W Film Stocks):**
- **Fujifilm Simulations (11 Color):** Provia, Velvia, Astia, Classic Chrome, Classic Negative, Nostalgic Neg, Reala Ace, Pro Neg Std, Pro Neg Hi, Eterna, Eterna Bleach Bypass.
- **Kodak Film &amp; Cine (11 Color):** Portra 160, Portra 400, Portra 800, Gold 200, UltraMax 400, ColorPlus 200, Ektar 100, Ektachrome E100, Kodachrome 64, Vision3 500T, Vision 200T (Asteroid City).
- **Fuji Analog Film (5 Color):** Pro 400H, Superia 400, C200, Natura 1600, Fortia 50.
- **Iconic Camera Brands (12 Color):** Hasselblad HNCS Natural · Leica Classic, Contemporary, Eternal · Ricoh GR Positive Film, Negative Film, Bleach Bypass, Retro *(now with full RAW+JPEG!)*, Cross Process · Canon Portrait, Standard, Faithful.
- **Hardware B&amp;W Film Stocks (17 Monochrome — Full RAW+JPEG!):** Real 96-knot film H&amp;D toe/shoulder tone curves + 3×3 optical Wratten channel-mixer matrices for **Fuji Acros** (`Neutral`, `+Ye`, `+R`, `+G`), **Kodak** (`Tri-X 400`, `T-Max`, `Tri-X 1600`), **Ricoh GR** (`Hi-Contrast B&W`, `Hard Monotone`, `Soft Monotone`), **Leica Monochrom**, **Panasonic L.Monochrome D**, and **Ilford** (`HP5`, `FP4`, `Delta 100`, `Delta 3200`, `Pan F 50`). Previously JPEG-only HC Mono recipes now shoot full **24MP RAW+JPEG**!

---

## 5. How to Install (Takes 3 Minutes — 100% Safe &amp; Reversible)

> **Prefer a visual guide?** Read the illustrated setup walkthrough on our official website: **[chromalut.dlinhvn.io.vn/install/](https://chromalut.dlinhvn.io.vn/install/)** *(or [Tiếng Việt](https://chromalut.dlinhvn.io.vn/vi/install/))*.
>
> **Is it safe for my camera?**
> **Yes.** The color engine runs **100% in temporary RAM** — it never modifies or flashes your camera's internal Sony firmware. Switching back to *Factory* (or pulling the battery) returns the camera to stock Sony colors cleanly.

### Option 1 — Install From MacBook, Windows, or Linux (via USB)
1. Download **`RecipeLab.apk`** from [**Releases**](https://github.com/nzzlinh/recipe-lab-pp/releases).
2. Download [**PMCA-RE RELOADED**](https://github.com/masterflai/pmca-re-reloaded/releases) (graphical installer for **macOS, Windows, and Linux** — no command line needed).
3. On your Sony camera, go to `MENU → Setup → USB Connection` and choose **`MTP`** (recommended on Mac) or **`Auto`**, then connect the camera via a data USB cable.
4. In PMCA-RE RELOADED, select **`RecipeLab.apk`** and click **Install**. *(Or via terminal with [`Sony-PMCA-RE`](https://github.com/ma1co/Sony-PMCA-RE): `python3 pmca-console.py install -f RecipeLab.apk`.)*
5. Unplug USB, turn the camera off and back on, then open **`MENU → Application → Application List → Recipe Lab++`**.
6. Pick any film look, press **`OK`**, then press **`MENU`** to exit and shoot normally with full Sony autofocus!

### Option 2 — Install From an Android Phone (No Computer Needed)
1. Install **[ChromaLUT](https://github.com/nzzlinh/ChromaLUT/releases)** on your Android phone (Android 10+).
2. Connect your Sony camera (`USB Connection → Auto` or `MTP`) to your phone using a **USB-OTG cable** and tap **Check FW &amp; Install**.
3. Unplug, restart the camera, and launch **`MENU → Application → Application List → Recipe Lab++`**.

---

<details>
<summary><b>For Engineers &amp; Color Scientists: 3-Stage Hardware ISP Architecture, Benchmarks &amp; CLI Tools (Click to Expand)</b></summary>

<br>

### Hardware Pipeline (`jni/rlisp/rlisp.c`)

```text
14-bit Sensor RAW ─▶ [1] 3×3 Q14 Matrix ─▶ [2] 96-Knot 10-bit Gamma SRAM ─▶ [3] 5×9×9 Companded YCbCr 3D LUT ─▶ Live View + 24MP JPEG + Video
                                                                              (405 nodes · 8 parity SRAM banks)     (24MP RAW file untouched)
```

1. **Non-Linear Color Accuracy (3 Stages vs. 2 Stages):** Adding Stage 3 (`5×9×9` YCbCr 3D LUT at `0xF3217000..0xF3217880`) drops ColorChecker 24 residual error from **2.68–7.19 ΔE₀₀** (2-stage affine matrix ceiling) down to **0.47–1.80 ΔE₀₀** (~1.0 ΔE₀₀ average across all 39 looks).

<p align="center">
  <img src="docs/images/tech-3stage-nonlinear-ablation.png" width="920" alt="3-Stage vs 2-Stage ΔE00 ablation and Classic Negative CIELAB vector field">
</p>

2. **Differential Tonal Smoothness (`dY/dEV`) &amp; Zero 8-Bit Comb-Gap Banding:** Executing the transform in 10-bit hardware SRAM *before* JPEG encoding yields **0% histogram comb gaps** (vs. **25.1% missing tonal codes** when applying a software LUT to an 8-bit JPEG after capture).

<p align="center">
  <img src="docs/images/tech-tone-differential-smoothness.png" width="920" alt="96-knot hardware curves, dY/dEV smoothness, and 10-bit HW vs 8-bit post-LUT histogram comb-gap proof">
</p>

3. **Real Sony α6000 Silicon Validation (`DSC09701`–`DSC09709`):** Across 9 handheld indoor RAW+JPEG captures on physical `ILCE-6000 FW 3.21` silicon (single global RAW scale `1.080`), unedited SOOC JPEGs achieve **2.14–2.56 median ΔE₀₀** against ground-truth reference LUTs.

<p align="center">
  <img src="docs/images/tech-silicon-pixel-heatmap.png" width="920" alt="Real Sony A6000 spatial CIEDE2000 heatmap and per-pixel CDF">
</p>

### Command-Line `.cube` Converter &amp; Build Commands

```bash
# Convert a .cube or HaldCLUT .png via Python CLI (matches the online browser converter)
python3 tools/import-lut.py Kodak2383.cube --slot 1 --name "Kodak 2383" -o KODAK238.RLT

# Push directly over Wi-Fi while Sync is open on the camera
python3 tools/import-lut.py Kodak2383.cube --slot 1 --name "Kodak 2383" --push 192.168.122.1:8080

# Run camera-free unit test suite (JDK 17) & build v1-signed APK (ARMv7 soft-float, 0 VFP instructions)
./tools/test.sh
./build.sh
```

More technical documentation: [docs/FAQ.md](docs/FAQ.md) · [docs/PICTURE-PROFILES.md](docs/PICTURE-PROFILES.md) · [docs/EXPERIMENTAL-CXD90014.md](docs/EXPERIMENTAL-CXD90014.md) · [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) · [docs/BACKLOG.md](docs/BACKLOG.md).

</details>

---

## Support This Project

If this fork's **in-camera 3D LUT engine**, **56 hardware film looks**, **online `.cube` → `.RLT` converter**, or **Fujifilm-style Dual-Roll UI** breathed new life into your Sony camera, you can support ongoing development and multi-camera porting here:

- **Support Recipe Lab++ (3D LUT engine, Web/ChromaLUT tools &amp; new features):** [![Ko-fi](https://img.shields.io/badge/Ko--fi-linhnguyenduy-FF5E5B?style=flat-square&logo=ko-fi&logoColor=white)](https://ko-fi.com/linhnguyenduy) — [ko-fi.com/linhnguyenduy](https://ko-fi.com/linhnguyenduy)
- **Support upstream Recipe Lab (original foundation):** Built on [Recipe Lab](https://github.com/voxivoid/recipe-lab-sony-pmca) by André Domingues — please also consider supporting the original creator at [ko-fi.com/voxivoid](https://ko-fi.com/voxivoid).

---

## Disclaimer, Credits &amp; License

> **GPL-3.0 &amp; Attribution Notice:** This repository is a modified fork **based on Recipe Lab by [André Domingues (voxivoid)](https://github.com/voxivoid)** ([voxivoid/recipe-lab-sony-pmca](https://github.com/voxivoid/recipe-lab-sony-pmca)), released under the **GNU General Public License v3.0** ([LICENSE](LICENSE)) in accordance with GPL-3.0 sections 5 and 7(b).

- **Disclaimer:** Independent, unofficial project — **not affiliated with, endorsed, or sponsored by** Sony, Fujifilm, Kodak, Leica, Canon, Ricoh, Hasselblad, or any other company. Trademarks are used solely to identify which look a recipe approximates. Modifying how camera software runs is restricted by Sony's EULA; use **at your own risk**.
- **Platform &amp; Research Credits:** [André Domingues (`voxivoid`)](https://github.com/voxivoid), [`ma1co`](https://github.com/ma1co) ([Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE), [OpenMemories-Platform](https://github.com/ma1co/OpenMemories-Platform)), [`masterflai`](https://github.com/masterflai) ([PMCA-RE RELOADED](https://github.com/masterflai/pmca-re-reloaded)), and [`ivica00`](https://github.com/ivica00) ([bionz-x-research](https://github.com/ivica00/bionz-x-research)).
- **Color-Science Reference Benchmarks:** Pat David / RawTherapee Film Simulation Collection (`cedeber/hald-clut`, CC BY-SA 4.0), `t3mujinpack` (MIT), `ThomasHMD/hncs-lightroom-profile` (MIT), `songjiun10-collab/Hncs` (MIT), `Rla102277/LeicaLab` (MIT), `hstockeb/film-simulations-and-presets` (CC-BY 4.0), `bastibe/Darktable-Film-Simulation-Panel` (public domain), `yunmin311/nikon-np3-recipes`, `sjclijie/grmod-origin-luts`. No third-party LUT files are redistributed; full notices in [assets/THIRD_PARTY_LICENSES.txt](assets/THIRD_PARTY_LICENSES.txt).

**License:** [GNU General Public License v3.0](LICENSE) (© 2026 André Domingues; fork modifications © 2026 Linh D Nguyen). Any copy or modified version must preserve `"Based on Recipe Lab by André Domingues"`.
