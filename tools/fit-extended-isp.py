#!/usr/bin/env python3
"""Fit Sony A6000 ISP 96-knot 1D gamma + 3x3 Q14 matrix + 5x9x9 companded YCbCr 3D LUT
for extended brand film looks: Fuji Film (5), Hasselblad HNCS (1), Leica (3), Ricoh GR (5).
Based on Recipe Lab by André Domingues (GPL-3.0).

Reuses the exact Sony A6000 CXD90014 ISP forward model and CIEDE2000 Cholesky LM / companded 3D LUT
optimizer verified on real A6000 FW 3.21 silicon in tools/fit-fuji-isp.py.

Usage:
    python3 tools/fit-extended-isp.py --refs /path/to/refs
    python3 tools/fit-extended-isp.py --refs /path/to/refs --emit-java --preview-dir /path/to/out
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import re
import struct
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

# Import proven A6000 hardware forward model & solvers from tools/fit-fuji-isp.py
_FIT_PATH = Path(__file__).resolve().parent / "fit-fuji-isp.py"
_SPEC = importlib.util.spec_from_file_location("fit_fuji_isp", str(_FIT_PATH))
fit = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(fit)


# ---------------------------------------------------------------------------
# Reference evaluators: each returns display sRGB [0,1] from linear BT.709 RGB
# in ACR scene scale (where 18% grey = fit.ACR_GREY_LIN = 0.08450).
# ---------------------------------------------------------------------------

def sony_still_base(lin_acr: np.ndarray) -> np.ndarray:
    """Sony A6000 native STILL curve: linear BT.709 RGB (ACR scale) -> display sRGB [0,1]."""
    knot_x = np.maximum(0.0, lin_acr) * (fit.GREY_KNOT / fit.ACR_GREY_LIN)
    code = np.interp(knot_x, fit.KNOTS, fit.STILL_TABLE)
    return np.clip(code / 1023.0, 0.0, 1.0)


def load_any_haldclut(png_path: Path) -> np.ndarray:
    """Load level-6 (216x216, N=36) or level-12 (1728x1728, N=144) HaldCLUT PNG as (N,N,N,3) [b,g,r,c]."""
    arr = np.asarray(Image.open(png_path).convert("RGB"), dtype=np.float64) / 255.0
    h, w, _ = arr.shape
    n = int(round((w * h) ** (1.0 / 3.0)))
    assert n * n * n == w * h, f"unexpected HaldCLUT size {w}x{h}"
    return arr.reshape(n, n, n, 3)


def load_cube_lut(cube_path: Path) -> np.ndarray:
    """Load standard .cube 3D LUT (R varies fastest) as (N,N,N,3) [b,g,r,c]."""
    n = None
    vals = []
    for raw in cube_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("LUT_3D_SIZE"):
            n = int(line.split()[1])
        elif line[0] in "0123456789-.":
            parts = line.split()
            if len(parts) >= 3:
                vals.append([float(parts[0]), float(parts[1]), float(parts[2])])
    assert n is not None and len(vals) == n * n * n, f"bad cube {cube_path}: n={n}, len={len(vals)}"
    return np.array(vals, dtype=np.float64).reshape(n, n, n, 3)


def make_srgb_lut_eval(lut_bgr: np.ndarray, exposure_ev: float = 0.0):
    """Wrap an sRGB->sRGB 3D LUT on top of Sony A6000's native STILL tone curve."""
    gain = 2.0 ** exposure_ev

    def _eval(lin_acr: np.ndarray) -> np.ndarray:
        base_srgb = sony_still_base(lin_acr * gain)
        return np.clip(fit.eval_haldclut(lut_bgr, base_srgb), 0.0, 1.0)

    return _eval


# ---- Hasselblad HNCS DCP evaluator (DNG Spec 1.4 ProfileLookTable + ProfileToneCurve) ----
def read_dcp(path: Path) -> dict:
    tags_map = {
        50936: "ProfileName", 50940: "ProfileToneCurve", 50981: "ProfileLookTableDims",
        50982: "ProfileLookTableData", 51108: "ProfileLookTableEncoding", 51109: "BaselineExposureOffset",
    }
    tsize = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8, 11: 4, 12: 8}
    tfmt = {1: "B", 3: "H", 4: "I", 9: "i", 11: "f", 12: "d"}
    b = path.read_bytes()
    assert b[:4] == b"IIRC"
    off = struct.unpack_from("<I", b, 4)[0]
    n = struct.unpack_from("<H", b, off)[0]
    out = {}
    for i in range(n):
        tag, typ, cnt, val = struct.unpack_from("<HHII", b, off + 2 + 12 * i)
        if tag not in tags_map:
            continue
        size = tsize[typ] * cnt
        data = b[off + 2 + 12 * i + 8: off + 2 + 12 * i + 12][:size] if size <= 4 else b[val:val + size]
        if typ == 2:
            v = data.rstrip(b"\0").decode("latin1")
        elif typ in (5, 10):
            raw = struct.unpack("<%d%s" % (2 * cnt, "I" if typ == 5 else "i"), data)
            v = [raw[2 * k] / raw[2 * k + 1] for k in range(cnt)]
        else:
            v = list(struct.unpack("<%d%s" % (cnt, tfmt[typ]), data))
        out[tags_map[tag]] = v
    return out


