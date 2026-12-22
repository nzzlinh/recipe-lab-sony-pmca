#!/usr/bin/env python3
"""Fit Sony A6000 ISP 96-knot 1D gamma + 3x3 Q14 matrix + 5x9x9 companded YCbCr 3D LUT
for Kodak (11 color film stocks) and Canon (3 Picture Styles: Standard, Portrait, Faithful).
Based on Recipe Lab by André Domingues (GPL-3.0).

Reuses the exact Sony A6000 CXD90014 ISP forward model and CIEDE2000 Cholesky LM / companded 3D LUT
optimizer verified on real A6000 FW 3.21 silicon in tools/fit-fuji-isp.py and tools/fit-extended-isp.py.

Usage:
    python3 tools/fit-kodak-canon-isp.py --refs /path/to/refs --preview-dir /path/to/out \
        --sample-jpg /path/to/sample.jpg --out-json /path/to/kodak_canon_14_looks.json
"""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

import numpy as np

# Reuse proven A6000 ISP forward model, HaldCLUT/CUBE loaders, OKLab math, and preview renderer
_TOOLS_DIR = Path(__file__).resolve().parent


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, str(_TOOLS_DIR / filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fit = _load("fit_fuji_isp", "fit-fuji-isp.py")
ext = _load("fit_extended_isp", "fit-extended-isp.py")


# ---------------------------------------------------------------------------
# Helpers for print-paper-capped .cube LUTs, XMP film grades, & Canon Styles
# ---------------------------------------------------------------------------

def normalize_paper_white_lut(lut_bgr: np.ndarray, target_white: float = 0.990, target_black: float = 0.008) -> np.ndarray:
    """Normalize print-paper-emulation 3D LUTs whose white sits at ~0.84..0.88 back to full display range
    while preserving chromatic hue/saturation ratios and subtle film toe."""
    n = lut_bgr.shape[0]
    w_rgb = lut_bgr[n - 1, n - 1, n - 1]
    b_rgb = lut_bgr[0, 0, 0]
    w_y = float(0.2126 * w_rgb[0] + 0.7152 * w_rgb[1] + 0.0722 * w_rgb[2])
    b_y = float(0.2126 * b_rgb[0] + 0.7152 * b_rgb[1] + 0.0722 * b_rgb[2])
    if w_y >= 0.96 and b_y <= 0.03:
        return lut_bgr

    # Lift white smoothly via linear-in-sRGB scale + gentle shadow anchor (keeps hue tint intact!)
    b_shift = max(0.0, b_y - target_black)
    denom = max(w_y - b_shift, 1e-4)
    scale = (target_white - target_black) / denom
    out = (lut_bgr - b_shift) * scale + target_black
    # Neutralize only extreme paper-white cast slightly (preserve subtle warmth up to ~2%)
    w2 = out[n - 1, n - 1, n - 1]
    w2_y = float(0.2126 * w2[0] + 0.7152 * w2[1] + 0.0722 * w2[2])
    if w2_y > 1e-4:
        # 50% white balance normalization at the very top so clouds don't clip one channel early
        wb_corr = 0.5 + 0.5 * (w2_y / np.maximum(w2, 1e-4))
        out = out * wb_corr[None, None, None, :]
    return np.clip(out, 0.0, 1.0)


def make_oklab_graded_eval(
    base_lut_bgr: np.ndarray | None,
    tx: np.ndarray,
    ty: np.ndarray,
    chroma_L: np.ndarray,
    chroma_K: np.ndarray,
    hue_ops: list[tuple[float, float, float, float, float]],
    sh_tint: tuple[float, float] = (0.0, 0.0),
    mid_tint: tuple[float, float] = (0.0, 0.0),
    hi_tint: tuple[float, float] = (0.0, 0.0),
    base_matrix: np.ndarray | None = None,
    rgb_curve_blend: float = 0.50,
):
    """Perceptual OKLab color-science evaluator: optional linear matrix -> Sony STILL base
    -> optional 3D LUT -> OKLab chroma/hue/lum/split-tone -> smooth tone curve.
    hue_ops entries: (center_deg, width_deg, rot_deg, sat_mult, dL_offset).
    """

    def _eval(lin_acr: np.ndarray) -> np.ndarray:
        lin_in = np.maximum(0.0, lin_acr @ base_matrix.T) if base_matrix is not None else lin_acr
        srgb = ext.sony_still_base(lin_in)
        if base_lut_bgr is not None:
            srgb = np.clip(fit.eval_haldclut(base_lut_bgr, srgb), 0.0, 1.0)

        lab = ext.lin_to_oklab(fit.srgb_to_linear(srgb))
        L, a, b = lab[..., 0].copy(), lab[..., 1], lab[..., 2]
        C = np.hypot(a, b)
        H = np.degrees(np.arctan2(b, a)) % 360.0

        c_mult = np.interp(L, chroma_L, chroma_K)
        dH = np.zeros_like(H)
        dL = np.zeros_like(L)
        c_gate = np.clip(C / 0.025, 0.0, 1.0)
        for center, width, rot_deg, k_sat, lum_off in hue_ops:
            diff = ((H - center + 180.0) % 360.0) - 180.0
            w = np.exp(-0.5 * (diff / width) ** 2) * c_gate
            dH += w * rot_deg
            c_mult *= 1.0 + w * (k_sat - 1.0)
            dL += w * lum_off

        H2 = np.radians(H + dH)
        C2 = C * c_mult
        a2 = C2 * np.cos(H2)
        b2 = C2 * np.sin(H2)
        L2 = np.clip(L + dL, 0.0, 1.0)

        # Split toning anchored to neutral at pure black (L=0) & pure white (L=1)
        w_sh = np.clip((0.52 - L2) / 0.34, 0.0, 1.0) * np.clip(L2 / 0.10, 0.0, 1.0)
        w_mid = np.exp(-0.5 * ((L2 - 0.55) / 0.22) ** 2) * np.clip(L2 / 0.12, 0.0, 1.0) * np.clip((1.0 - L2) / 0.10, 0.0, 1.0)
        w_hi = np.clip((L2 - 0.48) / 0.34, 0.0, 1.0) * np.clip((1.0 - L2) / 0.08, 0.0, 1.0)
        a2 += w_sh * sh_tint[0] + w_mid * mid_tint[0] + w_hi * hi_tint[0]
        b2 += w_sh * sh_tint[1] + w_mid * mid_tint[1] + w_hi * hi_tint[1]

        srgb_col = fit.linear_to_srgb(ext.oklab_to_lin(np.stack([L2, a2, b2], axis=-1)))

        if tx is None:
            return np.clip(srgb_col, 0.0, 1.0)

        y_in = 0.2126 * srgb_col[..., 0] + 0.7152 * srgb_col[..., 1] + 0.0722 * srgb_col[..., 2]
        y_out = np.clip(fit.pchip_interp(tx, ty, np.clip(y_in, 0.0, 1.0)), 0.0, 1.0)
        rgb_curve = np.clip(fit.pchip_interp(tx, ty, np.clip(srgb_col, 0.0, 1.0)), 0.0, 1.0)
        ratio = np.where(y_in > 1e-4, y_out / np.maximum(y_in, 1e-4), 1.0)[..., None]
        luma_curve = np.clip(srgb_col * ratio, 0.0, 1.0)
        return np.clip(rgb_curve_blend * rgb_curve + (1.0 - rgb_curve_blend) * luma_curve, 0.0, 1.0)

    return _eval


def make_colorplus_200_eval():
    """Kodak ColorPlus 200 derived from hstockeb Kodak_ColorPlus_200.xmp parameters:
    warm golden-amber midtones/highlights, punchy warm reds/oranges (+10/+12), muted greens (-14),
    crisp contrast (+16) with gentle highlight rolloff."""
    tx = np.array([0.00, 0.08, 0.20, 0.35, 0.50, 0.65, 0.80, 0.92, 1.00])
    ty = np.array([0.006, 0.062, 0.175, 0.352, 0.528, 0.688, 0.828, 0.932, 0.996])
    chroma_L = np.array([0.0, 0.30, 0.55, 0.80, 1.0])
    chroma_K = np.array([1.04, 1.10, 1.10, 1.02, 0.94])
    hue_ops = [
        (28.0, 24.0, +4.0, 1.12, 0.000),    # Red: warm vivid
        (52.0, 22.0, -4.0, 1.14, +0.014),   # Orange: rich warm golden skin
        (95.0, 26.0, -10.0, 1.06, +0.012),  # Yellow: nostalgic warm amber-gold
        (142.0, 32.0, 0.0, 0.86, 0.000),    # Green: muted vintage foliage
        (248.0, 36.0, 0.0, 0.93, -0.016),   # Blue: slightly deeper restrained sky
    ]
    return make_oklab_graded_eval(
        base_lut_bgr=None, tx=tx, ty=ty, chroma_L=chroma_L, chroma_K=chroma_K, hue_ops=hue_ops,
        sh_tint=(0.004, 0.006), mid_tint=(0.004, 0.012), hi_tint=(0.003, 0.014),
    )


def make_vision3_200t_asteroid_eval(v250d_2383_lut: np.ndarray):
    """Kodak Vision 200T (Asteroid City): real Kodak Vision3->2383 print LUT base + Wes Anderson
    warm sandy-yellow pastel midtones, turquoise-teal sky rotation, soft low-contrast highlight rolloff."""
    norm_lut = normalize_paper_white_lut(v250d_2383_lut, target_white=0.985, target_black=0.014)
    tx = np.array([0.00, 0.08, 0.20, 0.35, 0.50, 0.65, 0.80, 0.92, 1.00])
    ty = np.array([0.018, 0.105, 0.245, 0.410, 0.565, 0.700, 0.822, 0.916, 0.982])
    chroma_L = np.array([0.0, 0.30, 0.55, 0.80, 1.0])
    chroma_K = np.array([0.92, 0.94, 0.90, 0.82, 0.72])
    hue_ops = [
        (245.0, 42.0, -28.0, 1.06, +0.025),  # Sky blue -> signature pastel turquoise-teal
        (195.0, 30.0, -10.0, 1.05, +0.015),  # Cyan luminous pastel
        (95.0, 32.0, -6.0, 1.08, +0.018),    # Desert sandy yellow-ochre glow
        (145.0, 32.0, +10.0, 0.84, 0.000),   # Soft sage-pastel foliage
        (30.0, 26.0, +6.0, 0.94, +0.010),    # Soft terracotta/coral pastel reds
    ]
    return make_oklab_graded_eval(
        base_lut_bgr=norm_lut, tx=tx, ty=ty, chroma_L=chroma_L, chroma_K=chroma_K, hue_ops=hue_ops,
        sh_tint=(-0.004, -0.003), mid_tint=(0.001, 0.012), hi_tint=(0.002, 0.011),
    )


def make_canon_style_eval(variant: str):
    """Canon EOS Picture Styles (Standard, Portrait, Faithful) calibrated against Hncs 115-image
    Canon EOS R5/R6/R8/R3/R population (shoulder_start=0.74, w995=239) and Canon EOS color science:
      - Standard: pleasing rosy-warm reds/skin (eliminating early Sony yellow-green skin bias),
        clean azure sky blues, rich greens, crisp balanced S-curve with smooth highlight shoulder.
      - Portrait: luminous rosy-peach skin tones (-7 deg red/orange, +skin L), gentle contrast,
        silky highlight rolloff, slightly restrained foliage & blues.
      - Faithful: colorimetric 5200K daylight neutrality, linear-like gentle contrast, clean neutral
        skin (removing Sony yellow-green bias without rosy exaggeration), subtle saturation restraint.
    """
    if variant == "standard":
        tx = np.array([0.00, 0.08, 0.20, 0.35, 0.50, 0.65, 0.80, 0.92, 1.00])
        ty = np.array([0.009, 0.072, 0.190, 0.358, 0.525, 0.684, 0.822, 0.924, 0.988])
        chroma_L = np.array([0.0, 0.30, 0.55, 0.80, 1.0])
        chroma_K = np.array([1.06, 1.10, 1.09, 1.01, 0.92])
        hue_ops = [
            (25.0, 26.0, -5.0, 1.08, -0.004),   # Canon rich crimson-red (less orange than Sony)
            (54.0, 24.0, -5.5, 1.03, +0.012),   # Canon signature warm-rosy skin (removes yellow-green tint)
            (98.0, 24.0, -4.0, 1.04, +0.006),   # Warm clean golden yellow
            (142.0, 32.0, +4.0, 1.03, -0.004),  # Rich vibrant Canon emerald foliage
            (250.0, 38.0, -4.0, 1.08, -0.008),  # Deep clean Canon EOS sky blue
        ]
        base_m = np.array([
            [1.030, -0.020, -0.010],
            [-0.012, 1.018, -0.006],
            [0.006, -0.016, 1.010],
        ], dtype=np.float64)
        sh_tint, mid_tint, hi_tint = (0.001, 0.000), (0.002, 0.001), (0.001, 0.002)
    elif variant == "portrait":
        tx = np.array([0.00, 0.08, 0.20, 0.35, 0.50, 0.65, 0.80, 0.92, 1.00])
        ty = np.array([0.014, 0.092, 0.222, 0.388, 0.542, 0.686, 0.816, 0.918, 0.985])
        chroma_L = np.array([0.0, 0.30, 0.55, 0.80, 1.0])
        chroma_K = np.array([1.00, 1.02, 0.98, 0.90, 0.82])
        hue_ops = [
            (22.0, 26.0, -6.5, 1.04, +0.008),   # Soft rosy-crimson red
            (50.0, 26.0, -7.5, 1.02, +0.028),   # Luminous rosy-peach Canon Portrait skin!
            (96.0, 26.0, -5.0, 0.96, +0.014),   # Soft warm cream-yellow
            (142.0, 32.0, +5.0, 0.92, 0.000),   # Restrained background foliage so skin pops
            (250.0, 38.0, -3.0, 0.94, +0.004),  # Soft natural background blue
        ]
        base_m = np.array([
            [1.024, -0.018, -0.006],
            [-0.010, 1.012, -0.002],
            [0.010, -0.014, 1.004],
        ], dtype=np.float64)
        sh_tint, mid_tint, hi_tint = (0.002, 0.000), (0.004, 0.001), (0.002, 0.002)
    elif variant == "faithful":
        tx = np.array([0.00, 0.08, 0.20, 0.35, 0.50, 0.65, 0.80, 0.92, 1.00])
        ty = np.array([0.012, 0.086, 0.212, 0.368, 0.512, 0.658, 0.798, 0.912, 0.990])
        chroma_L = np.array([0.0, 0.30, 0.55, 0.80, 1.0])
        chroma_K = np.array([0.94, 0.95, 0.95, 0.92, 0.88])
        hue_ops = [
            (52.0, 24.0, -3.0, 0.98, +0.004),   # Neutral accurate skin (just removes Sony yellow-green bias)
            (142.0, 32.0, +2.0, 0.96, 0.000),   # Natural neutral foliage
            (250.0, 36.0, -1.5, 0.97, 0.000),   # Accurate daylight blue
        ]
        base_m = np.array([
            [1.010, -0.008, -0.002],
            [-0.004, 1.006, -0.002],
            [0.002, -0.006, 1.004],
        ], dtype=np.float64)
        sh_tint, mid_tint, hi_tint = (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)
    else:
        raise ValueError(variant)

    return make_oklab_graded_eval(
        base_lut_bgr=None, tx=tx, ty=ty, chroma_L=chroma_L, chroma_K=chroma_K, hue_ops=hue_ops,
        sh_tint=sh_tint, mid_tint=mid_tint, hi_tint=hi_tint, base_matrix=base_m, rgb_curve_blend=0.45,
    )


def build_specs(refs: Path):
    gold200_lut = normalize_paper_white_lut(ext.load_cube_lut(refs / "kodak/gold-200-premier-v1.cube"))
    v500t_lut = normalize_paper_white_lut(ext.load_cube_lut(refs / "kodak/vision3-500t-supra-v1.cube"))
    v250d_2383 = ext.load_cube_lut(refs / "kodak/vision3-250d-2383-v1.cube")

    return [
        # --- Kodak (11 color film stocks) ---
        dict(
            code="kodak-portra-160", label="Kodak Portra 160", const="KODAK_PORTRA_160",
            recipe_name="Kodak Portra 160", group="Kodak",
            source="Pat David / RawTherapee Kodak Portra 160 2 (144^3 HaldCLUT)",
            eval_fn=ext.make_srgb_lut_eval(ext.load_any_haldclut(refs / "kodak/Kodak Portra 160 2.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="kodak-portra-400", label="Kodak Portra 400", const="KODAK_PORTRA_400",
            recipe_name="Kodak Portra 400", group="Kodak",
            source="Pat David / RawTherapee Kodak Portra 400 2 (144^3 HaldCLUT)",
            eval_fn=ext.make_srgb_lut_eval(ext.load_any_haldclut(refs / "kodak/Kodak Portra 400 2.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="kodak-portra-800", label="Kodak Portra 800", const="KODAK_PORTRA_800",
            recipe_name="Kodak Portra 800", group="Kodak",
            source="Pat David / RawTherapee Kodak Portra 800 2 (144^3 HaldCLUT)",
            eval_fn=ext.make_srgb_lut_eval(ext.load_any_haldclut(refs / "kodak/Kodak Portra 800 2.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="kodak-gold-200", label="Kodak Gold 200", const="KODAK_GOLD_200",
            recipe_name="Kodak Gold 200", group="Kodak",
            source="grmod-origin-luts gold-200-premier-v1 (65^3 CUBE, display-white normalized)",
            eval_fn=ext.make_srgb_lut_eval(gold200_lut),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="kodak-ultramax-400", label="Kodak UltraMax 400", const="KODAK_ULTRAMAX_400",
            recipe_name="Kodak Ultra Max 400", group="Kodak",
            source="t3mujinpack Kodak Ultra Max 400 (144^3 HaldCLUT)",
            eval_fn=ext.make_srgb_lut_eval(ext.load_any_haldclut(refs / "kodak/Kodak Ultra Max 400.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="kodak-colorplus-200", label="Kodak ColorPlus 200", const="KODAK_COLORPLUS_200",
            recipe_name="Kodak Color Plus 200", group="Kodak",
            source="hstockeb Kodak_ColorPlus_200.xmp warm golden negative grade",
            eval_fn=make_colorplus_200_eval(),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="kodak-ektar-100", label="Kodak Ektar 100", const="KODAK_EKTAR_100",
            recipe_name="Kodak Ektar 100", group="Kodak",
            source="Pat David / RawTherapee Kodak Ektar 100 (256^3 HaldCLUT)",
            eval_fn=ext.make_srgb_lut_eval(ext.load_any_haldclut(refs / "kodak/Kodak Ektar 100.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="kodak-ektachrome-e100", label="Kodak Ektachrome", const="KODAK_EKTACHROME",
            recipe_name="Kodak Ektachrome E100", group="Kodak",
            source="Pat David / RawTherapee Kodak E-100 GX Ektachrome 100 (144^3 HaldCLUT)",
            eval_fn=ext.make_srgb_lut_eval(ext.load_any_haldclut(refs / "kodak/Kodak E-100 GX Ektachrome 100.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="kodak-kodachrome-64", label="Kodachrome 64", const="KODAK_KODACHROME_64",
            recipe_name="Kodachrome 64", group="Kodak",
            source="Pat David / RawTherapee Kodak Kodachrome 64 (144^3 HaldCLUT)",
            eval_fn=ext.make_srgb_lut_eval(ext.load_any_haldclut(refs / "kodak/Kodak Kodachrome 64.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="kodak-vision3-500t", label="Kodak Vision3 500T", const="KODAK_VISION3_500T",
            recipe_name="Kodak Vision3 500T (daylight)", group="Kodak",
            source="grmod-origin-luts vision3-500t-supra-v1 (65^3 CUBE, paired with 3200K WB)",
            eval_fn=ext.make_srgb_lut_eval(v500t_lut),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="kodak-vision-200t", label="Kodak Vision 200T", const="KODAK_VISION_200T",
            recipe_name="Kodak Vision 200T (Asteroid City)", group="Kodak",
            source="grmod-origin-luts vision3-250d-2383-v1 + Asteroid City pastel ochre/teal grade",
            eval_fn=make_vision3_200t_asteroid_eval(v250d_2383),
            wb_ab=0, wb_gm=0,
        ),
        # --- Canon (3 Picture Styles) ---
        dict(
            code="canon-standard", label="Canon Standard", const="CANON_STANDARD",
            recipe_name="Canon Standard", group="Canon / Nikon",
            source="Canon EOS R5/R6/R8/R3/R 115-SOOC population + Canon Picture Style Standard colorimetry",
            eval_fn=make_canon_style_eval("standard"),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="canon-portrait", label="Canon Portrait", const="CANON_PORTRAIT",
            recipe_name="Canon Portrait", group="Canon / Nikon",
            source="Canon EOS Picture Style Portrait (rosy-peach skin, soft shoulder, restrained foliage)",
            eval_fn=make_canon_style_eval("portrait"),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="canon-faithful", label="Canon Faithful", const="CANON_FAITHFUL",
            recipe_name="Canon Faithful", group="Canon / Nikon",
            source="Canon EOS Picture Style Faithful (5200K neutral colorimetry, gentle shoulder)",
            eval_fn=make_canon_style_eval("faithful"),
            wb_ab=0, wb_gm=0,
        ),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refs", type=Path, required=True)
    ap.add_argument("--preview-dir", type=Path, default=None)
    ap.add_argument("--sample-jpg", type=Path, default=None)
    ap.add_argument("--out-json", type=Path, default=None)
    ap.add_argument("--emit-java", action="store_true")
    ap.add_argument("--lam-smooth", type=float, default=1.5)
    args = ap.parse_args()

    specs = build_specs(args.refs)
    results = ext.fit_all(specs, lam_smooth=args.lam_smooth)
    if args.preview_dir:
        ext.render_previews(results, args.preview_dir, args.sample_jpg)
    if args.emit_java or args.out_json:
        ext.emit_java_snippets(results, args.out_json)


if __name__ == "__main__":
    main()
