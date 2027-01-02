# Multi-Body CXD90014 3-Stage 3D LUT Support (Merged into `main`)

Recipe Lab extends the **Stage-3 Hardware `5×9×9` Companded YCbCr 3D LUT** (`jni/rlisp/lut3d_bodies.h`) to **100% of all 15 Sony CXD90014 (BIONZ X) camera models** in `IspBodies.ROWS` (`16` model rows total).

Every offset and 32-byte signature was statically extracted and verified from Sony's official firmware updater `av-cam.bin` images:
- **Identical CamCore MMIO layout across all 16 rows:** Gamma SRAM `0xF3215300`, Matrix `0xF321550C`, 3D LUT arbiter `0xF3215D40`, and 8 parity SRAM banks `0xF3217000..0xF3217880`.
- **Identical single `bl lut_3d_wr` callsite** with 8-byte `r3` pointer-redirect hook (`movw/movt r3, #buf_va`) and 4K-page-aligned static `.rodata` buffer slot (`0 + 1620 <= 4096` bytes).
- **Single-Wheel Body Ergonomics (`A5000`, `A5100`, `HX60/HX60V`):** On bodies with only one physical rear wheel (which Sony maps to `DIAL_1 = 525/526`), Fuji Dual-Roll mode automatically binds that wheel to the inner Film Roll and `◄ / ►` to the outer Category Roll.
- **100% RAM-only, fail-closed safety:** `librlisp.so` checks all 32-byte signatures (`gamma`, `matrix`, `lut_ctrl_wr`, `lut_3d_wr`, `cap_sig`) and 16-byte `.rodata` signature (`buf_sig`) before writing any byte to DDR. A power cycle / battery pull restores stock firmware.

## 1. All 16 Supported CXD90014 Rows (`jni/rlisp/lut3d_bodies.h`)

| Model | Target FW | `lut_ctrl_wr` | `lut_3d_wr` | `cap_off` | `buf_off` (`.rodata`) | Status |
|---|---|---|---|---|---|---|
| **ILCE-6000** | `3.21` | `0x626988` | `0x626a68` | `0x2dc2f8` | `0x6e4000` | **Hardware-verified** |
| **ILCE-6300** | `2.01` | `0x6eae90` | `0x6eaf70` | `0x3a2870` | `0x7df000` | **Community-tested working** |
| **ILCE-6500** | `1.06` | `0x70d280` | `0x70d360` | `0x426174` | `0x82c000` | **Community-tested working** |
| **ILCE-5100** | `3.10` | `0x5fd590` | `0x5fd670` | `0x2dd50c` | `0x6bc000` | **Community-tested working** (updater build; probe dumps near-sig on variant 1) |
| **ILCE-5000** | `1.10` | `0x58f7d2` | `0x58f8b2` | `0x2a3294` | `0x64e000` | **Community-tested working** |
| **ILCE-7** | `3.20` | `0x5f0f14` | `0x5f0ff4` | `0x2d82fc` | `0x6c1000` | **Community-tested working** |
| **ILCE-7R** | `3.20` | `0x5e0af2` | `0x5e0bd2` | `0x2d4604` | `0x696000` | Experimental |
| **ILCE-7S** | `3.20` | `0x620f2a` | `0x62100a` | `0x2f6880` | `0x6f8000` | Experimental |
| **ILCE-7M2** | `4.01` | `0x6720aa` | `0x67218a` | `0x329eb4` | `0x747000` | Experimental |
| **ILCE-7RM2** | `4.01` | `0x6e551a` | `0x6e55fa` | `0x381e88` | `0x7df000` | Experimental |
| **ILCE-7SM2** | `3.01` | `0x6ca1a4` | `0x6ca284` | `0x33ce1c` | `0x79f000` | Experimental |
| **DSC-RX100M3** | `2.00` | `0x5eb996` | `0x5eba76` | `0x2e1118` | `0x6eb000` | Experimental |
| **DSC-RX100M4** | `2.00` | `0x6b45a6` | `0x6b4686` | `0x358410` | `0x7e8000` | Experimental |
| **DSC-RX100M5** | `2.00` | `0x70eb5e` | `0x70ec3e` | `0x42671c` | `0x880000` | Experimental |
| **DSC-HX60V** | `2.10` | `0x5a47e6` | `0x5a48c6` | `0x2a51e8` | `0x68a000` | Experimental |
| **DSC-HX60** | `2.10` | `0x5a47e6` | `0x5a48c6` | `0x2a51e8` | `0x68a000` | Experimental |