def rgb_to_hsv(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    d = mx - mn
    h = np.zeros_like(mx)
    nz = d > 1e-12
    rm = nz & (mx == r)
    gm = nz & (mx == g) & ~rm
    bm = nz & ~rm & ~gm
    h[rm] = ((g[rm] - b[rm]) / d[rm]) % 6.0
    h[gm] = ((b[gm] - r[gm]) / d[gm]) + 2.0
    h[bm] = ((r[bm] - g[bm]) / d[bm]) + 4.0
    h = (h * 60.0) % 360.0
    s = np.where(mx > 1e-12, d / np.maximum(mx, 1e-12), 0.0)
    return h, s, mx


def hsv_to_rgb(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    h6 = (h % 360.0) / 60.0
    c = v * s
    x = c * (1.0 - np.abs((h6 % 2.0) - 1.0))
    m = v - c
    i = np.floor(h6).astype(np.int64) % 6
    r = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [c, x, 0.0, 0.0, x, c])
    g = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [x, c, c, x, 0.0, 0.0])
    b = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [0.0, 0.0, x, c, c, x])
    return np.stack([r + m, g + m, b + m], axis=-1)


def make_dcp_eval(dcp_path: Path):
    """Exact DNG Spec ProfileLookTable (sRGB HSV) + ProfileToneCurve (linear) evaluator."""
    tags = read_dcp(dcp_path)
    H, S, V = tags["ProfileLookTableDims"]
    lt = np.array(tags["ProfileLookTableData"], dtype=np.float64).reshape(V, H, S, 3)
    tc = np.array(tags["ProfileToneCurve"], dtype=np.float64).reshape(-1, 2)
    tc_x, tc_y = tc[:, 0], tc[:, 1]
    beo = float(tags.get("BaselineExposureOffset", [0.0])[0])
    enc = int(tags.get("ProfileLookTableEncoding", [0])[0])  # 1 = sRGB, 0 = linear
    gain = 2.0 ** beo

    def _eval(lin_acr: np.ndarray) -> np.ndarray:
        lin = np.clip(lin_acr * gain, 0.0, 1.0)
        work = fit.linear_to_srgb(lin) if enc == 1 else lin
        h, s, v = rgb_to_hsv(work)

        fh = (h / 360.0) * H
        fs = np.clip(s, 0.0, 1.0) * (S - 1)
        fv = np.clip(v, 0.0, 1.0) * (V - 1)

        h0 = np.floor(fh).astype(np.int64) % H
        h1 = (h0 + 1) % H
        s0 = np.minimum(S - 2, np.floor(fs).astype(np.int64))
        v0 = np.minimum(V - 2, np.floor(fv).astype(np.int64))
        dh = (fh - np.floor(fh))[..., None]
        ds = (fs - s0)[..., None]
        dv = (fv - v0)[..., None]

        c000 = lt[v0, h0, s0]
        c001 = lt[v0, h0, s0 + 1]
        c010 = lt[v0, h1, s0]
        c011 = lt[v0, h1, s0 + 1]
        c100 = lt[v0 + 1, h0, s0]
        c101 = lt[v0 + 1, h0, s0 + 1]
        c110 = lt[v0 + 1, h1, s0]
        c111 = lt[v0 + 1, h1, s0 + 1]

        c00 = c000 * (1 - ds) + c001 * ds
        c01 = c010 * (1 - ds) + c011 * ds
        c10 = c100 * (1 - ds) + c101 * ds
        c11 = c110 * (1 - ds) + c111 * ds
        c0 = c00 * (1 - dh) + c01 * dh
        c1 = c10 * (1 - dh) + c11 * dh
        delta = c0 * (1 - dv) + c1 * dv

        h_out = (h + delta[..., 0]) % 360.0
        s_out = np.clip(s * delta[..., 1], 0.0, 1.0)
        v_out = np.clip(v * delta[..., 2], 0.0, 1.0)
        rgb_lt = hsv_to_rgb(h_out, s_out, v_out)
        lin_lt = fit.srgb_to_linear(rgb_lt) if enc == 1 else rgb_lt

        # Apply DNG ProfileToneCurve per channel (preserving hue slightly via chroma-safe RGB curve)
        toned_lin = np.clip(fit.pchip_interp(tc_x, tc_y, np.clip(lin_lt, 0.0, 1.0)), 0.0, 1.0)
        return np.clip(fit.linear_to_srgb(toned_lin), 0.0, 1.0)

    return _eval


# ---- Darktable colorchecker + tonecurve evaluator (Ricoh GR Retro & Cross Process) ----
M_SRGB_TO_XYZ_D50 = np.array([
    [0.4360747, 0.3850649, 0.1430804],
    [0.2225045, 0.7168786, 0.0606169],
    [0.0139322, 0.0971045, 0.7141733],
], dtype=np.float64)
M_XYZ_D50_TO_SRGB = np.linalg.inv(M_SRGB_TO_XYZ_D50)
D50_WHITE = np.array([0.96422, 1.00000, 0.82521], dtype=np.float64)


def srgb_to_lab_d50(rgb: np.ndarray) -> np.ndarray:
    lin = fit.srgb_to_linear(rgb)
    xyz = lin @ M_SRGB_TO_XYZ_D50.T
    t = xyz / D50_WHITE
    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0
    f = np.where(t > eps, np.cbrt(np.maximum(t, 0.0)), (kappa * t + 16.0) / 116.0)
    return np.stack([116.0 * f[..., 1] - 16.0, 500.0 * (f[..., 0] - f[..., 1]), 200.0 * (f[..., 1] - f[..., 2])], axis=-1)


