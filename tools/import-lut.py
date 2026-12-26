#!/usr/bin/env python3
"""Convert any 3D .cube LUT or HaldCLUT .png into a Sony A6000 3-stage ISP .RLT file (1,528 bytes, CRC32 checked)
for Recipe Lab's SD-card LUT loader (/LUTS/*.RLT), and optionally upload it directly to the camera over Wi-Fi.

Based on Recipe Lab by André Domingues (GPL-3.0).

Examples:
    # 1) Convert a creative .cube LUT to standalone slot lut-01 and copy to SD card /LUTS/
    python3 tools/import-lut.py Kodak2383.cube -o KODAK238.RLT --slot 1 --name "Kodak 2383"

    # 2) Convert a .cube or HaldCLUT .png to override a built-in look (e.g. fuji-classic-neg)
    python3 tools/import-lut.py classic_neg_sRGB.png --input-space srgb-lin --override fuji-classic-neg -o CLNEG.RLT

    # 3) Push directly over Wi-Fi to the A6000 (while Transfer to phone is open on the camera)
    python3 tools/import-lut.py Kodak2383.cube --slot 1 --name "Kodak 2383" --push 192.168.122.1:8080

Set RECIPELAB_SONY_CURVES=/path/to/curves.json (private camera measurements) for exact A6000 gamma/chroma companding.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import struct
import sys
import urllib.error
import urllib.request
import zlib
from pathlib import Path
import numpy as np
from PIL import Image

TOOLS_DIR = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("fit_fuji", str(TOOLS_DIR / "fit-fuji-isp.py"))
ff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ff)

RLLT_MAGIC = b"RLLT"
RLLT_VERSION = 1
F_GAMMA, F_MATRIX, F_LUT3D = 1, 2, 4
RLLT_SIZE = 1528


def parse_cube(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, str]:
    """Parse an Adobe/Resolve 3D .cube file into (lut[B,G,R,3], dom_min[3], dom_max[3], title)."""
    size = None
    dom_min = np.array([0.0, 0.0, 0.0], dtype=np.float64)
    dom_max = np.array([1.0, 1.0, 1.0], dtype=np.float64)
    title = path.stem
    rows: list[list[float]] = []

    with path.open("r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            up = line.upper()
            if up.startswith("TITLE"):
                m = re.search(r'"([^"]+)"', line)
                if m:
                    title = m.group(1).strip()
            elif up.startswith("LUT_3D_SIZE"):
                size = int(line.split()[1])
            elif up.startswith("LUT_1D_SIZE"):
                raise ValueError("1D or combined 1D+3D shaper .cube LUTs are not supported yet; export a pure 3D .cube LUT")
            elif up.startswith("LUT_3D_INPUT_RANGE"):
                vals = [float(x) for x in line.split()[1:3]]
                if len(vals) == 2:
                    dom_min = np.full(3, vals[0], dtype=np.float64)
                    dom_max = np.full(3, vals[1], dtype=np.float64)
            elif up.startswith("DOMAIN_MIN"):
                dom_min = np.array([float(x) for x in line.split()[1:4]], dtype=np.float64)
            elif up.startswith("DOMAIN_MAX"):
                dom_max = np.array([float(x) for x in line.split()[1:4]], dtype=np.float64)
            else:
                parts = line.split()
                if len(parts) >= 3:
                    try:
                        rows.append([float(parts[0]), float(parts[1]), float(parts[2])])
                    except ValueError:
                        continue

    if size is None:
        n_cubed = len(rows)
        n = round(n_cubed ** (1.0 / 3.0))
        if n * n * n != n_cubed or n < 2:
            raise ValueError(f"Missing LUT_3D_SIZE and row count {n_cubed} is not a cube")
        size = n
    if len(rows) != size ** 3:
        raise ValueError(f"Expected {size ** 3} RGB triplets, got {len(rows)}")

    # Standard .cube order: R varies fastest, G middle, B slowest -> reshape(B, G, R, 3) matches eval_haldclut!
    lut = np.clip(np.array(rows, dtype=np.float64).reshape(size, size, size, 3), 0.0, 1.0)
    return lut, dom_min, dom_max, title


def load_haldclut(path: Path) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    arr = np.asarray(im, dtype=np.float64) / 255.0
    total = arr.shape[0] * arr.shape[1]
    n = round(total ** (1.0 / 3.0))
    if n * n * n != total or n < 2:
        raise ValueError(f"Image {im.size} ({total} px) is not a valid cubic HaldCLUT")
    return arr.reshape(n, n, n, 3)


def load_xml_tonecurve(path: Path) -> tuple[np.ndarray, np.ndarray]:
    txt = path.read_text(encoding="utf-8")
    pts = re.findall(r'h="([^"]+)"\s+v="([^"]+)"', txt)
    if not pts:
        raise ValueError(f"No h/v tone curve points found in {path}")
    return np.array([float(p[0]) for p in pts]), np.array([float(p[1]) for p in pts])


def make_look_evaluator(lut: np.ndarray, dom_min: np.ndarray, dom_max: np.ndarray, input_space: str):
    span = np.maximum(dom_max - dom_min, 1e-8)

    def _eval(lin_acr: np.ndarray) -> np.ndarray:
        if input_space == "still":
            # Feed Sony A6000 Still sRGB tone curve into the creative LUT
            knot_x = np.maximum(0.0, lin_acr) * (ff.GREY_KNOT / ff.ACR_GREY_LIN)
            srgb_in = np.clip(np.interp(knot_x, ff.KNOTS, ff.STILL_TABLE) / 1023.0, 0.0, 1.0)
        elif input_space == "srgb-lin":
            # ACR-normalized linear-sRGB camera profiles (18% grey at ACR_GREY_LIN = 0.08450)
            srgb_in = ff.linear_to_srgb(np.clip(lin_acr, 0.0, 1.0))
        elif input_space == "srgb-lin-018":
            # Standard linear-sRGB camera profiles (18% grey at 0.18)
            x = np.maximum(0.0, lin_acr) * (0.18 / ff.ACR_GREY_LIN)
            srgb_in = ff.linear_to_srgb(np.clip(x, 0.0, 1.0))
        elif input_space == "rec709":
            x = np.maximum(0.0, lin_acr) * (0.18 / ff.ACR_GREY_LIN)
            srgb_in = np.clip(np.where(x < 0.018, 4.5 * x, 1.099 * np.power(np.maximum(x, 0.0), 0.45) - 0.099), 0.0, 1.0)
        else:
            raise ValueError(f"Unknown input space: {input_space}")
        norm = np.clip((srgb_in - dom_min) / span, 0.0, 1.0)
        return np.clip(ff.eval_haldclut(lut, norm), 0.0, 1.0)

    return _eval


def _solve_box_qp(a_mat: np.ndarray, b_vec: np.ndarray, lo: float = -64.0, hi: float = 63.0, sweeps: int = 40) -> np.ndarray:
    """Solve min 0.5 x^T A x - b^T x s.t. lo <= x <= hi (SPD A): unconstrained Cholesky + projected Gauss-Seidel when active."""
    x = np.linalg.solve(a_mat, b_vec)
    if np.all((x >= lo) & (x <= hi)):
        return x
    x = np.clip(x, lo, hi)
    diag = np.diag(a_mat)
    for _ in range(sweeps):
        max_step = 0.0
        for i in range(x.shape[0]):
            r = b_vec[i] - float(a_mat[i] @ x) + diag[i] * x[i]
            xn = min(hi, max(lo, r / diag[i]))
            d = abs(xn - x[i])
            if d > max_step:
                max_step = d
            x[i] = xn
        if max_step < 1e-4:
            break
    return x


def _fit_3dlut_improved(
    src_rgb: np.ndarray,
    tgt_rgb: np.ndarray,
    weights: np.ndarray,
    target_black_ycc: np.ndarray,
    target_white_ycc: np.ndarray,
    model: str = "companded",
    lam_smooth: float = 1.5,
    lam_l2: float = 0.02,
) -> np.ndarray:
    """Fit signed 7-bit [-64, +63] 5x9x9 YCbCr 3D LUT with target-aware neutral anchor and box-constrained QP."""
    src_ycc = ff.rgb_to_hw_ycc(src_rgb, model)
    tgt_ycc = ff.rgb_to_hw_ycc(tgt_rgb, model)
    diff = tgt_ycc - src_ycc
    chroma_scale = 0.75 if model == "companded" else 1.0
    diff[:, 1] /= chroma_scale
    diff[:, 2] /= chroma_scale

    w = ff.trilinear_basis_5x9x9(src_ycc)
    sw = np.sqrt(weights)[:, None]
    ww = w * sw
    a_base = ww.T @ ww + lam_smooth * ff._SMOOTH_5X9X9 + lam_l2 * np.eye(405)

    blk_idx = 81 * 0 + 9 * 4 + 4
    wht_idx = 81 * 4 + 9 * 4 + 4
    blk_tgt_c = target_black_ycc[1:3] / chroma_scale
    wht_tgt_c = target_white_ycc[1:3] / chroma_scale
    blk_neutral = float(np.max(np.abs(target_black_ycc[1:3]))) < 1.0
    wht_neutral = float(np.max(np.abs(target_white_ycc[1:3]))) < 1.0

    delta = np.zeros((405, 3), dtype=np.float64)
    for ch in range(3):
        a_ch = a_base.copy()
        b_ch = ww.T @ (diff[:, ch] * sw[:, 0])
        if ch > 0:
            # Target-aware neutral anchoring: keep neutral looks clean at black/white without crushing intentional split-tones
            a_ch[blk_idx, blk_idx] += 50.0 if blk_neutral else 12.0
            if not blk_neutral:
                b_ch[blk_idx] += 12.0 * float(np.clip(blk_tgt_c[ch - 1], -64.0, 63.0))
            a_ch[wht_idx, wht_idx] += 50.0 if wht_neutral else 12.0
            if not wht_neutral:
                b_ch[wht_idx] += 12.0 * float(np.clip(wht_tgt_c[ch - 1], -64.0, 63.0))
        delta[:, ch] = _solve_box_qp(a_ch, b_ch, -64.0, 63.0)
    return np.clip(np.rint(delta), -64, 63).astype(np.int8)


def _build_training_sets(input_space: str):
    """Build Stage-2 (801-sample) and Stage-3 (dense 15^3 + multi-EV + highlight) training sets without REC709 gamut clipping."""
    train_lin, train_w, cc_lin, grid_lin, skin_idx = ff.build_training_set()
    gamut_scale = (ff.ACR_GREY_LIN / 0.18) if input_space in ("rec709", "srgb-lin-018") else 1.0
    if gamut_scale != 1.0:
        grid_lin = grid_lin * gamut_scale
        # Rebuild Stage-2 combined set with unclipped gamut
        n_cc = train_lin.shape[0] - grid_lin.shape[0]
        train_lin = np.vstack([train_lin[:n_cc], grid_lin])

    # Dense 15^3 Stage-3 gamut (3,375 pts) covering shadows [0.02] to highlights [0.98] + high-highlight neutral/color ramp
    ax = np.linspace(0.02, 0.98, 15)
    r, g, b = np.meshgrid(ax, ax, ax, indexing="ij")
    dense_srgb = np.stack([r, g, b], axis=-1).reshape(-1, 3)
    dense_lin = ff.srgb_to_linear(dense_srgb) * gamut_scale
    mx = np.max(dense_srgb, axis=-1)
    mn = np.min(dense_srgb, axis=-1)
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    dense_w = np.where(sat < 0.75, 0.25, 0.10)

    # Extra highlight coverage above 0.85 linear (knots 768..2047) for Still / ACR linear-sRGB
    hi_lin_list = []
    if gamut_scale == 1.0:
        for lv in np.linspace(0.85, 2.2, 8):
            hi_lin_list.append([lv, lv, lv])
    hi_lin = np.array(hi_lin_list, dtype=np.float64).reshape(-1, 3)
    hi_w = np.full(hi_lin.shape[0], 0.8, dtype=np.float64)

    n_cc = train_lin.shape[0] - grid_lin.shape[0]
    s3_lin = np.vstack([train_lin[:n_cc], dense_lin, hi_lin])
    s3_w = np.concatenate([train_w[:n_cc], dense_w, hi_w])
    s3_w /= np.mean(s3_w)
    return train_lin, train_w, s3_lin, s3_w, cc_lin, grid_lin, skin_idx


def fit_3stage(look, xml_path: Path | None = None, lut3d_model: str = "companded", input_space: str = "still"):
    """Fit 96-knot 10-bit gamma + 3x3 Q14 matrix + 5x9x9 YCbCr 3D LUT for Sony A6000."""
    if xml_path is not None:
        cx, cy = load_xml_tonecurve(xml_path)
        r_acr = ff.ACR_GREY_LIN * (ff.KNOTS / ff.GREY_KNOT)
        v_interp = ff.pchip_interp(cx, cy, np.clip(r_acr, 0.0, 1.0))
        out_srgb = np.where(r_acr >= 1.0, ff.linear_to_srgb(cy[-1]), ff.linear_to_srgb(v_interp))
        gamma96 = np.maximum.accumulate(np.clip(np.round(out_srgb * 1023.0), 0, 1023)).astype(np.float64)
    else:
        gamma96 = ff.extract_neutral_gamma96(look)

    train_lin, train_w, s3_lin, s3_w, cc_lin, grid_lin, skin_idx = _build_training_sets(input_space)
    tgt_train = look(train_lin)
    tgt_train_lab = ff.srgb_to_lab(tgt_train)

    p6 = ff.optimize_matrix_lm(train_lin, train_w, tgt_train_lab, gamma96)
    q14 = ff.quantize_matrix_q14(ff.params_to_matrix(p6))
    m_eff = ff.simulate_rlisp_effective_matrix(q14)

    stage12_s3 = ff.isp_forward(s3_lin, m_eff, gamma96)
    tgt_s3 = look(s3_lin)
    blk_ycc = ff.rgb_to_hw_ycc(look(np.array([[0.0, 0.0, 0.0]])), lut3d_model)[0]
    wht_lin = (ff.ACR_GREY_LIN / 0.18) if input_space in ("rec709", "srgb-lin-018") else 1.5
    wht_ycc = ff.rgb_to_hw_ycc(look(np.array([[wht_lin, wht_lin, wht_lin]])), lut3d_model)[0]
    delta_i8 = _fit_3dlut_improved(stage12_s3, tgt_s3, s3_w, blk_ycc, wht_ycc, model=lut3d_model)

    # Evaluate fit accuracy on CC24, skin tones, 3D gamut, and neutral ramp
    cc_tgt = ff.srgb_to_lab(look(cc_lin))
    cc_s12 = ff.isp_forward(cc_lin, m_eff, gamma96)
    cc_s3 = ff.apply_3dlut_5x9x9(cc_s12, delta_i8, model=lut3d_model)
    de_cc_arr = ff.ciede2000(ff.srgb_to_lab(cc_s3), cc_tgt)
    de_cc_s12 = float(np.mean(ff.ciede2000(ff.srgb_to_lab(cc_s12), cc_tgt)))
    de_cc_s3 = float(np.mean(de_cc_arr))
    de_cc_max = float(np.max(de_cc_arr))
    de_skin = float(np.mean(de_cc_arr[skin_idx]))

    g3_tgt = ff.srgb_to_lab(look(grid_lin))
    g3_s3 = ff.apply_3dlut_5x9x9(ff.isp_forward(grid_lin, m_eff, gamma96), delta_i8, model=lut3d_model)
    de_3d_arr = ff.ciede2000(ff.srgb_to_lab(g3_s3), g3_tgt)
    de_3d = float(np.mean(de_3d_arr))
    de_3d_p95 = float(np.percentile(de_3d_arr, 95))
    de_3d_max = float(np.max(de_3d_arr))

    ramp_lin = np.repeat((ff.ACR_GREY_LIN * (ff.KNOTS / ff.GREY_KNOT))[:, None], 3, axis=1)
    if input_space in ("rec709", "srgb-lin-018"):
        ramp_lin = np.minimum(ramp_lin, ff.ACR_GREY_LIN / 0.18)
    ramp_tgt = ff.srgb_to_lab(look(ramp_lin))
    ramp_s3 = ff.apply_3dlut_5x9x9(ff.isp_forward(ramp_lin, m_eff, gamma96), delta_i8, model=lut3d_model)
    de_neutral_max = float(np.max(ff.ciede2000(ff.srgb_to_lab(ramp_s3), ramp_tgt)))

    metrics = {
        "cc24_s12": de_cc_s12, "cc24": de_cc_s3, "cc24_max": de_cc_max, "skin": de_skin,
        "gamut3d": de_3d, "gamut3d_p95": de_3d_p95, "gamut3d_max": de_3d_max,
        "neutral_max": de_neutral_max, "grey18": int(gamma96[34]),
    }
    return gamma96.astype(np.int32), q14.ravel().astype(np.int32), delta_i8.reshape(-1), metrics


def encode_rlt(target: str, label: str, gamma96: np.ndarray, q14: np.ndarray, delta_i8: np.ndarray | None) -> bytes:
    """Pack RLLT v1 binary (1,528 bytes, little-endian, IEEE CRC32) matching ExternalLuts.java."""
    flags = F_GAMMA | F_MATRIX | (F_LUT3D if delta_i8 is not None else 0)
    tgt_b = target.strip().lower().encode("utf-8")[:32].ljust(32, b"\x00")
    lbl_clean = "".join(c for c in label if 0x20 <= ord(c) <= 0x7E).strip()[:24]
    lbl_b = lbl_clean.encode("utf-8")[:32].ljust(32, b"\x00")

    buf = bytearray()
    buf += RLLT_MAGIC
    buf += struct.pack("<II", RLLT_VERSION, flags)
    buf += tgt_b
    buf += lbl_b
    buf += struct.pack("<I", 0)
    buf += struct.pack("<96H", *[int(v) for v in gamma96])
    buf += struct.pack("<9i", *[int(v) for v in q14])
    if delta_i8 is not None:
        buf += np.clip(delta_i8, -64, 63).astype(np.int8).tobytes()
    else:
        buf += bytes(405 * 3)
    buf += b"\x00"  # alignment pad
    assert len(buf) == RLLT_SIZE - 4, f"bad payload len {len(buf)}"
    crc = zlib.crc32(buf) & 0xFFFFFFFF
    buf += struct.pack("<I", crc)
    assert len(buf) == RLLT_SIZE
    return bytes(buf)


def make_83_name(stem: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9_]", "", stem).upper()[:8]
    return (clean or "CUSTOM") + ".RLT"


def push_to_camera(host: str, filename: str, payload: bytes) -> tuple[int, str]:
    base = host if host.startswith("http://") or host.startswith("https://") else f"http://{host}"
    url = f"{base.rstrip('/')}/files/LUTS/{filename}"
    req = urllib.request.Request(url, data=payload, method="PUT", headers={"Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def main() -> None:
    ap = argparse.ArgumentParser(description="Convert .cube or HaldCLUT .png to Recipe Lab A6000 .RLT (and optionally push via Wi-Fi)")
    ap.add_argument("input", type=Path, help="Input .cube 3D LUT or HaldCLUT .png")
    ap.add_argument("-o", "--output", type=Path, help="Output .RLT file path (default: 8.3 NAME.RLT in current dir)")
    ap.add_argument("--name", help="Display label shown on camera (<= 24 ASCII chars)")
    ap.add_argument("--override", help="Built-in curve code to override (e.g. fuji-classic-neg, fuji-provia)")
    ap.add_argument("--slot", type=int, choices=range(1, 17), metavar="1..16", help="Bind to custom slot lut-01..lut-16")
    ap.add_argument("--input-space", choices=["still", "srgb-lin", "srgb-lin-018", "rec709"], default="still",
                    help="Input color space expected by the LUT (still=creative LUTs; srgb-lin=ACR 0.0845 profiles; srgb-lin-018=standard 0.18 linear-sRGB; rec709=BT.709 video LUTs)")
    ap.add_argument("--xml", type=Path, help="Optional XML tone curve (for HaldCLUT camera profiles)")
    ap.add_argument("--push", metavar="HOST[:PORT]", help="Upload directly to camera LinkServer (e.g. 192.168.122.1:8080)")
    args = ap.parse_args()

    if args.override and args.slot:
        ap.error("Specify at most one of --override or --slot")

    if not os.environ.get("RECIPELAB_SONY_CURVES"):
        print("WARNING: RECIPELAB_SONY_CURVES not set; using analytical default curves (real A6000 may differ by ~1-4 dE00).", file=sys.stderr)

    ext = args.input.suffix.lower()
    if ext == ".cube":
        lut, dom_min, dom_max, title = parse_cube(args.input)
    elif ext == ".png":
        lut = load_haldclut(args.input)
        dom_min, dom_max, title = np.zeros(3), np.ones(3), args.input.stem
    else:
        ap.error(f"Unsupported input format {ext}; expected .cube or .png")

    target = args.override.strip().lower() if args.override else (f"lut-{args.slot:02d}" if args.slot else "")
    label = args.name if args.name else title
    look = make_look_evaluator(lut, dom_min, dom_max, args.input_space)
    gamma96, q14, delta_i8, m = fit_3stage(look, args.xml, input_space=args.input_space)
    payload = encode_rlt(target, label, gamma96, q14, delta_i8)

    out_path = args.output if args.output else Path(make_83_name(args.input.stem))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(payload)
    print(f"Wrote {out_path} ({len(payload)} bytes) | target={target or '(auto)'} | label='{label}'")
    print(f"  Fit accuracy: CC24={m['cc24']:.2f} (max={m['cc24_max']:.2f}, s1+2={m['cc24_s12']:.2f}) | Skin={m['skin']:.2f} | 3D={m['gamut3d']:.2f} (p95={m['gamut3d_p95']:.2f}, max={m['gamut3d_max']:.2f}) | NeutralMax={m['neutral_max']:.2f} | Grey18={m['grey18']}")

    if args.push:
        fname = make_83_name(out_path.stem)
        status, body = push_to_camera(args.push, fname, payload)
        print(f"  Wi-Fi PUT /files/LUTS/{fname} -> HTTP {status}: {body}")
        if status not in (200, 201):
            sys.exit(1)


if __name__ == "__main__":
    main()
