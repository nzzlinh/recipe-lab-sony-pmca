#!/usr/bin/env python3
"""
Generate 96-knot hardware ISP B&W film tone curves (0..1023, monotone) and
3x3 Q14 optical channel-mixer matrices (all 3 rows identical [wR, wG, wB], sum = 16384)
for Sony CXD90014 (BIONZ X) monochrome film simulations in IspProfiles.java.

Purely parametric H&D sensitometric curves + standard optical Wratten spectral weights
(no Sony firmware tables or third-party LUT data).
"""
import math

KNOTS = (
    [2 * i for i in range(1, 33)]
    + list(range(68, 129, 4))
    + list(range(136, 257, 8))
    + list(range(272, 513, 16))
    + list(range(576, 1025, 64))
    + list(range(1152, 1921, 128))
    + [2047]
)
assert len(KNOTS) == 96 and KNOTS[34] == 76
GREY_KNOT = 76.0


def base_still(r):
    r = max(0.0, r)
    if r <= 0.65:
        rc = r
    else:
        ex = r - 0.65
        rc = 0.65 + 0.58 * (ex / (ex + 0.58))
    y = 4.5 * rc if rc < 0.018 else 1.099 * (rc ** 0.45) - 0.099
    return max(0.0, min(1.0, y))


def bw_curve(black_lift, toe_crush, contrast, pivot_shift, shoulder_roll, white_max):
    p = 0.42
    vals = []
    for k in KNOTS:
        r = 0.18 * k / GREY_KNOT
        y = base_still(r * (2.0 ** (pivot_shift * 3.0)))
        if y < p:
            ys = p * ((y / p) ** contrast) if y > 0 else 0.0
        else:
            ys = 1.0 - (1.0 - p) * (((1.0 - y) / (1.0 - p)) ** contrast) if y < 1.0 else 1.0
        if toe_crush != 0.0 and ys < 0.40:
            t = 1.0 - ys / 0.40
            ys = max(0.0, ys * (1.0 - toe_crush * (t * t)))
        if shoulder_roll > 0.0 and ys > 0.65:
            u = (ys - 0.65) / 0.35
            ys = min(1.0, 0.65 + 0.35 * (1.0 - shoulder_roll * (1.0 - u) * u) * u)
        code = black_lift + (white_max - black_lift) * ys
        vals.append(int(round(max(0, min(1023, code)))))
    for i in range(1, 96):
        if vals[i] < vals[i - 1]:
            vals[i] = vals[i - 1]
    return vals


BW_SPECS = [
    ("BW_ACROS",             "bw-acros",             "Acros",               (0.24, 0.66, 0.10), (16, 0.18, 1.18,  0.00, 0.14, 1023)),
    ("BW_ACROS_YE",          "bw-acros-ye",          "Acros +Ye",           (0.45, 0.52, 0.03), (16, 0.18, 1.18,  0.00, 0.14, 1023)),
    ("BW_ACROS_R",           "bw-acros-r",           "Acros +R",            (0.82, 0.18, 0.00), (10, 0.25, 1.32,  0.01, 0.10, 1023)),
    ("BW_ACROS_G",           "bw-acros-g",           "Acros +G",            (0.12, 0.78, 0.10), (16, 0.18, 1.18,  0.00, 0.14, 1023)),
    ("BW_TRIX_400",          "bw-trix-400",          "Kodak Tri-X 400",     (0.33, 0.56, 0.11), (14, 0.22, 1.28,  0.04, 0.12, 1023)),
    ("BW_TMAX",              "bw-tmax",              "Kodak T-Max",         (0.27, 0.60, 0.13), (18, 0.08, 1.12,  0.01, 0.06, 1023)),
    ("BW_TRIX_1600",         "bw-trix-1600",         "Kodak Tri-X 1600",    (0.38, 0.52, 0.10), (12, 0.35, 1.50,  0.08, 0.08, 1023)),
    ("BW_GR_HICON",          "bw-gr-hicon",          "GR Hi-Contrast B&W",  (0.35, 0.55, 0.10), ( 2, 0.45, 1.78,  0.02, 0.00, 1023)),
    ("BW_GR_HARD",           "bw-gr-hard",           "GR Hard Monotone",    (0.30, 0.59, 0.11), (10, 0.26, 1.36, -0.01, 0.08, 1023)),
    ("BW_GR_SOFT",           "bw-gr-soft",           "GR Soft Monotone",    (0.28, 0.59, 0.13), (42, 0.00, 0.80,  0.03, 0.25, 1008)),
    ("BW_LEICA_MONO",        "bw-leica-mono",        "Leica Monochrom",     (0.26, 0.62, 0.12), (16, 0.06, 1.14, -0.02, 0.22, 1023)),
    ("BW_PANA_LMONO_D",      "bw-pana-lmono-d",      "Pana L.Monochrome D", (0.32, 0.58, 0.10), ( 8, 0.30, 1.34, -0.01, 0.10, 1023)),
    ("BW_ILFORD_HP5",        "bw-ilford-hp5",        "Ilford HP5",          (0.31, 0.57, 0.12), (30, 0.00, 0.96,  0.04, 0.22, 1016)),
    ("BW_ILFORD_FP4",        "bw-ilford-fp4",        "Ilford FP4",          (0.26, 0.62, 0.12), (18, 0.14, 1.14,  0.00, 0.14, 1023)),
    ("BW_ILFORD_DELTA_100",  "bw-ilford-delta-100",  "Ilford Delta 100",    (0.24, 0.63, 0.13), (14, 0.10, 1.10,  0.00, 0.08, 1023)),
    ("BW_ILFORD_DELTA_3200", "bw-ilford-delta-3200", "Ilford Delta 3200",   (0.36, 0.54, 0.10), (44, 0.12, 1.24,  0.09, 0.18, 1012)),
    ("BW_ILFORD_PANF50",     "bw-ilford-panf50",     "Ilford Pan F 50",     (0.22, 0.66, 0.12), ( 8, 0.24, 1.26, -0.02, 0.16, 1023)),
]


def fmt_table(name, vals):
    lines = [f"    private static final int[] {name}_TABLE = {{"]
    for i in range(0, 96, 24):
        chunk = ", ".join(str(v) for v in vals[i:i + 24])
        suffix = " };" if i + 24 == 96 else ","
        lines.append(f"        {chunk}{suffix}")
    return "\n".join(lines)


if __name__ == "__main__":
    print("// ---- B&W 96-knot film tone curves ----")
    for name, _, _, _, params in BW_SPECS:
        print(fmt_table(name, bw_curve(*params)))
    print("\n// ---- BW_TABLES ----")
    print("    private static final int[][] BW_TABLES = {")
    names = [f"{s[0]}_TABLE" for s in BW_SPECS]
    for i in range(0, len(names), 4):
        print("        " + ", ".join(names[i:i + 4]) + ("," if i + 4 < len(names) else ""))
    print("    };")
    print("\n// ---- BW_MATRICES_Q14 ----")
    print("    private static final int[][] BW_MATRICES_Q14 = {")
    for name, _, _, (wr, wg, wb), _ in BW_SPECS:
        qr = round(wr * 16384)
        qb = round(wb * 16384)
        qg = 16384 - qr - qb
        assert qr + qg + qb == 16384
        row = f"{qr}, {qg}, {qb}"
        print(f"        {{ {row}, {row}, {row} }},   // G_{name}")
    print("    };")