## 2. Known Remaining Gaps vs. Hardware-Verified `ILCE-6000`

1. **Physical Camera Validation (`Live View` ↔ `Still Capture` ↔ `Cold Boot`):**
   - `ILCE-6000 3.21` is hardware-tested across Live View, 24MP RAW+JPEG still capture, Video, and `BootReceiver` cold boot.
   - The other 14 models need owner verification via `Save a bug report` (`LUT3D CAP original ... buf_ok=1`) + one RAW+JPEG test pair + cold-boot persistence check.
   - **`ILCE-5100 3.10` Variant-1 Note:** Some pre-flashed A5100 cameras run a factory `av-cam` build shifted by `+0x0C` (`bodies.h` row 1). If `LUT3D CAP` reports `UNKNOWN`, `rlisp probe` automatically scans `±64B` read-only and prints `LUT3D CAP_NEAR` so that build can be added as a second row.
2. **Per-Sensor Base Tone Curve (`STILL_TABLE`) & Chroma Companding (`chroma_t2`):**
   - **Linear CFA Matrix is auto-adapted:** `rlisp` captures each camera's live `Creative Style Standard` matrix from `0xF321550C` (`STOCK captured`) before multiplying our Q14 look matrix, automatically compensating for sensor CFA differences.
   - **Non-linear curves:** Built-in 39 tables were fitted against `ILCE-6000`'s `STILL_TABLE` and `chroma_t2`. Newer sensors (`A6300`/`A6500` copper-wiring 24MP, `A7R II` 42MP BSI, `RX100` 1" stacked) may show a mild tone/saturation delta (~0.1–0.3 EV) until per-body curves are measured — owners can already measure their own body's exact `curves.json` from 1 RAW+JPEG pair using **ChromaLUT** and load it in ChromaLUT or the **Online `.cube` → `.RLT` Converter**.
3. **RX100 Factory `Off` Live View Reset:**
   - All ILCE bodies share the A6000's factory 3D LUT, and `HX60` uses an all-zero table, whereas `RX100 III/IV/V` ship a slightly different subtle factory 3D LUT. On `Factory / Off`, `rlisp` zeros SRAM immediately and unhooks `cap_set(0)` so Sony firmware reloads its true stock table on the next capture/mode event.
4. **Physical Button Differences:**
   - Bodies without a top `C1`/`C2` custom key (`ILCE-5000`, `ILCE-5100`, `DSC-HX60`) open Wi-Fi QR Sync via **Hold `MENU` → `Sync recipes`**.
   - Bodies with native Sony Picture Profiles (`A6300`, `A6500`, `A7S`, `A7 II/7R II/7S II`, `RX100 IV/V`) are automatically prompted in-app to turn **Picture Profile = Off** so Sony's PP does not double-stack.

## 3. Safe Testing Checklist for Owners

1. Confirm exact target firmware (`MENU → Setup → Version`), set **Creative Style = Standard**, **Picture Profile = OFF** (if present), **DRO = Off**, **Quality = RAW+JPEG**.
2. Launch Recipe Lab → **Hold `MENU` → `Save a bug report`**, and inspect `RECIPLAB/REPORT.TXT` for `LUT3D CAP original ... buf_ok=1` and the live `MATRIX` line.
3. Apply **Classic Negative** or **Kodak Vision 200T**, shoot a RAW+JPEG pair, confirm Live View matches the saved JPEG, and test switching back to **Factory**.