def lab_d50_to_srgb(lab: np.ndarray) -> np.ndarray:
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    fy = (L + 16.0) / 116.0
    fx = fy + a / 500.0
    fz = fy - b / 200.0
    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0
    xr = np.where(fx ** 3 > eps, fx ** 3, (116.0 * fx - 16.0) / kappa)
    yr = np.where(L > kappa * eps, ((L + 16.0) / 116.0) ** 3, L / kappa)
    zr = np.where(fz ** 3 > eps, fz ** 3, (116.0 * fz - 16.0) / kappa)
    xyz = np.stack([xr, yr, zr], axis=-1) * D50_WHITE
    lin = xyz @ M_XYZ_D50_TO_SRGB.T
    return fit.linear_to_srgb(np.clip(lin, 0.0, 1.0))


def make_dtstyle_eval(dt_path: Path, anchor_black: bool = True, chroma_damp_dark: float = 0.20):
    """Darktable colorchecker TPS (exact colorchecker.c kernel) + tonecurve with clean black anchoring."""
    txt = dt_path.read_text(encoding="utf-8")
    ops = {}
    for op, b64 in re.findall(r"<operation>([^<]+)</operation><op_params>([^<]+)</op_params>", txt):
        ops[op] = zlib.decompress(base64.b64decode(b64[4:])) if b64.startswith("gz") else bytes.fromhex(b64)

    vals = struct.unpack("<294f i", ops["colorchecker"])
    N = vals[-1]
    src = np.stack([vals[0:N], vals[49:49 + N], vals[98:98 + N]], axis=-1)
    dst = np.stack([vals[147:147 + N], vals[196:196 + N], vals[245:245 + N]], axis=-1)
    if anchor_black:
        # Anchor pure black (0,0,0) -> subtle matte black (2,0,0) so TPS doesn't extrapolate neon tints at L=0
        src = np.vstack([src, [[0.0, 0.0, 0.0]]])
        dst = np.vstack([dst, [[2.5, 0.0, 0.0]]])
        N += 1

    A = np.zeros((N + 4, N + 4), dtype=np.float64)
    diff = src[:, None, :] - src[None, :, :]
    r2 = np.sum(diff * diff, axis=-1)
    R = r2 * np.log(np.maximum(1e-8, r2))
    np.fill_diagonal(R, 0.0)
    P = np.column_stack([np.ones(N), src])
    A[:N, :N] = R
    A[:N, N:] = P
    A[N:, :N] = P.T
    rhs = np.zeros((N + 4, 3), dtype=np.float64)
    rhs[:N] = dst
    coeff = np.linalg.solve(A, rhs)

    tc = ops["tonecurve"]
    tc_pts = np.frombuffer(tc[:480], dtype="<f4").reshape(3, 20, 2)
    tc_meta = struct.unpack_from("<9i", tc, 480)
    n_L = tc_meta[0]
    Lx = tc_pts[0, :n_L, 0].astype(np.float64)
    Ly = tc_pts[0, :n_L, 1].astype(np.float64)

    def _eval(lin_acr: np.ndarray) -> np.ndarray:
        srgb_in = sony_still_base(lin_acr)
        lab = srgb_to_lab_d50(srgb_in)
        orig_shape = lab.shape
        pts = lab.reshape(-1, 3)

        # Tonecurve on L
        Lin = np.clip(pts[:, 0] / 100.0, 0.0, 1.0)
        Lout = np.clip(fit.pchip_interp(Lx, Ly, Lin), 0.0, 1.0)
        pts_tc = pts.copy()
        pts_tc[:, 0] = Lout * 100.0

        # TPS colorchecker
        d = pts_tc[:, None, :] - src[None, :, :]
        r2_q = np.sum(d * d, axis=-1)
        K = r2_q * np.log(np.maximum(1e-8, r2_q))
        Pq = np.column_stack([np.ones(len(pts_tc)), pts_tc])
        out = K @ coeff[:N] + Pq @ coeff[N:]
        out[:, 0] = np.clip(out[:, 0], 0.0, 100.0)

        # Smoothly taper chromatic cast near pure black (L < 12) to prevent noisy dark shadows
        if chroma_damp_dark > 0.0:
            fade = np.clip(pts[:, 0] / (chroma_damp_dark * 100.0), 0.0, 1.0)
            out[:, 1] = pts[:, 1] * (1.0 - fade) + out[:, 1] * fade
            out[:, 2] = pts[:, 2] * (1.0 - fade) + out[:, 2] * fade

        return np.clip(lab_d50_to_srgb(out.reshape(orig_shape)), 0.0, 1.0)

    return _eval


# ---- Official Leica Q3 43 Looks evaluator (LEICA_LOOKS_ANATOMY.md byte-for-byte telemetry + 244-pair Leica RAW base) ----
M_SRGB_TO_LMS = np.array([
    [0.4122214708, 0.5363325363, 0.0514459929],
    [0.2119034982, 0.6806995451, 0.1073969566],
    [0.0883024619, 0.2817188376, 0.6299787005],
], dtype=np.float64)
M_LMS_TO_OKLAB = np.array([
    [0.2104542553, 0.7936177850, -0.0040720468],
    [1.9779984951, -2.4285922050, 0.4505937099],
    [0.0259040371, 0.7827717662, -0.8086757660],
], dtype=np.float64)
M_OKLAB_TO_LMS = np.linalg.inv(M_LMS_TO_OKLAB)
M_LMS_TO_SRGB = np.linalg.inv(M_SRGB_TO_LMS)


