# EXIF Color Profile / Film Look Contract (Recipe Lab++ ↔ ChromaLUT)

This document specifies how **Recipe Lab++ (camera app)** records the active film simulation / custom `.RLT` look for every captured JPEG, and how **ChromaLUT** (and other companion apps) should read it. Note that technical identifiers (`package="com.voxivoid.recipelab"`, protocol `"recipe-lab"`, card folder `RECIPLAB/`, and EXIF prefix `RL:`) remain unchanged for full backwards compatibility.

---

## Architecture: Two-Layer Tagging

Sony cameras do not expose a custom MakerNote API to PMCA apps, and the camera firmware writes each JPEG before Recipe Lab runs again. To guarantee reliable look metadata for **both** Wi-Fi transfers (ChromaLUT) and direct SD-card imports (Lightroom, Apple Photos, Finder, Frame Studio), Recipe Lab uses two cooperating layers:

1. **Layer A — `RECIPLAB/PROFILES.TXT` (authoritative timeline log on SD card):**
   - Already served over camera Wi-Fi at `GET /files/RECIPLAB/PROFILES.TXT`.
   - Upgraded (Format 1 backwards-compatible) with an optional trailing `recipe=<Name>` key.
   - Records **all** looks: hardware 3D LUT / ISP film sims, custom `.RLT` LUTs, **and** Creative Style–only recipes (e.g. `Agfa Vista 200`, `Cinestill 800T`), plus `strength=<10..90>` when below 100%.
   - Written on **Apply (`storeLook`)**, on **`onPause()`**, and at **power-on (`BootReceiver` via `RECIPLAB/ISP/recipe.txt`)**.
2. **Layer B — EXIF IFD0 `ImageDescription` (`0x010E`, fixed 32-byte in-place stamp):**
   - Sony ILCE / NEX / RX cameras pre-allocate a 32-byte ASCII field (31 spaces `0x20` + NUL `0x00`) in IFD0 tag `0x010E` (`ImageDescription`) on every JPEG.
   - Whenever Recipe Lab opens (`openCard()`, after the NEX-5R card-safety handshake) or before starting Wi-Fi Transfer (`openTransfer()`), a background thread (`ExifLook.tagRecentPhotos`) matches newly captured JPEGs under `DCIM/` against `RECIPLAB/PROFILES.TXT` and writes `"RL:<look>"` **in place** inside that existing 32-byte slot.
   - **0-byte file-size change:** TIFF offsets, thumbnails, MakerNotes, JPEG entropy data, and Sony's `AVF_INFO` playback database remain untouched.
   - **Never overwrites non-blank descriptions:** if `0x010E` contains any non-space/non-NUL byte (user caption or an earlier tag), the file is left untouched.
   - **Factory photos stay blank:** shots taken under `FACTORY (ST)` (`gamma=off` with no `recipe=`) or taken before the first `PROFILES.TXT` entry are never stamped.

---

## Layer B Specification: EXIF `ImageDescription` (`0x010E`)

| Property | Value |
|---|---|
| TIFF IFD | IFD0 |
| Tag ID | `0x010E` (`ExifInterface.TAG_IMAGE_DESCRIPTION`) |
| Type | `2` (ASCII) |
| Slot size | Existing Sony slot (32 bytes on ILCE-6000 / α6300 / α6500 / α5000 / α5100 / α7 / RX100) |
| Prefix | `RL:` (literal 3 ASCII bytes) |
| Max payload | 31 printable ASCII chars + NUL padding to slot size (32 bytes) |
| Format (100% strength) | `RL:<Look Name>` — e.g. `RL:Fuji Classic Neg`, `RL:Kodak Portra 400`, `RL:Agfa Vista 200` |
| Format (<100% strength) | `RL:<Look Name> <NN>%` — e.g. `RL:Fuji Classic Neg 80%`, `RL:Kodak 2383 60%` |
| Truncation rule | If `3 + len > slotBytes - 1`, trims `<Look Name>` while preserving any trailing ` NN%` suffix |

### Parsing Rule for Companion Apps

```kotlin
fun parseRecipeLabLook(imageDescription: String?): String? {
    val trimmed = imageDescription?.trim() ?: return null
    if (!trimmed.startsWith("RL:")) return null
    return trimmed.removePrefix("RL:").trim().ifEmpty { null }
}
```

