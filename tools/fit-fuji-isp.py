#!/usr/bin/env python3
"""Fit Sony A6000 ISP 96-knot 1D gamma tables and 3x3 Q14 colour matrices to Fujifilm Film Simulation 3D LUTs.
Based on Recipe Lab by André Domingues (GPL-3.0).

Minimizes perceptual CIEDE2000 (Delta E 2000) via exact signed 3D Cholesky-factored CIEDE2000 Levenberg-Marquardt
across a dense 3D gamut grid + multi-exposure ColorChecker 24 patches, using the exact Sony A6000 ISP forward model
implemented in IspProfiles.java and jni/rlisp/rlisp.c:
  1. Optional Sony WB fine-tune (ab, gm) for sims with intentional neutral-axis tint (e.g. Nostalgic Neg A2)
  2. 3x3 colour matrix T (row-sum = 1, quantized to Q14) multiplying linear BT.709 RGB (clamped >= 0)
  3. 96-knot piecewise-linear 1D gamma LUT (10-bit 0..1023, monotone) at IspProfiles.KNOTS with 18% grey at knot 76

Usage:
    python3 tools/fit-fuji-isp.py /path/to/FujifilmCameraProfiles
    python3 tools/fit-fuji-isp.py /path/to/FujifilmCameraProfiles --emit-java
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import re
from pathlib import Path
import numpy as np
from PIL import Image

# Exact Sony A6000 ISP 96 knots (IspProfiles.KNOTS) and 18% grey knot
KNOTS = np.array(
    [2 * i for i in range(1, 33)]
    + list(range(68, 129, 4))
    + list(range(136, 257, 8))
    + list(range(272, 513, 16))
    + list(range(576, 1025, 64))
    + list(range(1152, 1921, 128))
    + [2047],
    dtype=np.float64,
)
assert len(KNOTS) == 96
GREY_KNOT = 76.0

# Sony A6000 Standard creative style stock matrix in Q10 (jni/rlisp/rlisp.c STD_MATRIX)
STD_MATRIX_Q10 = np.array(
    [[1292, -180, -88], [-44, 1340, -272], [-24, -108, 1156]], dtype=np.int64
)

# Sony A6000 stock STILL curve (IspProfiles.STILL_TABLE) for baseline comparison
STILL_TABLE = np.array([
    17, 30, 45, 60, 75, 89, 104, 119, 133, 146, 159, 172, 185, 195, 206, 219, 231, 241, 251, 261, 270, 280, 289, 299,
    311, 321, 331, 340, 349, 359, 368, 379, 395, 411, 429, 446, 460, 473, 484, 496, 508, 520, 530, 541, 551, 561, 571, 581,
    600, 619, 637, 653, 669, 683, 697, 709, 722, 734, 745, 756, 765, 775, 783, 791, 806, 820, 833, 846, 858, 870, 881, 891,
    899, 906, 913, 920, 926, 932, 938, 943, 960, 971, 979, 987, 993, 999, 1005, 1010, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023,
], dtype=np.float64)

# ACR linear input corresponding to Sony 18% grey knot (76.0): aligns Provia curve to Sony STILL_TABLE (RMS 8.9 codes, grey 430 vs 429)
ACR_GREY_LIN = 0.08450

# BabelColor ColorChecker Classic 24 sRGB D65 reference patches (0..255)
COLORCHECKER_24_SRGB = np.array([
    [115, 82, 68],    # 01 Dark Skin
    [194, 150, 130],  # 02 Light Skin
    [98, 122, 157],   # 03 Blue Sky
    [87, 108, 67],    # 04 Foliage
    [133, 128, 177],  # 05 Blue Flower
    [103, 189, 170],  # 06 Bluish Green
    [214, 126, 44],   # 07 Orange
    [80, 91, 166],    # 08 Purplish Blue
    [193, 90, 99],    # 09 Moderate Red
    [94, 60, 108],    # 10 Purple
    [157, 188, 64],   # 11 Yellow Green
    [224, 163, 46],   # 12 Orange Yellow
    [56, 61, 150],    # 13 Blue
    [70, 148, 73],    # 14 Green
    [175, 54, 60],    # 15 Red
    [231, 199, 31],   # 16 Yellow
    [187, 86, 149],   # 17 Magenta
    [8, 133, 161],    # 18 Cyan
    [243, 243, 242],  # 19 White 9.5
    [200, 200, 200],  # 20 Neutral 8
    [160, 160, 160],  # 21 Neutral 6.5
    [122, 122, 121],  # 22 Neutral 5 (~18% grey)
    [85, 85, 85],     # 23 Neutral 3.5
    [52, 52, 52],     # 24 Black 2
], dtype=np.float64) / 255.0

# Fuji film simulations in Recipe Lab order:
# (code, label, const_prefix, png_stem, xml_stem_or_None, wb_ab, wb_gm)
FUJI_SIMS = [
    ("fuji-provia",         "Fuji Provia",         "FUJI_PROVIA",         "provia",         "provia",         0, 0),
    ("fuji-velvia",         "Fuji Velvia",         "FUJI_VELVIA",         "velvia",         "velvia",         0, 0),
    ("fuji-astia",          "Fuji Astia",          "FUJI_ASTIA",          "astia",          "astia",          0, 0),
    ("fuji-classic-chrome", "Fuji Classic Chrome", "FUJI_CLASSIC_CHROME", "classic chrome", "classic chrome", 0, 0),
    ("fuji-classic-neg",    "Fuji Classic Neg",    "FUJI_CLASSIC_NEG",    "classic neg",    None,             0, 0),
    ("fuji-nostalgic-neg",  "Fuji Nostalgic Neg",  "FUJI_NOSTALGIC_NEG",  "nostalgic neg",  None,             2, 0),
    ("fuji-reala-ace",      "Fuji Reala Ace",      "FUJI_REALA_ACE",      "reala ace",      "reala ace",      0, 0),
    ("fuji-pro-neg-std",    "Fuji Pro Neg Std",    "FUJI_PRO_NEG_STD",    "pro neg std",    "pro neg std",    0, 0),
    ("fuji-pro-neg-hi",     "Fuji Pro Neg Hi",     "FUJI_PRO_NEG_HI",     "pro neg hi",     "pro neg hi",     0, 0),
    ("fuji-eterna",         "Fuji Eterna",         "FUJI_ETERNA",         "eterna",         "eterna",         0, 0),
    ("fuji-bleach-bypass",  "Fuji Bleach Bypass",  "FUJI_BLEACH_BYPASS",  "bleach bypass",  None,             0, 0),
]


def srgb_to_linear(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


M_SRGB_TO_XYZ = np.array([
    [0.4124564, 0.3575761, 0.1804375],
    [0.2126729, 0.7151522, 0.0721750],
    [0.0193339, 0.1191920, 0.9503041],
], dtype=np.float64)
D65_WHITE = np.array([0.95047, 1.00000, 1.08883], dtype=np.float64)


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    lin = srgb_to_linear(rgb)
    xyz = lin @ M_SRGB_TO_XYZ.T
    t = xyz / D65_WHITE
    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0
    f = np.where(t > eps, np.cbrt(np.maximum(t, 0.0)), (kappa * t + 16.0) / 116.0)
    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def ciede2000_vec(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """Exact signed 3-vector Cholesky factor of CIEDE2000 (Sharma, Wu, Dalal 2005): ||v||_2 == DE2000."""
    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]

    C1 = np.sqrt(a1 * a1 + b1 * b1)
    C2 = np.sqrt(a2 * a2 + b2 * b2)
    C_bar = 0.5 * (C1 + C2)
    C_bar7 = C_bar ** 7
    G = 0.5 * (1.0 - np.sqrt(C_bar7 / (C_bar7 + 25.0 ** 7)))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = np.sqrt(a1p * a1p + b1 * b1)
    C2p = np.sqrt(a2p * a2p + b2 * b2)

    h1p = np.where(C1p == 0.0, 0.0, np.degrees(np.arctan2(b1, a1p)) % 360.0)
    h2p = np.where(C2p == 0.0, 0.0, np.degrees(np.arctan2(b2, a2p)) % 360.0)

    dLp = L2 - L1
    dCp = C2p - C1p
    dhp_raw = h2p - h1p
    dhp = np.where(
        (C1p * C2p) == 0.0,
        0.0,
        np.where(
            np.abs(dhp_raw) <= 180.0,
            dhp_raw,
            np.where(dhp_raw > 180.0, dhp_raw - 360.0, dhp_raw + 360.0),
        ),
    )
    dHp = 2.0 * np.sqrt(np.maximum(0.0, C1p * C2p)) * np.sin(np.radians(0.5 * dhp))

    Lbp = 0.5 * (L1 + L2)
    Cbp = 0.5 * (C1p + C2p)

    hsum = h1p + h2p
    hdiff = np.abs(h1p - h2p)
    Hbp = np.where(
        (C1p * C2p) == 0.0,
        hsum,
        np.where(
            hdiff <= 180.0,
            0.5 * hsum,
            np.where(hsum < 360.0, 0.5 * (hsum + 360.0), 0.5 * (hsum - 360.0)),
        ),
    )

    T = (
        1.0
        - 0.17 * np.cos(np.radians(Hbp - 30.0))
        + 0.24 * np.cos(np.radians(2.0 * Hbp))
        + 0.32 * np.cos(np.radians(3.0 * Hbp + 6.0))
        - 0.20 * np.cos(np.radians(4.0 * Hbp - 63.0))
    )
    dtheta = 30.0 * np.exp(-(((Hbp - 275.0) / 25.0) ** 2))
    Cbp7 = Cbp ** 7
    RC = 2.0 * np.sqrt(Cbp7 / (Cbp7 + 25.0 ** 7))
    Lbp50 = (Lbp - 50.0) ** 2
    SL = 1.0 + (0.015 * Lbp50) / np.sqrt(20.0 + Lbp50)
    SC = 1.0 + 0.045 * Cbp
    SH = 1.0 + 0.015 * Cbp * T
    RT = -np.sin(np.radians(2.0 * dtheta)) * RC

    tL = dLp / SL
    tC = dCp / SC
    tH = dHp / SH
    c1 = tC + 0.5 * RT * tH
    c2 = np.sqrt(np.maximum(1e-12, 1.0 - 0.25 * RT * RT)) * tH
    return np.stack([tL, c1, c2], axis=-1)


def ciede2000(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    v = ciede2000_vec(lab1, lab2)
    return np.sqrt(np.maximum(0.0, np.sum(v * v, axis=-1)))


def load_haldclut(png_path: Path) -> np.ndarray:
    """Load 216x216 level-6 HaldCLUT PNG as (36, 36, 36, 3) float64 indexed [b, g, r, c]."""
    arr = np.asarray(Image.open(png_path).convert("RGB"), dtype=np.float64) / 255.0
    n = 36
    assert arr.shape == (216, 216, 3), f"unexpected HaldCLUT shape {arr.shape}"
    return arr.reshape(n, n, n, 3)


def eval_haldclut(lut: np.ndarray, srgb_in: np.ndarray) -> np.ndarray:
    """Trilinear interpolation on (N, N, N, 3) HaldCLUT indexed [b, g, r, c]."""
    n = lut.shape[0]
    coords = np.clip(srgb_in, 0.0, 1.0) * (n - 1)
    r, g, b = coords[..., 0], coords[..., 1], coords[..., 2]
    r0 = np.minimum(n - 2, np.floor(r).astype(np.int64))
    g0 = np.minimum(n - 2, np.floor(g).astype(np.int64))
    b0 = np.minimum(n - 2, np.floor(b).astype(np.int64))
    dr = (r - r0)[..., None]
    dg = (g - g0)[..., None]
    db = (b - b0)[..., None]

    c000 = lut[b0, g0, r0]
    c100 = lut[b0, g0, r0 + 1]
    c010 = lut[b0, g0 + 1, r0]
    c110 = lut[b0, g0 + 1, r0 + 1]
    c001 = lut[b0 + 1, g0, r0]
    c101 = lut[b0 + 1, g0, r0 + 1]
    c011 = lut[b0 + 1, g0 + 1, r0]
    c111 = lut[b0 + 1, g0 + 1, r0 + 1]

    c00 = c000 * (1.0 - dr) + c100 * dr
    c10 = c010 * (1.0 - dr) + c110 * dr
    c01 = c001 * (1.0 - dr) + c101 * dr
    c11 = c011 * (1.0 - dr) + c111 * dr
    c0 = c00 * (1.0 - dg) + c10 * dg
    c1 = c01 * (1.0 - dg) + c11 * dg
    return c0 * (1.0 - db) + c1 * db


def load_xml_tonecurve(xml_path: Path) -> tuple[np.ndarray, np.ndarray]:
    txt = xml_path.read_text(encoding="utf-8")
    pts = re.findall(r'h="([^"]+)"\s+v="([^"]+)"', txt)
    h = np.array([float(p[0]) for p in pts], dtype=np.float64)
    v = np.array([float(p[1]) for p in pts], dtype=np.float64)
    return h, v


def pchip_interp(x: np.ndarray, y: np.ndarray, xq: np.ndarray) -> np.ndarray:
    """Fritsch-Carlson monotone piecewise cubic Hermite interpolation (pure NumPy)."""
    h = np.diff(x)
    delta = np.diff(y) / h
    n = len(x)
    d = np.zeros(n, dtype=np.float64)

    for k in range(1, n - 1):
        if delta[k - 1] * delta[k] > 0.0:
            w1 = 2.0 * h[k] + h[k - 1]
            w2 = h[k] + 2.0 * h[k - 1]
            d[k] = (w1 + w2) / (w1 / delta[k - 1] + w2 / delta[k])
        else:
            d[k] = 0.0

    d0 = ((2.0 * h[0] + h[1]) * delta[0] - h[0] * delta[1]) / (h[0] + h[1])
    if np.sign(d0) != np.sign(delta[0]):
        d0 = 0.0
    elif np.sign(delta[0]) != np.sign(delta[1]) and abs(d0) > abs(3.0 * delta[0]):
        d0 = 3.0 * delta[0]
    d[0] = d0

    dn = ((2.0 * h[-1] + h[-2]) * delta[-1] - h[-1] * delta[-2]) / (h[-1] + h[-2])
    if np.sign(dn) != np.sign(delta[-1]):
        dn = 0.0
    elif np.sign(delta[-1]) != np.sign(delta[-2]) and abs(dn) > abs(3.0 * delta[-1]):
        dn = 3.0 * delta[-1]
    d[-1] = dn

    xq_c = np.clip(xq, x[0], x[-1])
    idx = np.clip(np.searchsorted(x, xq_c, side="right") - 1, 0, n - 2)
    t = (xq_c - x[idx]) / h[idx]
    h00 = 2.0 * t**3 - 3.0 * t**2 + 1.0
    h10 = t**3 - 2.0 * t**2 + t
    h01 = -2.0 * t**3 + 3.0 * t**2
    h11 = t**3 - t**2
    return h00 * y[idx] + h10 * h[idx] * d[idx] + h01 * y[idx + 1] + h11 * h[idx] * d[idx + 1]


def extract_neutral_gamma96(lut: np.ndarray, xml_path: Path | None) -> tuple[np.ndarray, np.ndarray]:
    """Extract smooth monotone 96-knot 10-bit gamma table at Sony KNOTS + neutral 18% grey RGB."""
    n = lut.shape[0]
    grid_srgb = np.linspace(0.0, 1.0, n)
    diag_rgb = np.array([lut[i, i, i] for i in range(n)], dtype=np.float64)
    diag_y = 0.2126 * diag_rgb[:, 0] + 0.7152 * diag_rgb[:, 1] + 0.0722 * diag_rgb[:, 2]

    r_acr = ACR_GREY_LIN * (KNOTS / GREY_KNOT)
    if xml_path is not None and xml_path.exists():
        h, v = load_xml_tonecurve(xml_path)
        v_interp = pchip_interp(h, v, np.clip(r_acr, 0.0, 1.0))
        out_srgb = np.where(r_acr >= 1.0, linear_to_srgb(v[-1]), linear_to_srgb(v_interp))
    else:
        in_srgb = linear_to_srgb(np.clip(r_acr, 0.0, 1.0))
        out_srgb = np.where(r_acr >= 1.0, diag_y[-1], pchip_interp(grid_srgb, diag_y, in_srgb))

    codes = np.clip(np.round(out_srgb * 1023.0), 0, 1023)
    for i in range(1, len(codes)):
        if codes[i] < codes[i - 1]:
            codes[i] = codes[i - 1]

    g_srgb = float(linear_to_srgb(np.array([ACR_GREY_LIN]))[0])
    grey_rgb = eval_haldclut(lut, np.array([[g_srgb, g_srgb, g_srgb]]))[0]
    return codes.astype(np.float64), grey_rgb


def wb_shift_gain(ab: int, gm: int) -> np.ndarray:
    """Approximate Sony A6000 WB fine-tune gain in linear BT.709 RGB (luma-normalized)."""
    gain = np.array([1.035 ** ab, 1.025 ** gm, 1.035 ** (-ab)], dtype=np.float64)
    gain /= 0.2126 * gain[0] + 0.7152 * gain[1] + 0.0722 * gain[2]
    return gain


def params_to_matrix(p6: np.ndarray) -> np.ndarray:
    r01, r02, r10, r12, r20, r21 = p6
    return np.array([
        [1.0 - r01 - r02, r01, r02],
        [r10, 1.0 - r10 - r12, r12],
        [r20, r21, 1.0 - r20 - r21],
    ], dtype=np.float64)


def quantize_matrix_q14(m: np.ndarray) -> np.ndarray:
    """Exact IspProfiles.matrixQ14 quantization (rows sum to 16384)."""
    q = np.round(m * 16384.0).astype(np.int64)
    for r in range(3):
        q[r, r] += 16384 - int(q[r].sum())
    return q


def simulate_rlisp_effective_matrix(q14: np.ndarray) -> np.ndarray:
    """Exact rlisp.c Q10 integer matrix multiply + diagonal fixup, expressed back in linear BT.709 RGB space."""
    m = np.zeros((3, 3), dtype=np.int64)
    for r in range(3):
        s = 0
        for c in range(3):
            acc = int(np.sum(q14[r, :] * STD_MATRIX_Q10[:, c]))
            val = (acc + 8192) >> 14 if acc >= 0 else -((-acc + 8192) >> 14)
            m[r, c] = val
            s += val
        m[r, r] += 1024 - s
    std_f = STD_MATRIX_Q10.astype(np.float64) / 1024.0
    m_f = m.astype(np.float64) / 1024.0
    return m_f @ np.linalg.inv(std_f)


def isp_forward(lin_acr: np.ndarray, m3x3: np.ndarray, gamma96: np.ndarray) -> np.ndarray:
    """Exact Sony A6000 ISP forward pass: linear BT.709 RGB (ACR scale) -> sRGB [0,1]."""
    u = np.maximum(0.0, lin_acr @ m3x3.T)
    knot_x = u * (GREY_KNOT / ACR_GREY_LIN)
    code = np.interp(knot_x, KNOTS, gamma96)
    return np.clip(code / 1023.0, 0.0, 1.0)


def build_training_set() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    cc_lin_raw = srgb_to_linear(COLORCHECKER_24_SRGB)
    cc_n5_y = 0.2126 * cc_lin_raw[21, 0] + 0.7152 * cc_lin_raw[21, 1] + 0.0722 * cc_lin_raw[21, 2]
    cc_lin_0ev = cc_lin_raw * (ACR_GREY_LIN / cc_n5_y)

    cc_w_base = np.full(24, 1.5, dtype=np.float64)
    cc_w_base[[0, 1]] = 3.5   # skin tones
    cc_w_base[[2, 3]] = 2.5   # sky blue & foliage
    cc_w_base[18:24] = 2.0    # neutral axis

    cc_list, cc_w_list = [], []
    for ev, ev_w in [(-1.0, 0.7), (0.0, 1.5), (1.0, 0.7)]:
        scaled = cc_lin_0ev * (2.0 ** ev)
        mask = np.max(scaled, axis=1) <= 0.98
        cc_list.append(scaled[mask])
        cc_w_list.append(cc_w_base[mask] * ev_w)

    axis = np.linspace(0.06, 0.92, 9)
    rr, gg, bb = np.meshgrid(axis, axis, axis, indexing="ij")
    grid_srgb = np.stack([rr.ravel(), gg.ravel(), bb.ravel()], axis=-1)
    grid_lin = srgb_to_linear(grid_srgb)
    mx = np.max(grid_srgb, axis=1)
    mn = np.min(grid_srgb, axis=1)
    sat_approx = (mx - mn) / np.maximum(mx, 1e-6)
    grid_w = np.where(sat_approx < 0.75, 0.30, 0.12)

    train_lin = np.vstack(cc_list + [grid_lin])
    train_w = np.concatenate(cc_w_list + [grid_w])
    train_w /= np.mean(train_w)
    return train_lin, train_w, cc_lin_0ev, grid_lin, np.array([0, 1])


def optimize_matrix_lm(
    train_lin: np.ndarray,
    train_w: np.ndarray,
    target_lab: np.ndarray,
    gamma96: np.ndarray,
    max_iter: int = 50,
) -> np.ndarray:
    """Optimize 6 matrix parameters via signed 3D CIEDE2000 Cholesky Levenberg-Marquardt."""
    p = np.zeros(6, dtype=np.float64)
    sw = np.sqrt(train_w)[:, None]
    eps = 1e-4

    def residuals(pv: np.ndarray) -> np.ndarray:
        pred = isp_forward(train_lin, params_to_matrix(pv), gamma96)
        return (sw * ciede2000_vec(srgb_to_lab(pred), target_lab)).ravel()

    r = residuals(p)
    cost = float(np.mean(r * r))
    lam = 1e-2

    for _ in range(max_iter):
        J = np.empty((len(r), 6), dtype=np.float64)
        for j in range(6):
            pj = p.copy()
            pj[j] += eps
            J[:, j] = (residuals(pj) - r) / eps

        JTJ = J.T @ J
        JTr = J.T @ r
        diag = np.maximum(np.diag(JTJ), 1e-6)
        improved = False
        for _ in range(10):
            try:
                step = -np.linalg.solve(JTJ + lam * np.diag(diag), JTr)
            except np.linalg.LinAlgError:
                lam *= 10.0
                continue
            p_new = np.clip(p + step, -0.85, 0.85)
            r_new = residuals(p_new)
            cost_new = float(np.mean(r_new * r_new))
            if cost_new < cost - 1e-10:
                p, r, cost = p_new, r_new, cost_new
                lam = max(lam * 0.3, 1e-7)
                improved = True
                break
            lam *= 5.0
        if not improved or np.linalg.norm(step) < 1e-6:
            break
    return p


def format_java_table(name: str, values: np.ndarray) -> str:
    ints = [int(v) for v in values]
    rows = [", ".join(map(str, ints[i:i + 24])) for i in range(0, 96, 24)]
    body = ",\n".join("        " + r for r in rows)
    return f"    private static final int[] {name}_TABLE = {{\n{body} }};"


def format_java_matrix(name: str, q14: np.ndarray) -> str:
    vals = ", ".join(str(int(v)) for v in q14.ravel())
    return f"    private static final int[] {name}_Q14 = {{ {vals} }};"


# ---- Sony A6000 FW 3.21 hardware 5x9x9 YCbCr 3D LUT (verified from av-cam.bin 0x43bef2ac & 0x43bef5f2) ----
# Natural node index: nat = 81 * y + 9 * cb + cr (y in 0..4, cb/cr in 0..8); hardware SRAM slot = LUT3D_PERM[nat].
LUT3D_PERM = [
    0, 75, 1, 76, 2, 77, 3, 78, 4, 135, 195, 136, 196, 137, 197, 138, 198, 139,
    5, 79, 6, 80, 7, 81, 8, 82, 9, 140, 199, 141, 200, 142, 201, 143, 202, 144,
    10, 83, 11, 84, 12, 85, 13, 86, 14, 145, 203, 146, 204, 147, 205, 148, 206, 149,
    15, 87, 16, 88, 17, 89, 18, 90, 19, 150, 207, 151, 208, 152, 209, 153, 210, 154,
    20, 91, 21, 92, 22, 93, 23, 94, 24, 243, 293, 244, 294, 245, 295, 246, 296, 247,
    333, 373, 334, 374, 335, 375, 336, 376, 337, 248, 297, 249, 298, 250, 299, 251, 300, 252,
    338, 377, 339, 378, 340, 379, 341, 380, 342, 253, 301, 254, 302, 255, 303, 256, 304, 257,
    343, 381, 344, 382, 345, 383, 346, 384, 347, 258, 305, 259, 306, 260, 307, 261, 308, 262,
    348, 385, 349, 386, 350, 387, 351, 388, 352, 263, 309, 264, 310, 265, 311, 266, 312, 267,
    25, 95, 26, 96, 27, 97, 28, 98, 29, 155, 211, 156, 212, 157, 213, 158, 214, 159,
    30, 99, 31, 100, 32, 101, 33, 102, 34, 160, 215, 161, 216, 162, 217, 163, 218, 164,
    35, 103, 36, 104, 37, 105, 38, 106, 39, 165, 219, 166, 220, 167, 221, 168, 222, 169,
    40, 107, 41, 108, 42, 109, 43, 110, 44, 170, 223, 171, 224, 172, 225, 173, 226, 174,
    45, 111, 46, 112, 47, 113, 48, 114, 49, 268, 313, 269, 314, 270, 315, 271, 316, 272,
    353, 389, 354, 390, 355, 391, 356, 392, 357, 273, 317, 274, 318, 275, 319, 276, 320, 277,
    358, 393, 359, 394, 360, 395, 361, 396, 362, 278, 321, 279, 322, 280, 323, 281, 324, 282,
    363, 397, 364, 398, 365, 399, 366, 400, 367, 283, 325, 284, 326, 285, 327, 286, 328, 287,
    368, 401, 369, 402, 370, 403, 371, 404, 372, 288, 329, 289, 330, 290, 331, 291, 332, 292,
    50, 115, 51, 116, 52, 117, 53, 118, 54, 175, 227, 176, 228, 177, 229, 178, 230, 179,
    55, 119, 56, 120, 57, 121, 58, 122, 59, 180, 231, 181, 232, 182, 233, 183, 234, 184,
    60, 123, 61, 124, 62, 125, 63, 126, 64, 185, 235, 186, 236, 187, 237, 188, 238, 189,
    65, 127, 66, 128, 67, 129, 68, 130, 69, 190, 239, 191, 240, 192, 241, 193, 242, 194,
    70, 131, 71, 132, 72, 133, 73, 134, 74,
]

# A6000 FW 3.21 chroma decompanding table (av-cam.bin 0x43bef5f2): companded |u| in [0..128] -> linear 10-bit |C| in [0..512]
A6000_CHROMA_T2 = np.array([
    0, 2, 3, 4, 6, 7, 9, 10, 12, 13, 15, 16, 18, 19, 21, 23, 24, 26, 28, 29, 31, 33, 35, 37,
    39, 41, 43, 44, 47, 49, 51, 53, 55, 57, 59, 61, 64, 66, 68, 71, 73, 76, 78, 81, 83, 86, 88, 91,
    94, 96, 99, 102, 105, 108, 111, 114, 117, 120, 123, 126, 129, 133, 136, 140, 143, 146, 150, 154,
    157, 161, 165, 169, 172, 176, 180, 184, 189, 193, 197, 201, 206, 210, 215, 219, 224, 228, 233, 238,
    243, 248, 253, 258, 263, 269, 274, 280, 285, 291, 297, 302, 308, 314, 320, 326, 333, 339, 346, 352,
    359, 365, 372, 379, 386, 393, 401, 408, 416, 423, 431, 439, 447, 455, 463, 471, 480, 488, 497, 506, 512,
], dtype=np.float64)

YCC_KR, YCC_KB = 0.2126, 0.0722
YCC_KG = 1.0 - YCC_KR - YCC_KB


def rgb_to_hw_ycc(rgb: np.ndarray, model: str = "companded") -> np.ndarray:
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = YCC_KR * r + YCC_KG * g + YCC_KB * b
    cb = (b - y) / (2.0 * (1.0 - YCC_KB))
    cr = (r - y) / (2.0 * (1.0 - YCC_KR))
    if model == "companded":
        u_idx = np.arange(129, dtype=np.float64)
        cb_u = np.sign(cb) * np.interp(np.clip(np.abs(cb) * 1024.0, 0.0, 512.0), A6000_CHROMA_T2, u_idx)
        cr_u = np.sign(cr) * np.interp(np.clip(np.abs(cr) * 1024.0, 0.0, 512.0), A6000_CHROMA_T2, u_idx)
        return np.stack([y * 256.0, cb_u, cr_u], axis=-1)
    return np.stack([y * 256.0, cb * 256.0, cr * 256.0], axis=-1)


def hw_ycc_to_rgb(hycc: np.ndarray, model: str = "companded") -> np.ndarray:
    y = hycc[..., 0] / 256.0
    if model == "companded":
        u_idx = np.arange(129, dtype=np.float64)
        cb = np.sign(hycc[..., 1]) * np.interp(np.clip(np.abs(hycc[..., 1]), 0.0, 128.0), u_idx, A6000_CHROMA_T2) / 1024.0
        cr = np.sign(hycc[..., 2]) * np.interp(np.clip(np.abs(hycc[..., 2]), 0.0, 128.0), u_idx, A6000_CHROMA_T2) / 1024.0
    else:
        cb = hycc[..., 1] / 256.0
        cr = hycc[..., 2] / 256.0
    r = y + 2.0 * (1.0 - YCC_KR) * cr
    b = y + 2.0 * (1.0 - YCC_KB) * cb
    g = (y - YCC_KR * r - YCC_KB * b) / YCC_KG
    return np.clip(np.stack([r, g, b], axis=-1), 0.0, 1.0)


def trilinear_basis_5x9x9(hycc: np.ndarray) -> np.ndarray:
    n = hycc.shape[0]
    fy = np.clip(hycc[:, 0] / 64.0, 0.0, 4.0)
    fcb = np.clip((hycc[:, 1] + 128.0) / 32.0, 0.0, 8.0)
    fcr = np.clip((hycc[:, 2] + 128.0) / 32.0, 0.0, 8.0)
    iy0 = np.minimum(np.floor(fy).astype(np.int64), 3)
    icb0 = np.minimum(np.floor(fcb).astype(np.int64), 7)
    icr0 = np.minimum(np.floor(fcr).astype(np.int64), 7)
    ty, tcb, tcr = fy - iy0, fcb - icb0, fcr - icr0
    w = np.zeros((n, 405), dtype=np.float64)
    rows = np.arange(n)
    for dy in (0, 1):
        wy = ty if dy else (1.0 - ty)
        for dcb in (0, 1):
            wcb = tcb if dcb else (1.0 - tcb)
            for dcr in (0, 1):
                wcr = tcr if dcr else (1.0 - tcr)
                idx = 81 * (iy0 + dy) + 9 * (icb0 + dcb) + (icr0 + dcr)
                w[rows, idx] += wy * wcb * wcr
    return w


def build_smoothness_5x9x9() -> np.ndarray:
    rows = []
    for y in range(5):
        for cb in range(9):
            for cr in range(9):
                i = 81 * y + 9 * cb + cr
                if y + 1 < 5:
                    r = np.zeros(405); r[i] = -1.0; r[i + 81] = 1.0; rows.append(r)
                if cb + 1 < 9:
                    r = np.zeros(405); r[i] = -1.0; r[i + 9] = 1.0; rows.append(r)
                if cr + 1 < 9:
                    r = np.zeros(405); r[i] = -1.0; r[i + 1] = 1.0; rows.append(r)
    mat = np.array(rows, dtype=np.float64)
    return mat.T @ mat


_SMOOTH_5X9X9 = build_smoothness_5x9x9()


def fit_3dlut_5x9x9(
    src_rgb: np.ndarray,
    tgt_rgb: np.ndarray,
    weights: np.ndarray,
    model: str = "companded",
    lam_smooth: float = 1.5,
    lam_l2: float = 0.02,
) -> np.ndarray:
    """Fit signed 7-bit [-64, +63] residual 5x9x9 YCbCr 3D LUT (shape 405x3, natural order)."""
    src_ycc = rgb_to_hw_ycc(src_rgb, model)
    tgt_ycc = rgb_to_hw_ycc(tgt_rgb, model)
    diff = tgt_ycc - src_ycc
    if model == "companded":
        diff[:, 1] /= 0.75
        diff[:, 2] /= 0.75
    w = trilinear_basis_5x9x9(src_ycc)
    sw = np.sqrt(weights)[:, None]
    ww = w * sw
    a_base = ww.T @ ww + lam_smooth * _SMOOTH_5X9X9 + lam_l2 * np.eye(405)
    delta = np.zeros((405, 3), dtype=np.float64)
    for ch in range(3):
        a_ch = a_base.copy()
        b_ch = ww.T @ (diff[:, ch] * sw[:, 0])
        if ch > 0:
            # Keep pure black (0,4,4) and pure white (4,4,4) chroma anchored at neutral
            for anc in (81 * 0 + 9 * 4 + 4, 81 * 4 + 9 * 4 + 4):
                a_ch[anc, anc] += 50.0
        delta[:, ch] = np.linalg.solve(a_ch, b_ch)
    return np.clip(np.rint(delta), -64, 63).astype(np.int8)


def apply_3dlut_5x9x9(src_rgb: np.ndarray, delta_i8: np.ndarray, model: str = "companded") -> np.ndarray:
    src_ycc = rgb_to_hw_ycc(src_rgb, model)
    d = trilinear_basis_5x9x9(src_ycc) @ delta_i8.astype(np.float64)
    if model == "companded":
        d[:, 1] *= 0.75
        d[:, 2] *= 0.75
    return hw_ycc_to_rgb(src_ycc + d, model)


def emit_isp_lut3d_java(lut_tables: list[tuple[str, np.ndarray]], model: str) -> str:
    lines = [
        "package com.voxivoid.recipelab;",
        "",
        "/**",
        " * Hardware 5x9x9 YCbCr residual 3D LUTs for Fujifilm film simulations on CXD90014 (Sony A6000 FW 3.21).",
        " *",
        f" * Generated by tools/fit-fuji-isp.py (--lut3d-model {model}). Each table stores 405 nodes x 3 signed 7-bit",
        " * deltas (dY, dCb, dCr in [-64, +63]) in natural order (81*y + 9*cb + cr), scattered to the ISP's 8 parity-",
        " * interleaved SRAM banks (0xF3217000..0xF3217880) through PERM (verified from A6000 FW 3.21 av-cam.bin 0x43bef2ac).",
        " *",
        " * Camera-free (no android.* imports) so tools/test.sh runs on plain JDK and Android 2.3.7 (SDK 10).",
        " */",
        "final class IspLut3D {",
        "    private IspLut3D() {}",
        "",
        "    static final int NODES = 405;",
        "",
        "    /** natural node index (81*y + 9*cb + cr) -> hardware 8-bank SRAM slot (0..404) */",
        "    static final int[] PERM = {",
    ]
    for i in range(0, 405, 18):
        chunk = ", ".join(str(v) for v in LUT3D_PERM[i : i + 18])
        lines.append(f"        {chunk},")
    lines.append("    };")
    lines.append("")

    # Encode each 1215-byte table as pure ASCII Base64 (1620 chars) to keep <clinit> tiny (<1 KB bytecode)
    lines.append("    private static final String[] BY_FUJI_B64 = {")
    for const_name, delta in lut_tables:
        raw = delta.astype(np.int8).reshape(-1).tobytes()
        assert len(raw) == 405 * 3
        b64 = base64.b64encode(raw).decode("ascii")
        lines.append(f"        // {const_name}")
        chunks = [f'"{b64[i : i + 108]}"' for i in range(0, len(b64), 108)]
        lines.append("        " + "\n        + ".join(chunks) + ",")
    lines.append("    };")
    lines.append("")
    lines.append("    /** signed 7-bit natural-order (dY, dCb, dCr) table for a gamut, or null when the gamut uses no 3D LUT */")
    lines.append("    static byte[] deltas(int gamut) {")
    lines.append("        int i = gamut - IspProfiles.G_FUJI_PROVIA;")
    lines.append("        return i >= 0 && i < BY_FUJI_B64.length ? decodeB64(BY_FUJI_B64[i]) : null;")
    lines.append("    }")
    lines.append("")
    lines.append("    /** pack 405x3 natural-order deltas into 405 hardware 32-bit words in 8-bank SRAM order */")
    lines.append("    static int[] packHardwareWords(byte[] deltas) {")
    lines.append("        if (deltas == null || deltas.length != NODES * 3) throw new IllegalArgumentException(\"bad 3D LUT size\");")
    lines.append("        int[] words = new int[NODES];")
    lines.append("        for (int nat = 0; nat < NODES; nat++) {")
    lines.append("            int dy = deltas[nat * 3] & 0x7F;")
    lines.append("            int dcb = deltas[nat * 3 + 1] & 0x7F;")
    lines.append("            int dcr = deltas[nat * 3 + 2] & 0x7F;")
    lines.append("            words[PERM[nat]] = (dy << 16) | (dcb << 8) | dcr;")
    lines.append("        }")
    lines.append("        return words;")
    lines.append("    }")
    lines.append("")
    lines.append("    private static byte[] decodeB64(String s) {")
    lines.append("        byte[] out = new byte[(s.length() / 4) * 3];")
    lines.append("        int o = 0;")
    lines.append("        for (int i = 0; i < s.length(); i += 4) {")
    lines.append("            int v = (b64Val(s.charAt(i)) << 18) | (b64Val(s.charAt(i + 1)) << 12)")
    lines.append("                    | (b64Val(s.charAt(i + 2)) << 6) | b64Val(s.charAt(i + 3));")
    lines.append("            out[o++] = (byte) (v >> 16); out[o++] = (byte) (v >> 8); out[o++] = (byte) v;")
    lines.append("        }")
    lines.append("        return out;")
    lines.append("    }")
    lines.append("")
    lines.append("    private static int b64Val(char c) {")
    lines.append("        if (c >= 'A' && c <= 'Z') return c - 'A';")
    lines.append("        if (c >= 'a' && c <= 'z') return c - 'a' + 26;")
    lines.append("        if (c >= '0' && c <= '9') return c - '0' + 52;")
    lines.append("        return c == '+' ? 62 : 63;")
    lines.append("    }")
    lines.append("}")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("lut_repo", type=Path, help="Path to cloned abpy/FujifilmCameraProfiles repo")
    ap.add_argument("--emit-java", action="store_true", help="Print Java tables for IspProfiles.java")
    ap.add_argument("--emit-lut3d-java", type=Path, default=None, help="Write IspLut3D.java with fitted 5x9x9 3D LUTs")
    ap.add_argument("--lut3d-model", choices=["companded", "linear"], default="companded", help="Hardware chroma model for 5x9x9 3D LUT")
    ap.add_argument("--json-out", type=Path, default=None, help="Optional JSON report path")
    args = ap.parse_args()

    png_dir = args.lut_repo / "png lut"
    xml_dir = args.lut_repo / "xml tables"

    train_lin, train_w, cc0_lin, dense_lin, skin_idx = build_training_set()
    train_srgb = linear_to_srgb(train_lin)
    cc0_srgb = linear_to_srgb(cc0_lin)
    dense_srgb = linear_to_srgb(dense_lin)

    # Dense interior 15^3 RGB cube + multi-EV ColorChecker 24 for smooth, artifact-free 5x9x9 3D LUT fitting
    g15 = np.linspace(0.02, 0.98, 15)
    rr, gg, bb = np.meshgrid(g15, g15, g15, indexing="ij")
    cube15_lin = srgb_to_linear(np.stack([rr.ravel(), gg.ravel(), bb.ravel()], axis=-1))
    cc_3ev_lin = np.concatenate([cc0_lin * 0.5, cc0_lin, np.clip(cc0_lin * 1.5, 0.0, 1.0)], axis=0)
    lut_fit_lin = np.concatenate([cube15_lin, cc_3ev_lin], axis=0)
    lut_fit_srgb = linear_to_srgb(lut_fit_lin)
    lut_fit_w = np.concatenate([np.ones(len(cube15_lin)), np.full(len(cc_3ev_lin), 12.0)])

    print(f"Training set: {len(train_lin)} samples (ColorChecker multi-EV + {len(dense_lin)} 3D gamut points)")
    print(f"3D LUT set  : {len(lut_fit_lin)} samples (15^3 interior cube + 3-EV CC24, model={args.lut3d_model})")
    print(f"Sony A6000 anchor: 18% grey knot 76 -> ACR linear {ACR_GREY_LIN:.5f}\n")
    hdr = (
        f"{'Simulation':20s} | {'WB':>5s} | {'Stock':>6s} | {'Ph1 CC':>6s} | "
        f"{'Ph2 CC':>6s} | {'Ph2 Sk':>6s} | {'Ph1 Dn':>6s} | {'Ph2 Dn':>6s} | {'Max|d|':>6s}"
    )
    print(hdr)
    print("-" * len(hdr))

    results = []
    java_curves = []
    java_matrices = []
    java_lut3ds = []

    for code, label, const_name, png_stem, xml_stem, wb_ab, wb_gm in FUJI_SIMS:
        lut = load_haldclut(png_dir / f"{png_stem}_sRGB.png")
        xml_path = (xml_dir / f"{xml_stem}.txt") if xml_stem else None

        gamma96, grey_rgb = extract_neutral_gamma96(lut, xml_path)
        gain = wb_shift_gain(wb_ab, wb_gm)

        tgt_train_lab = srgb_to_lab(eval_haldclut(lut, train_srgb))
        tgt_cc0 = eval_haldclut(lut, cc0_srgb)
        tgt_dense = eval_haldclut(lut, dense_srgb)
        tgt_cc0_lab = srgb_to_lab(tgt_cc0)
        tgt_dense_lab = srgb_to_lab(tgt_dense)

        stock_cc_de = float(np.mean(ciede2000(srgb_to_lab(isp_forward(cc0_lin, np.eye(3), STILL_TABLE)), tgt_cc0_lab)))
        gam_cc_de = float(np.mean(ciede2000(srgb_to_lab(isp_forward(cc0_lin, np.eye(3), gamma96)), tgt_cc0_lab)))

        p_opt = optimize_matrix_lm(train_lin * gain, train_w, tgt_train_lab, gamma96)
        m_opt = params_to_matrix(p_opt)
        q14 = quantize_matrix_q14(m_opt)
        m_hw = simulate_rlisp_effective_matrix(q14)

        ph1_cc = isp_forward(cc0_lin * gain, m_hw, gamma96)
        ph1_dense = isp_forward(dense_lin * gain, m_hw, gamma96)
        hw_cc_de_arr = ciede2000(srgb_to_lab(ph1_cc), tgt_cc0_lab)
        hw_dense_de_arr = ciede2000(srgb_to_lab(ph1_dense), tgt_dense_lab)

        # Fit 5x9x9 YCbCr residual 3D LUT on top of Phase 1 (Gamma + 3x3 Matrix)
        ph1_lut_fit = isp_forward(lut_fit_lin * gain, m_hw, gamma96)
        tgt_lut_fit = eval_haldclut(lut, lut_fit_srgb)
        delta_5x9x9 = fit_3dlut_5x9x9(ph1_lut_fit, tgt_lut_fit, lut_fit_w, model=args.lut3d_model, lam_smooth=1.5, lam_l2=0.02)

        ph2_cc = apply_3dlut_5x9x9(ph1_cc, delta_5x9x9, model=args.lut3d_model)
        ph2_dense = apply_3dlut_5x9x9(ph1_dense, delta_5x9x9, model=args.lut3d_model)
        ph2_cc_de_arr = ciede2000(srgb_to_lab(ph2_cc), tgt_cc0_lab)
        ph2_dense_de_arr = ciede2000(srgb_to_lab(ph2_dense), tgt_dense_lab)

        cc_mean = float(np.mean(hw_cc_de_arr))
        skin_mean = float(np.mean(hw_cc_de_arr[skin_idx]))
        dense_mean = float(np.mean(hw_dense_de_arr))
        cc_p95 = float(np.percentile(hw_cc_de_arr, 95))
        ph2_cc_mean = float(np.mean(ph2_cc_de_arr))
        ph2_skin_mean = float(np.mean(ph2_cc_de_arr[skin_idx]))
        ph2_dense_mean = float(np.mean(ph2_dense_de_arr))
        max_d = int(np.max(np.abs(delta_5x9x9)))
        wb_str = f"A{wb_ab}" if wb_ab > 0 else (f"B{-wb_ab}" if wb_ab < 0 else "0")

        print(
            f"{label:20s} | {wb_str:>5s} | {stock_cc_de:6.2f} | {cc_mean:6.2f} | "
            f"{ph2_cc_mean:6.2f} | {ph2_skin_mean:6.2f} | {dense_mean:6.2f} | {ph2_dense_mean:6.2f} | {max_d:6d}"
        )

        results.append({
            "code": code,
            "label": label,
            "const": const_name,
            "wb_ab": wb_ab,
            "wb_gm": wb_gm,
            "gamma96": [int(v) for v in gamma96],
            "matrix_q14": [int(v) for v in q14.ravel()],
            "metrics_de00": {
                "sony_stock_cc24": round(stock_cc_de, 3),
                "gamma_only_cc24": round(gam_cc_de, 3),
                "hw_fitted_cc24": round(cc_mean, 3),
                "hw_fitted_skin": round(skin_mean, 3),
                "hw_fitted_dense": round(dense_mean, 3),
                "hw_fitted_cc24_p95": round(cc_p95, 3),
                "lut3d_cc24": round(ph2_cc_mean, 3),
                "lut3d_skin": round(ph2_skin_mean, 3),
                "lut3d_dense": round(ph2_dense_mean, 3),
                "lut3d_max_abs": max_d,
            },
            "grey_rgb": [round(float(c), 4) for c in grey_rgb],
        })
        java_curves.append(format_java_table(const_name, gamma96))
        java_matrices.append(format_java_matrix(const_name, q14))
        java_lut3ds.append((const_name, delta_5x9x9))

    print("\nSummary averages across all 11 Fujifilm simulations (ColorChecker 24 Delta E 2000):")
    print(f"  Sony Stock Standard    : {np.mean([r['metrics_de00']['sony_stock_cc24'] for r in results]):.2f}")
    print(f"  Fuji Gamma Only        : {np.mean([r['metrics_de00']['gamma_only_cc24'] for r in results]):.2f}")
    print(
        f"  Gamma + 3x3 Matrix     : {np.mean([r['metrics_de00']['hw_fitted_cc24'] for r in results]):.2f}  "
        f"(Skin avg: {np.mean([r['metrics_de00']['hw_fitted_skin'] for r in results]):.2f}, "
        f"Dense 3D gamut avg: {np.mean([r['metrics_de00']['hw_fitted_dense'] for r in results]):.2f})"
    )
    print(
        f"  + 5x9x9 YCbCr 3D LUT   : {np.mean([r['metrics_de00']['lut3d_cc24'] for r in results]):.2f}  "
        f"(Skin avg: {np.mean([r['metrics_de00']['lut3d_skin'] for r in results]):.2f}, "
        f"Dense 3D gamut avg: {np.mean([r['metrics_de00']['lut3d_dense'] for r in results]):.2f})"
    )

    if args.json_out:
        args.json_out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(f"\nWrote JSON report: {args.json_out}")

    if args.emit_lut3d_java:
        args.emit_lut3d_java.write_text(emit_isp_lut3d_java(java_lut3ds, args.lut3d_model), encoding="utf-8")
        print(f"Wrote Java 3D LUT tables: {args.emit_lut3d_java}")

    if args.emit_java:
        print("\n// ---- Fitted Fujifilm 96-knot gamma tables ----")
        for s in java_curves:
            print(s)
        print("\n// ---- Fitted Fujifilm 3x3 colour matrices (Q14, row-major, rows sum to 16384) ----")
        for s in java_matrices:
            print(s)


if __name__ == "__main__":
    main()