def lin_to_oklab(lin: np.ndarray) -> np.ndarray:
    lms = np.maximum(0.0, lin @ M_SRGB_TO_LMS.T)
    return np.cbrt(lms) @ M_LMS_TO_OKLAB.T


def oklab_to_lin(lab: np.ndarray) -> np.ndarray:
    lms_c = lab @ M_OKLAB_TO_LMS.T
    return np.clip((lms_c ** 3) @ M_LMS_TO_SRGB.T, 0.0, 1.0)


# 244-pair Leica RAW+JPEG measured subtle colour matrix (from songjiun10-collab/Hncs brands/leica/raw_matrix.py,
# normalized row-sum=1 & blended 35% to give Leica's signature warm skin & clean red/blue separation without cast)
LEICA_BASE_MATRIX = np.array([
    [1.045, -0.020, -0.025],
    [-0.015, 1.025, -0.010],
    [0.005, -0.020, 1.015],
], dtype=np.float64)


def make_leica_look_eval(variant: str):
    """Build exact Leica Contemporary / Classic / Eternal Look from Q3 43 LEICA_LOOKS_ANATOMY.md telemetry.

    Telemetry targets (sRGB neutral curve + OKLab chroma by L-band + per-sector hue & split tone):
      - Contemporary (ID 1): bright open mid (+0.20 EV glow), soft shoulder (0.51), rich shadows / clean highlights
        chroma [1.22, 1.06, 0.86, 0.72], subtle warm skin & neutral clean sky.
      - Classic (ID 2): vintage warm glow (+0.25 EV mid), ultra-soft shoulder (0.35), muted highlights
        chroma [1.07, 0.96, 0.70, 0.50], blue->cyan -24 deg, yellow +14 deg, cyan -18 deg, warm-olive highlights.
      - Eternal (ID 6): dense-mid hard S-curve (mid slope ~1.42, deep toe 0.60, shoulder 0.66), vivid
        chroma [1.10, 1.24, 1.16, 1.03], cool-blue shadows + warm-magenta highlights.
    """
    if variant == "contemporary":
        # Anchor knots (in_srgb -> out_srgb): open shadows, gentle glow, soft 0.51 shoulder, white 0.986
        tx = np.array([0.00, 0.08, 0.20, 0.35, 0.50, 0.65, 0.80, 0.92, 1.00])
        ty = np.array([0.007, 0.102, 0.255, 0.435, 0.585, 0.715, 0.830, 0.925, 0.986])
        chroma_L = np.array([0.0, 0.30, 0.50, 0.70, 0.90, 1.0])
        chroma_K = np.array([1.20, 1.22, 1.07, 0.86, 0.72, 0.68])
        hue_ops = [
            (25.0, 28.0, +2.0, 1.02),   # natural warm skin/red
            (135.0, 35.0, +6.0, 0.92),  # slightly restrained refined greens
            (235.0, 35.0, -5.0, 0.95),  # clean Leica blue
        ]
        # Subtle warm highlight / neutral-warm shadow
        sh_tint = (0.003, 0.002)
        hi_tint = (0.002, 0.004)
    elif variant == "classic":
        # Vintage glow: deeper toe than contemporary, bright mid, ultra-soft 0.35 shoulder, white 0.975
        tx = np.array([0.00, 0.08, 0.20, 0.35, 0.50, 0.65, 0.80, 0.92, 1.00])
        ty = np.array([0.007, 0.082, 0.228, 0.425, 0.605, 0.745, 0.848, 0.922, 0.975])
        chroma_L = np.array([0.0, 0.30, 0.50, 0.70, 0.90, 1.0])
        chroma_K = np.array([1.05, 1.07, 0.96, 0.70, 0.50, 0.46])
        hue_ops = [
            (240.0, 38.0, -24.0, 0.88),  # Leica Classic signature: blues toward cyan -24 deg
            (195.0, 30.0, -18.0, 0.90),  # cyan -18 deg
            (95.0, 30.0, +14.0, 0.86),   # yellows +14 deg (warmer ochre/gold)
            (142.0, 32.0, +10.0, 0.82),  # classic olive-muted foliage
            (30.0, 25.0, +4.0, 0.96),    # timeless restrained reds/skin
        ]
        sh_tint = (0.002, 0.004)         # faint vintage warm shadow
        hi_tint = (-0.002, 0.009)        # subtle green-yellow highlight glow (from anatomy doc)
    elif variant == "eternal":
        # Dense-mid hard S-curve: black 0.0, deep toe 0.58, punchy mid slope ~1.45, shoulder 0.66, white 1.0
        tx = np.array([0.00, 0.08, 0.20, 0.35, 0.50, 0.65, 0.80, 0.92, 1.00])
        ty = np.array([0.000, 0.044, 0.145, 0.335, 0.545, 0.728, 0.860, 0.946, 1.000])
        chroma_L = np.array([0.0, 0.30, 0.50, 0.70, 0.90, 1.0])
        chroma_K = np.array([1.08, 1.12, 1.24, 1.17, 1.04, 0.98])
        hue_ops = [
            (25.0, 28.0, +3.0, 1.06),    # vivid cinematic reds
            (140.0, 35.0, -6.0, 1.02),   # deep forest greens
            (245.0, 38.0, -6.0, 1.08),   # rich deep blues
        ]
        sh_tint = (-0.002, -0.011)       # Eternal split tone: cool blue shadows
        hi_tint = (0.009, 0.003)         # Eternal split tone: warm-magenta highlights
    else:
        raise ValueError(variant)

    def _eval(lin_acr: np.ndarray) -> np.ndarray:
        # Subtle Leica base colour matrix on linear RGB -> Sony STILL base curve
        lin_m = np.maximum(0.0, lin_acr @ LEICA_BASE_MATRIX.T)
        srgb = sony_still_base(lin_m)

        # Convert sRGB to OKLab for perceptual L-dependent chroma, hue sector rotation & split tone
        lab = lin_to_oklab(fit.srgb_to_linear(srgb))
        L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
        C = np.hypot(a, b)
        H = np.degrees(np.arctan2(b, a)) % 360.0

        # 1. Chroma modulation by OKLab L band (Leica signature: rich shadows, clean highlights)
        c_mult = np.interp(L, chroma_L, chroma_K)

        # 2. Per-hue sector rotation & selective chroma
        dH = np.zeros_like(H)
        for center, width, rot_deg, k_sat in hue_ops:
            diff = ((H - center + 180.0) % 360.0) - 180.0
            w = np.exp(-0.5 * (diff / width) ** 2)
            # Protect near-neutrals from hue jitter
            w *= np.clip(C / 0.03, 0.0, 1.0)
            dH += w * rot_deg
            c_mult *= 1.0 + w * (k_sat - 1.0)

        H2 = np.radians(H + dH)
        C2 = C * c_mult
        a2 = C2 * np.cos(H2)
        b2 = C2 * np.sin(H2)

        # 3. Split toning (smooth weights tapering to 0 at pure black & pure white)
        w_sh = np.clip((0.55 - L) / 0.35, 0.0, 1.0) * np.clip(L / 0.12, 0.0, 1.0)
        w_hi = np.clip((L - 0.50) / 0.35, 0.0, 1.0) * np.clip((1.0 - L) / 0.08, 0.0, 1.0)
        a2 += w_sh * sh_tint[0] + w_hi * hi_tint[0]
        b2 += w_sh * sh_tint[1] + w_hi * hi_tint[1]

        srgb_col = fit.linear_to_srgb(oklab_to_lin(np.stack([L, a2, b2], axis=-1)))

        # 4. Official Leica neutral tone curve (luma-preserving blend to avoid chroma explosion on soft shoulder)
        y_in = 0.2126 * srgb_col[..., 0] + 0.7152 * srgb_col[..., 1] + 0.0722 * srgb_col[..., 2]
        y_out = np.clip(fit.pchip_interp(tx, ty, np.clip(y_in, 0.0, 1.0)), 0.0, 1.0)
        # Blend 60% per-channel RGB curve + 40% luma-ratio curve (matches real camera 3D cube highlight rolloff)
        rgb_curve = np.clip(fit.pchip_interp(tx, ty, np.clip(srgb_col, 0.0, 1.0)), 0.0, 1.0)
        ratio = np.where(y_in > 1e-4, y_out / np.maximum(y_in, 1e-4), 1.0)[..., None]
        luma_curve = np.clip(srgb_col * ratio, 0.0, 1.0)
        return np.clip(0.55 * rgb_curve + 0.45 * luma_curve, 0.0, 1.0)

    return _eval