- If `ImageDescription` does **not** start with `"RL:"` (or is blank), treat it as absent/untagged (never display a user's unrelated caption as a film simulation).

---

## Layer A Specification: `RECIPLAB/PROFILES.TXT` (Wi-Fi Fallback & Immediate Transfer)

When a user takes photos and connects to **ChromaLUT** over Wi-Fi *immediately* (while the camera's background EXIF tagger might still be catching up, or for RAW `.ARW` / older shots), ChromaLUT can fetch:

```http
GET /files/RECIPLAB/PROFILES.TXT
```

### Line Format (Format 1, backwards-compatible)

```text
format: 1
2027-01-02 10:00:00  after=100-0010 clip=none avchd=none gamma=fuji-classic-neg color-mode=fuji-classic-neg black-level=0 black-gamma=0 black-gamma-range=middle knee=off knee-slope=0 color-saturation=0 color-phase=0 s-curve=0 strength=80 recipe=Fuji Classic Neg
2027-01-02 10:05:00  after=100-0012 clip=none avchd=none gamma=off
2027-01-02 10:10:00  after=100-0020 clip=none avchd=none gamma=off recipe=Agfa Vista 200
```

### DCF Resolution Rule

1. Extract the photo's DCF pair `(folder, number)` from its camera path (e.g. `DCIM/100MSDCF/DSC00011.JPG` → `(100, 11)`).
2. Scan non-comment timestamped lines in `PROFILES.TXT` in order.
3. A line covers `(folder, number)` iff:
   - `after=none`, **or**
   - `after=FFF-NNNN` parses to `(af, an)` with `(af, an) < (folder, number)` (lexicographic: `af < folder || (af == folder && an < number)`).
4. Take the **last** covering line:
   - Extract `recipe=` if present (everything after `" recipe="` to end-of-line, trimmed — `recipe=` is always the **final** key so spaces are unescaped).
   - Extract `gamma=` and optional `strength=` (default `100`) from the tokens before `" recipe="`.
   - Resolve base label:
     1. Use `recipe=` if non-blank (and not `FACTORY (ST)`).
     2. Otherwise, if `gamma=` is present and `!= "off"`, map the `gamma=` code to a display name (e.g. `fuji-classic-neg` → `Fuji Classic Neg`, `s-log3` → `S-Log3`).
     3. Otherwise, the photo is Factory (`null`).
   - If `strength < 100` (e.g. `80`), append `" ${strength}%"`.

---

## Recommended ChromaLUT Integration (`PhotoTransfer.kt` & `FrameStudio.kt`)

1. **`PhotoTransfer.kt` (Wi-Fi Download):**
   - Fetch `GET /files/RECIPLAB/PROFILES.TXT` once per sync/transfer session (ignore 404 on older Recipe Lab builds).
   - For each downloaded JPEG:
     - First check `ExifInterface.TAG_IMAGE_DESCRIPTION` via `parseRecipeLabLook(...)`.
     - If missing (e.g. camera background tagger had not stamped that file yet), resolve the look from `PROFILES.TXT` using the photo's DCF path (`DCIM/100MSDCF/DSC0xxxx.JPG`) and write `ExifInterface.TAG_IMAGE_DESCRIPTION = "RL:$look"` onto the phone's saved copy before saving to `Gallery` (only when the existing `TAG_IMAGE_DESCRIPTION` is blank!).
2. **`FrameStudio.kt` (Frame Editor & Export):**
   - Add `ExifInterface.TAG_IMAGE_DESCRIPTION` to `KEPT` so exported framed photos preserve the look tag!
   - When reading `PhotoInfo` from an imported JPEG, parse `ExifInterface.TAG_IMAGE_DESCRIPTION` with `parseRecipeLabLook(...)` and auto-populate `PhotoInfo.look` / `FrameOptions.look` (while still letting the user override it manually).
   - Result: whether the user imports a JPEG via ChromaLUT Wi-Fi **or** copies it straight off the SD card / USB cable, Frame Studio automatically shows the exact film recipe (e.g. `Fuji Classic Neg`, `Kodak Portra 400`, `Fuji Classic Neg 80%`)!