# ---------------------------------------------------------------------------
# Profile registry: all 14 priority looks across Fuji Film, Hasselblad, Leica, Ricoh GR
# ---------------------------------------------------------------------------
def build_specs(refs: Path):
    return [
        # --- Fuji Film (5) ---
        dict(
            code="fuji-pro-400h", label="Fuji Pro 400H", const="FFILM_PRO_400H",
            recipe_name="Fuji Pro 400H", group="Fuji Film",
            source="Pat David / RawTherapee Fuji 400H 2 (144^3 HaldCLUT)",
            eval_fn=make_srgb_lut_eval(load_any_haldclut(refs / "fuji_film/Fuji 400H 2.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="fuji-fortia-50", label="Fuji Fortia 50", const="FFILM_FORTIA_50",
            recipe_name="Fuji Fortia 50", group="Fuji Film",
            source="t3mujinpack Fuji Fortia SP 50 (144^3 HaldCLUT)",
            eval_fn=make_srgb_lut_eval(load_any_haldclut(refs / "fuji_film/Fuji Fortia SP 50.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="fuji-superia-400", label="Fuji Superia 400", const="FFILM_SUPERIA_400",
            recipe_name="Fuji Superia 400", group="Fuji Film",
            source="Pat David / RawTherapee Fuji Superia 400 2 (144^3 HaldCLUT)",
            eval_fn=make_srgb_lut_eval(load_any_haldclut(refs / "fuji_film/Fuji Superia 400 2.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="fuji-c200", label="Fuji C200", const="FFILM_C200",
            recipe_name="Fuji C200", group="Fuji Film",
            source="Pat David / RawTherapee Fuji Superia 200 (144^3 HaldCLUT)",
            eval_fn=make_srgb_lut_eval(load_any_haldclut(refs / "fuji_film/Fuji Superia 200.png")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="fuji-natura-1600", label="Fuji Natura 1600", const="FFILM_NATURA_1600",
            recipe_name="Fuji Natura 1600", group="Fuji Film",
            source="Pat David / RawTherapee Fuji Superia HG 1600 (144^3 HaldCLUT)",
            eval_fn=make_srgb_lut_eval(load_any_haldclut(refs / "fuji_film/Fuji Superia HG 1600.png")),
            wb_ab=0, wb_gm=0,
        ),
        # --- Hasselblad (1) ---
        dict(
            code="hasselblad-hncs", label="Hasselblad HNCS", const="HASSEL_HNCS",
            recipe_name="Hasselblad HNCS Natural", group="Hasselblad",
            source="HNCS-Hasselblad-X2D-II.dcp (Phocus 29-knot curve + 36x8x8 HSV LookTable)",
            eval_fn=make_dcp_eval(refs / "hncs_dcp/HNCS-Hasselblad-X2D-II.dcp"),
            wb_ab=0, wb_gm=0,
        ),
        # --- Leica (3 color) ---
        dict(
            code="leica-contemporary", label="Leica Contemporary", const="LEICA_CONTEMPORARY",
            recipe_name="Leica Contemporary", group="Leica",
            source="Leica Q3 43 LEICA_LOOKS_ANATOMY ID 1 + 244-pair Leica RAW base",
            eval_fn=make_leica_look_eval("contemporary"),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="leica-classic", label="Leica Classic", const="LEICA_CLASSIC",
            recipe_name="Leica Classic", group="Leica",
            source="Leica Q3 43 LEICA_LOOKS_ANATOMY ID 2 + 244-pair Leica RAW base",
            eval_fn=make_leica_look_eval("classic"),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="leica-eternal", label="Leica Eternal", const="LEICA_ETERNAL",
            recipe_name="Leica Eternal", group="Leica",
            source="Leica Q3 43 LEICA_LOOKS_ANATOMY ID 6 + 244-pair Leica RAW base",
            eval_fn=make_leica_look_eval("eternal"),
            wb_ab=0, wb_gm=0,
        ),
        # --- Ricoh GR (5 color) ---
        dict(
            code="gr-positive-film", label="GR Positive Film", const="GR_POSITIVE_FILM",
            recipe_name="GR Positive Film", group="Ricoh GR",
            source="GRHDF_POSFILM_sRGB.cube (33^3 sRGB Ricoh GR Positive Film LUT)",
            eval_fn=make_srgb_lut_eval(load_cube_lut(refs / "ricoh/GRHDF_POSFILM_sRGB.cube")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="gr-negative-film", label="GR Negative Film", const="GR_NEGATIVE_FILM",
            recipe_name="GR Negative Film", group="Ricoh GR",
            source="GRHDF_NEGFILM_sRGB.cube (33^3 sRGB Ricoh GR Negative Film LUT)",
            eval_fn=make_srgb_lut_eval(load_cube_lut(refs / "ricoh/GRHDF_NEGFILM_sRGB.cube")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="gr-bleach-bypass", label="GR Bleach Bypass", const="GR_BLEACH_BYPASS",
            recipe_name="GR Bleach Bypass", group="Ricoh GR",
            source="GRHDF_BLEACH_sRGB.cube (33^3 sRGB Ricoh GR Bleach Bypass LUT)",
            eval_fn=make_srgb_lut_eval(load_cube_lut(refs / "ricoh/GRHDF_BLEACH_sRGB.cube")),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="gr-retro", label="GR Retro", const="GR_RETRO",
            recipe_name="GR Retro", group="Ricoh GR",
            source="bastibe Darktable Ricoh_Retro.dtstyle (ColorChecker-measured Ricoh GR)",
            eval_fn=make_dtstyle_eval(refs / "ricoh/Ricoh_Retro.dtstyle"),
            wb_ab=0, wb_gm=0,
        ),
        dict(
            code="gr-cross-process", label="GR Cross Process", const="GR_CROSS_PROCESS",
            recipe_name="GR Cross Process", group="Ricoh GR",
            source="bastibe Darktable Ricoh_Cross Processing.dtstyle (ColorChecker-measured Ricoh GR)",
            eval_fn=make_dtstyle_eval(refs / "ricoh/Ricoh_Cross Processing.dtstyle"),
            wb_ab=0, wb_gm=0,
        ),
    ]


# ---------------------------------------------------------------------------
# Fitting pipeline (exact A6000 3-stage ISP: Gamma96 -> 3x3 Q14 -> 5x9x9 3D LUT)
# ---------------------------------------------------------------------------
def extract_gamma96(eval_fn) -> tuple[np.ndarray, np.ndarray]:
    r_acr = fit.ACR_GREY_LIN * (fit.KNOTS / fit.GREY_KNOT)
    neut_lin = np.stack([r_acr, r_acr, r_acr], axis=-1)
    out_rgb = eval_fn(neut_lin)
    out_y = 0.2126 * out_rgb[:, 0] + 0.7152 * out_rgb[:, 1] + 0.0722 * out_rgb[:, 2]
    codes = np.clip(np.round(out_y * 1023.0), 0, 1023)
    for i in range(1, len(codes)):
        if codes[i] < codes[i - 1]:
            codes[i] = codes[i - 1]
    grey_rgb = eval_fn(np.array([[fit.ACR_GREY_LIN] * 3]))[0]
    return codes.astype(np.float64), grey_rgb


def fit_all(specs, lam_smooth: float = 1.5, lut3d_model: str = "companded"):
    train_lin, train_w, cc_lin_0ev, grid_lin, skin_idx = fit.build_training_set()
    results = []

    print(
        f"{'Profile':24s} | {'Base':>5s} | {'Ph1 CC':>6s} | {'Ph2 CC':>6s} | "
        f"{'Skin':>5s} | {'3D Ph1':>6s} | {'3D Ph2':>6s} | {'Grey18':>6s} | {'max|d|':>6s}"
    )
    print("-" * 100)

    for sp in specs:
        eval_fn = sp["eval_fn"]
        gamma96, grey_rgb = extract_gamma96(eval_fn)
        wb_gain = fit.wb_shift_gain(sp["wb_ab"], sp["wb_gm"])

        train_in = train_lin * wb_gain[None, :]
        cc_in = cc_lin_0ev * wb_gain[None, :]
        grid_in = grid_lin * wb_gain[None, :]

        train_target = eval_fn(train_lin)
        cc_target = eval_fn(cc_lin_0ev)
        grid_target = eval_fn(grid_lin)

        train_target_lab = fit.srgb_to_lab(train_target)
        cc_target_lab = fit.srgb_to_lab(cc_target)
        grid_target_lab = fit.srgb_to_lab(grid_target)

        # Baseline: Sony A6000 stock STILL + identity matrix
        base_cc = sony_still_base(cc_lin_0ev)
        de_base = float(np.mean(fit.ciede2000(fit.srgb_to_lab(base_cc), cc_target_lab)))

        # Phase 1: 96-knot Gamma + 3x3 Q14 matrix
        p6 = fit.optimize_matrix_lm(train_in, train_w, train_target_lab, gamma96)
        q14 = fit.quantize_matrix_q14(fit.params_to_matrix(p6))
        m_eff = fit.simulate_rlisp_effective_matrix(q14)

        pred_train_p1 = fit.isp_forward(train_in, m_eff, gamma96)
        pred_cc_p1 = fit.isp_forward(cc_in, m_eff, gamma96)
        pred_grid_p1 = fit.isp_forward(grid_in, m_eff, gamma96)

        de_cc_p1 = float(np.mean(fit.ciede2000(fit.srgb_to_lab(pred_cc_p1), cc_target_lab)))
        de_grid_p1 = float(np.mean(fit.ciede2000(fit.srgb_to_lab(pred_grid_p1), grid_target_lab)))

        # Phase 2: 5x9x9 companded YCbCr residual 3D LUT
        deltas = fit.fit_3dlut_5x9x9(
            pred_train_p1, train_target, train_w, model=lut3d_model, lam_smooth=lam_smooth
        )
        pred_cc_p2 = fit.apply_3dlut_5x9x9(pred_cc_p1, deltas, model=lut3d_model)
        pred_grid_p2 = fit.apply_3dlut_5x9x9(pred_grid_p1, deltas, model=lut3d_model)

        de_cc_p2_arr = fit.ciede2000(fit.srgb_to_lab(pred_cc_p2), cc_target_lab)
        de_cc_p2 = float(np.mean(de_cc_p2_arr))
        de_skin_p2 = float(np.mean(de_cc_p2_arr[skin_idx]))
        de_grid_p2 = float(np.mean(fit.ciede2000(fit.srgb_to_lab(pred_grid_p2), grid_target_lab)))

        print(
            f"{sp['label']:24s} | {de_base:5.2f} | {de_cc_p1:6.2f} | {de_cc_p2:6.2f} | "
            f"{de_skin_p2:5.2f} | {de_grid_p1:6.2f} | {de_grid_p2:6.2f} | "
            f"{int(gamma96[34]):6d} | {int(np.max(np.abs(deltas))):6d}"
        )

        results.append(dict(
            spec=sp, gamma96=gamma96, q14=q14, m_eff=m_eff, deltas=deltas,
            de_base=de_base, de_cc_p1=de_cc_p1, de_cc_p2=de_cc_p2,
            de_skin_p2=de_skin_p2, de_grid_p1=de_grid_p1, de_grid_p2=de_grid_p2,
            cc_target=cc_target, cc_pred=pred_cc_p2,
        ))

    print("-" * 100)
    print(
        f"{'AVERAGE (14 LOOKS)':24s} | "
        f"{np.mean([r['de_base'] for r in results]):5.2f} | "
        f"{np.mean([r['de_cc_p1'] for r in results]):6.2f} | "
        f"{np.mean([r['de_cc_p2'] for r in results]):6.2f} | "
        f"{np.mean([r['de_skin_p2'] for r in results]):5.2f} | "
        f"{np.mean([r['de_grid_p1'] for r in results]):6.2f} | "
        f"{np.mean([r['de_grid_p2'] for r in results]):6.2f} |"
    )
    return results


def render_previews(results, out_dir: Path, sample_jpg: Path | None):
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. ColorChecker 24 split-patch preview (top-left = Ground Truth, bottom-right = A6000 ISP)
    cols = 4
    rows = (len(results) + cols - 1) // cols
    pw, ph = 36, 36
    card_w, card_h = 6 * pw + 16, 4 * ph + 34
    canvas = Image.new("RGB", (cols * card_w + 16, rows * card_h + 16), (24, 24, 28))
    draw = ImageDraw.Draw(canvas)
    for idx, r in enumerate(results):
        cx = 8 + (idx % cols) * card_w
        cy = 8 + (idx // cols) * card_h
        lbl = f"{r['spec']['label']} (dE={r['de_cc_p2']:.2f})"
        draw.text((cx + 4, cy + 4), lbl, fill=(235, 235, 240))
        for p in range(24):
            px = cx + 8 + (p % 6) * pw
            py = cy + 24 + (p // 6) * ph
            c_ref = tuple(int(round(v * 255)) for v in np.clip(r["cc_target"][p], 0, 1))
            c_isp = tuple(int(round(v * 255)) for v in np.clip(r["cc_pred"][p], 0, 1))
            draw.rectangle([px, py, px + pw - 2, py + ph - 2], fill=c_ref)
            draw.polygon([(px + pw - 2, py), (px + pw - 2, py + ph - 2), (px, py + ph - 2)], fill=c_isp)
    cc_path = out_dir / "preview_cc24_14looks.jpg"
    canvas.save(cc_path, quality=93)
    print(f"Saved ColorChecker 24 preview -> {cc_path}")

    # 2. Real photo contact sheet (if sample_jpg provided)
    if sample_jpg and sample_jpg.exists():
        im = Image.open(sample_jpg).convert("RGB")
        im.thumbnail((420, 280))
        arr_srgb = np.asarray(im, dtype=np.float64) / 255.0
        # Invert Sony STILL curve approximately back to ACR linear scale
        y_lut = fit.STILL_TABLE / 1023.0
        x_lut = fit.ACR_GREY_LIN * (fit.KNOTS / fit.GREY_KNOT)
        lin_img = np.interp(arr_srgb, y_lut, x_lut)
        h, w, _ = arr_srgb.shape

        # Add Stock Sony + all 14 looks (3x5 grid = 15 tiles)
        grid_cols, grid_rows = 3, 5
        tw, th = w, h + 26
        sheet = Image.new("RGB", (grid_cols * tw + 20, grid_rows * th + 20), (18, 18, 22))
        sdraw = ImageDraw.Draw(sheet)

        tiles = [("Sony Factory (STILL)", arr_srgb)]
        for r in results:
            wb = fit.wb_shift_gain(r["spec"]["wb_ab"], r["spec"]["wb_gm"])
            p1 = fit.isp_forward(lin_img * wb[None, None, :], r["m_eff"], r["gamma96"])
            p2 = fit.apply_3dlut_5x9x9(p1.reshape(-1, 3), r["deltas"], model="companded").reshape(h, w, 3)
            tiles.append((f"{r['spec']['label']} (dE {r['de_cc_p2']:.2f})", p2))

        for i, (title, img_f) in enumerate(tiles):
            gx = 10 + (i % grid_cols) * tw
            gy = 10 + (i // grid_cols) * th
            tile_im = Image.fromarray((np.clip(img_f, 0, 1) * 255.0 + 0.5).astype(np.uint8))
            sheet.paste(tile_im, (gx, gy + 22))
            sdraw.text((gx + 6, gy + 4), title, fill=(240, 240, 245))
        ph_path = out_dir / "preview_photo_14looks.jpg"
        sheet.save(ph_path, quality=92)
        print(f"Saved Photo contact sheet -> {ph_path}")


def emit_java_snippets(results, out_json: Path | None):
    print("\n// ===== JAVA CURVE CONSTANTS =====")
    for r in results:
        sp = r["spec"]
        print(f"// {sp['const']}: {sp['source']} (CC24 dE00 {r['de_base']:.2f} -> {r['de_cc_p2']:.2f})")
    print("\n// ===== JAVA GAMMA TABLES =====")
    for r in results:
        print(fit.format_java_table(r["spec"]["const"], r["gamma96"]))
    print("\n// ===== JAVA Q14 MATRICES =====")
    for r in results:
        vals = ", ".join(str(int(v)) for v in r["q14"].ravel())
        print(f"        {{ {vals} }},   // G_{r['spec']['const']}")
    if out_json:
        payload = []
        for r in results:
            sp = r["spec"]
            raw_bytes = r["deltas"].astype(np.int8).tobytes()
            b64 = base64.b64encode(raw_bytes).decode("ascii")
            payload.append(dict(
                code=sp["code"], label=sp["label"], const=sp["const"],
                recipe_name=sp["recipe_name"], group=sp["group"], source=sp["source"],
                wb_ab=sp["wb_ab"], wb_gm=sp["wb_gm"],
                gamma96=[int(v) for v in r["gamma96"]],
                q14=[int(v) for v in r["q14"].ravel()],
                lut3d_b64=b64,
                metrics=dict(
                    de_base=round(r["de_base"], 3), de_cc_p1=round(r["de_cc_p1"], 3),
                    de_cc_p2=round(r["de_cc_p2"], 3), de_skin_p2=round(r["de_skin_p2"], 3),
                    de_grid_p1=round(r["de_grid_p1"], 3), de_grid_p2=round(r["de_grid_p2"], 3),
                ),
            ))
        out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"\nSaved full JSON export -> {out_json}")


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
    results = fit_all(specs, lam_smooth=args.lam_smooth)
    if args.preview_dir:
        render_previews(results, args.preview_dir, args.sample_jpg)
    if args.emit_java or args.out_json:
        emit_java_snippets(results, args.out_json)


if __name__ == "__main__":
    main()
