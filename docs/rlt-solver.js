/*
 * Browser & Node.js 3-Stage Sony BIONZ X (CXD90014) .cube / HaldCLUT -> .RLT (RLLT v1) Converter
 * Exact JavaScript port of tools/import-lut.py + tools/fit-fuji-isp.py + ExternalLuts.java.
 * Runs 100% locally in the browser (Mac, Windows, iPhone, iPad, Android) with zero server uploads.
 *
 * Based on Recipe Lab by André Domingues — Licensed under GNU GPL-3.0.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.RltSolver = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const RLLT_SIZE = 1528;
  const F_GAMMA = 1, F_MATRIX = 2, F_LUT3D = 4;
  const GREY_KNOT = 76.0;
  const ACR_GREY_LIN = 0.08450;
  const YCC_KR = 0.2126, YCC_KB = 0.0722, YCC_KG = 1.0 - YCC_KR - YCC_KB;

  // Exact 96 hardware gamma knots (IspProfiles.KNOTS)
  const KNOTS = (() => {
    const k = [];
    for (let i = 1; i <= 32; i++) k.push(2 * i);
    for (let v = 68; v <= 128; v += 4) k.push(v);
    for (let v = 136; v <= 256; v += 8) k.push(v);
    for (let v = 272; v <= 512; v += 16) k.push(v);
    for (let v = 576; v <= 1024; v += 64) k.push(v);
    for (let v = 1152; v <= 1920; v += 128) k.push(v);
    k.push(2047);
    return Float64Array.from(k);
  })();

  const STD_MATRIX_Q10 = [
    [1292, -180, -88],
    [-44, 1340, -272],
    [-24, -108, 1156],
  ];

  // Calibrated Sony α6000 (CXD90014) Still tone curve (96 hardware knots) & 129-step 3D LUT chroma companding
  const A6000_STILL_TABLE = [
    17, 30, 45, 60, 75, 89, 104, 119, 133, 146, 159, 172, 185, 195, 206, 219, 231, 241, 251, 261, 270, 280, 289, 299,
    311, 321, 331, 340, 349, 359, 368, 379, 395, 411, 429, 446, 460, 473, 484, 496, 508, 520, 530, 541, 551, 561, 571, 581,
    600, 619, 637, 653, 669, 683, 697, 709, 722, 734, 745, 756, 765, 775, 783, 791, 806, 820, 833, 846, 858, 870, 881, 891,
    899, 906, 913, 920, 926, 932, 938, 943, 960, 971, 979, 987, 993, 999, 1005, 1010, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023,
  ];

  const A6000_CHROMA_T2 = [
    0, 2, 3, 4, 6, 7, 9, 10, 12, 13, 15, 16, 18, 19, 21, 23, 24, 26, 28, 29, 31, 33, 35, 37,
    39, 41, 43, 44, 47, 49, 51, 53, 55, 57, 59, 61, 64, 66, 68, 71, 73, 76, 78, 81, 83, 86, 88, 91,
    94, 96, 99, 102, 105, 108, 111, 114, 117, 120, 123, 126, 129, 133, 136, 140, 143, 146, 150, 154, 157, 161, 165, 169,
    172, 176, 180, 184, 189, 193, 197, 201, 206, 210, 215, 219, 224, 228, 233, 238, 243, 248, 253, 258, 263, 269, 274, 280,
    285, 291, 297, 302, 308, 314, 320, 326, 333, 339, 346, 352, 359, 365, 372, 379, 386, 393, 401, 408, 416, 423, 431, 439,
    447, 455, 463, 471, 480, 488, 497, 506, 512,
  ];

  function defaultStillTable() {
    return Float64Array.from(A6000_STILL_TABLE);
  }

  function defaultChromaT2() {
    return Float64Array.from(A6000_CHROMA_T2);
  }

  const COLORCHECKER_24_SRGB = [
    [115, 82, 68], [194, 150, 130], [98, 122, 157], [87, 108, 67],
    [133, 128, 177], [103, 189, 170], [214, 126, 44], [80, 91, 166],
    [193, 90, 99], [94, 60, 108], [157, 188, 64], [224, 163, 46],
    [56, 61, 150], [70, 148, 73], [175, 54, 60], [231, 199, 31],
    [187, 86, 149], [8, 133, 161], [243, 243, 242], [200, 200, 200],
    [160, 160, 160], [122, 122, 121], [85, 85, 85], [52, 52, 52],
  ].map(p => [p[0] / 255, p[1] / 255, p[2] / 255]);

  function srgb1ToLin(v) {
    const x = v < 0 ? 0 : v > 1 ? 1 : v;
    return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4);
  }

  function lin1ToSrgb(v) {
    const x = v < 0 ? 0 : v > 1 ? 1 : v;
    return x <= 0.0031308 ? 12.92 * x : 1.055 * Math.pow(x, 1.0 / 2.4) - 0.055;
  }

  function interp1d(xVal, xs, ys) {
    const n = xs.length;
    if (xVal <= xs[0]) return ys[0];
    if (xVal >= xs[n - 1]) return ys[n - 1];
    let lo = 0, hi = n - 1;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (xs[mid] <= xVal) lo = mid;
      else hi = mid;
    }
    const span = xs[hi] - xs[lo];
    if (span <= 1e-12) return ys[lo];
    return ys[lo] + ((xVal - xs[lo]) / span) * (ys[hi] - ys[lo]);
  }

  function srgbToLab3(r, g, b, out, off) {
    const lr = srgb1ToLin(r), lg = srgb1ToLin(g), lb = srgb1ToLin(b);
    const x = (0.4124564 * lr + 0.3575761 * lg + 0.1804375 * lb) / 0.95047;
    const y = (0.2126729 * lr + 0.7151522 * lg + 0.0721750 * lb) / 1.00000;
    const z = (0.0193339 * lr + 0.1191920 * lg + 0.9503041 * lb) / 1.08883;
    const eps = 216.0 / 24389.0, kappa = 24389.0 / 27.0;
    const fx = x > eps ? Math.cbrt(Math.max(0, x)) : (kappa * x + 16.0) / 116.0;
    const fy = y > eps ? Math.cbrt(Math.max(0, y)) : (kappa * y + 16.0) / 116.0;
    const fz = z > eps ? Math.cbrt(Math.max(0, z)) : (kappa * z + 16.0) / 116.0;
    out[off] = 116.0 * fy - 16.0;
    out[off + 1] = 500.0 * (fx - fy);
    out[off + 2] = 200.0 * (fy - fz);
  }

  const POW25_7 = Math.pow(25.0, 7);
  const DEG2RAD = Math.PI / 180.0;
  const RAD2DEG = 180.0 / Math.PI;

  function ciede2000Vec3(L1, a1, b1, L2, a2, b2, out, off) {
    const C1 = Math.hypot(a1, b1), C2 = Math.hypot(a2, b2);
    const Cbar = 0.5 * (C1 + C2);
    const Cb7 = Math.pow(Cbar, 7);
    const G = 0.5 * (1.0 - Math.sqrt(Cb7 / (Cb7 + POW25_7)));
    const a1p = (1.0 + G) * a1, a2p = (1.0 + G) * a2;
    const C1p = Math.hypot(a1p, b1), C2p = Math.hypot(a2p, b2);
    let h1p = C1p === 0 ? 0 : (Math.atan2(b1, a1p) * RAD2DEG) % 360;
    if (h1p < 0) h1p += 360;
    let h2p = C2p === 0 ? 0 : (Math.atan2(b2, a2p) * RAD2DEG) % 360;
    if (h2p < 0) h2p += 360;

    const dLp = L2 - L1;
    const dCp = C2p - C1p;
    let dhp = 0;
    if (C1p * C2p !== 0) {
      const raw = h2p - h1p;
      if (Math.abs(raw) <= 180) dhp = raw;
      else if (raw > 180) dhp = raw - 360;
      else dhp = raw + 360;
    }
    const dHp = 2.0 * Math.sqrt(Math.max(0, C1p * C2p)) * Math.sin(0.5 * dhp * DEG2RAD);
    const Lbp = 0.5 * (L1 + L2);
    const Cbp = 0.5 * (C1p + C2p);
    let Hbp = h1p + h2p;
    if (C1p * C2p !== 0) {
      if (Math.abs(h1p - h2p) <= 180) Hbp = 0.5 * Hbp;
      else if (Hbp < 360) Hbp = 0.5 * (Hbp + 360);
      else Hbp = 0.5 * (Hbp - 360);
    }
    const T = 1.0
      - 0.17 * Math.cos((Hbp - 30) * DEG2RAD)
      + 0.24 * Math.cos(2 * Hbp * DEG2RAD)
      + 0.32 * Math.cos((3 * Hbp + 6) * DEG2RAD)
      - 0.20 * Math.cos((4 * Hbp - 63) * DEG2RAD);
    const dt = (Hbp - 275.0) / 25.0;
    const dtheta = 30.0 * Math.exp(-(dt * dt));
    const Cbp7 = Math.pow(Cbp, 7);
    const RC = 2.0 * Math.sqrt(Cbp7 / (Cbp7 + POW25_7));
    const Lbp50 = (Lbp - 50.0) * (Lbp - 50.0);
    const SL = 1.0 + (0.015 * Lbp50) / Math.sqrt(20.0 + Lbp50);
    const SC = 1.0 + 0.045 * Cbp;
    const SH = 1.0 + 0.015 * Cbp * T;
    const RT = -Math.sin(2.0 * dtheta * DEG2RAD) * RC;

    const tL = dLp / SL, tC = dCp / SC, tH = dHp / SH;
    const c1 = tC + 0.5 * RT * tH;
    const c2 = Math.sqrt(Math.max(1e-12, 1.0 - 0.25 * RT * RT)) * tH;
    out[off] = tL;
    out[off + 1] = c1;
    out[off + 2] = c2;
  }

  function ciede2000Scalar(L1, a1, b1, L2, a2, b2) {
    const tmp = [0, 0, 0];
    ciede2000Vec3(L1, a1, b1, L2, a2, b2, tmp, 0);
    return Math.hypot(tmp[0], tmp[1], tmp[2]);
  }

  // Parse Adobe/Resolve 3D .cube text -> { size, lut: Float64Array(size^3*3), domMin, domMax, title }
  function parseCube(text, fallbackTitle) {
    let size = null;
    let domMin = [0, 0, 0], domMax = [1, 1, 1];
    let title = fallbackTitle || "Custom LUT";
    const rows = [];
    const lines = text.split(/\r?\n/);

    for (let li = 0; li < lines.length; li++) {
      const line = lines[li].trim();
      if (!line || line.charCodeAt(0) === 35) continue;
      const up = line.toUpperCase();
      if (up.startsWith("TITLE")) {
        const m = line.match(/"([^"]+)"/);
        if (m && m[1].trim()) title = m[1].trim();
      } else if (up.startsWith("LUT_3D_SIZE")) {
        size = parseInt(line.split(/\s+/)[1], 10);
      } else if (up.startsWith("LUT_1D_SIZE")) {
        throw new Error("1D shaper .cube LUTs are not supported yet — please export a standard 3D .cube LUT (e.g. 17³, 33³, or 65³).");
      } else if (up.startsWith("LUT_3D_INPUT_RANGE")) {
        const p = line.split(/\s+/);
        if (p.length >= 3) {
          const a = parseFloat(p[1]), b = parseFloat(p[2]);
          domMin = [a, a, a]; domMax = [b, b, b];
        }
      } else if (up.startsWith("DOMAIN_MIN")) {
        const p = line.split(/\s+/);
        domMin = [parseFloat(p[1]), parseFloat(p[2]), parseFloat(p[3])];
      } else if (up.startsWith("DOMAIN_MAX")) {
        const p = line.split(/\s+/);
        domMax = [parseFloat(p[1]), parseFloat(p[2]), parseFloat(p[3])];
      } else {
        const p = line.split(/\s+/);
        if (p.length >= 3) {
          const r = parseFloat(p[0]), g = parseFloat(p[1]), b = parseFloat(p[2]);
          if (Number.isFinite(r) && Number.isFinite(g) && Number.isFinite(b)) {
            rows.push(
              r < 0 ? 0 : r > 1 ? 1 : r,
              g < 0 ? 0 : g > 1 ? 1 : g,
              b < 0 ? 0 : b > 1 ? 1 : b
            );
          }
        }
      }
    }

    const nTrips = rows.length / 3;
    if (size === null) {
      const n = Math.round(Math.cbrt(nTrips));
      if (n * n * n !== nTrips || n < 2) {
        throw new Error("Invalid .cube file: missing LUT_3D_SIZE and row count (" + nTrips + ") is not a cube.");
      }
      size = n;
    }
    if (nTrips !== size * size * size) {
      throw new Error("Invalid .cube file: expected " + (size * size * size) + " RGB rows for " + size + "³, got " + nTrips + ".");
    }
    return { size, lut: Float64Array.from(rows), domMin, domMax, title };
  }

  // Parse HaldCLUT RGBA Uint8ClampedArray from canvas -> { size, lut, domMin, domMax, title }
  function parseHaldRgba(rgba, width, height, title) {
    const total = width * height;
    const n = Math.round(Math.cbrt(total));
    if (n * n * n !== total || n < 2) {
      throw new Error("Image (" + width + "×" + height + ") is not a valid cubic HaldCLUT (e.g. 512×512 for 64³ or 1728×1728 for 144³).");
    }
    const lut = new Float64Array(total * 3);
    for (let i = 0; i < total; i++) {
      lut[i * 3] = rgba[i * 4] / 255.0;
      lut[i * 3 + 1] = rgba[i * 4 + 1] / 255.0;
      lut[i * 3 + 2] = rgba[i * 4 + 2] / 255.0;
    }
    return { size: n, lut, domMin: [0, 0, 0], domMax: [1, 1, 1], title: title || "HaldCLUT" };
  }

  // Trilinear evaluation on lut[b, g, r, 3] (R fastest, B slowest)
  function evalLut3(cube, sr, sg, sb, out, off) {
    const n = cube.size, lut = cube.lut, nm1 = n - 1, nm2 = n - 2;
    const span0 = Math.max(1e-8, cube.domMax[0] - cube.domMin[0]);
    const span1 = Math.max(1e-8, cube.domMax[1] - cube.domMin[1]);
    const span2 = Math.max(1e-8, cube.domMax[2] - cube.domMin[2]);
    let nr = (sr - cube.domMin[0]) / span0; nr = nr < 0 ? 0 : nr > 1 ? 1 : nr;
    let ng = (sg - cube.domMin[1]) / span1; ng = ng < 0 ? 0 : ng > 1 ? 1 : ng;
    let nb = (sb - cube.domMin[2]) / span2; nb = nb < 0 ? 0 : nb > 1 ? 1 : nb;

    const fr = nr * nm1, fg = ng * nm1, fb = nb * nm1;
    const r0 = Math.min(nm2, fr | 0), g0 = Math.min(nm2, fg | 0), b0 = Math.min(nm2, fb | 0);
    const dr = fr - r0, dg = fg - g0, db = fb - b0;
    const omr = 1 - dr, omg = 1 - dg, omb = 1 - db;

    const sB = n * n * 3, sG = n * 3;
    const i000 = b0 * sB + g0 * sG + r0 * 3;
    const i100 = i000 + 3;
    const i010 = i000 + sG, i110 = i010 + 3;
    const i001 = i000 + sB, i101 = i001 + 3;
    const i011 = i001 + sG, i111 = i011 + 3;

    for (let c = 0; c < 3; c++) {
      const c00 = lut[i000 + c] * omr + lut[i100 + c] * dr;
      const c10 = lut[i010 + c] * omr + lut[i110 + c] * dr;
      const c01 = lut[i001 + c] * omr + lut[i101 + c] * dr;
      const c11 = lut[i011 + c] * omr + lut[i111 + c] * dr;
      const c0 = c00 * omg + c10 * dg;
      const c1 = c01 * omg + c11 * dg;
      const v = c0 * omb + c1 * db;
      out[off + c] = v < 0 ? 0 : v > 1 ? 1 : v;
    }
  }

  function makeLookEvaluator(cube, inputSpace, stillTable) {
    const scaleKnot = GREY_KNOT / ACR_GREY_LIN;
    const scale018 = 0.18 / ACR_GREY_LIN;
    return function evalLinArray(linArr) {
      const n = linArr.length / 3;
      const out = new Float64Array(linArr.length);
      for (let i = 0; i < n; i++) {
        const o = i * 3;
        let r = linArr[o], g = linArr[o + 1], b = linArr[o + 2];
        let sr, sg, sb;
        if (inputSpace === "still") {
          sr = Math.min(1, Math.max(0, interp1d(Math.max(0, r) * scaleKnot, KNOTS, stillTable) / 1023.0));
          sg = Math.min(1, Math.max(0, interp1d(Math.max(0, g) * scaleKnot, KNOTS, stillTable) / 1023.0));
          sb = Math.min(1, Math.max(0, interp1d(Math.max(0, b) * scaleKnot, KNOTS, stillTable) / 1023.0));
        } else if (inputSpace === "srgb-lin") {
          sr = lin1ToSrgb(r); sg = lin1ToSrgb(g); sb = lin1ToSrgb(b);
        } else if (inputSpace === "srgb-lin-018") {
          sr = lin1ToSrgb(Math.max(0, r) * scale018);
          sg = lin1ToSrgb(Math.max(0, g) * scale018);
          sb = lin1ToSrgb(Math.max(0, b) * scale018);
        } else if (inputSpace === "rec709") {
          const rec = x => {
            const u = Math.max(0, x) * scale018;
            const y = u < 0.018 ? 4.5 * u : 1.099 * Math.pow(u, 0.45) - 0.099;
            return y < 0 ? 0 : y > 1 ? 1 : y;
          };
          sr = rec(r); sg = rec(g); sb = rec(b);
        } else {
          throw new Error("Unknown input space: " + inputSpace);
        }
        evalLut3(cube, sr, sg, sb, out, o);
      }
      return out;
    };
  }

  function extractNeutralGamma96(look) {
    const neutral = new Float64Array(96 * 3);
    for (let i = 0; i < 96; i++) {
      const v = ACR_GREY_LIN * (KNOTS[i] / GREY_KNOT);
      neutral[i * 3] = v; neutral[i * 3 + 1] = v; neutral[i * 3 + 2] = v;
    }
    const out = look(neutral);
    const gamma96 = new Float64Array(96);
    let prev = 0;
    for (let i = 0; i < 96; i++) {
      const y = 0.2126 * out[i * 3] + 0.7152 * out[i * 3 + 1] + 0.0722 * out[i * 3 + 2];
      let c = Math.round(y * 1023.0);
      if (c < 0) c = 0; else if (c > 1023) c = 1023;
      if (c < prev) c = prev;
      gamma96[i] = prev = c;
    }
    return gamma96;
  }

  function paramsToMatrix(p) {
    const r01 = p[0], r02 = p[1], r10 = p[2], r12 = p[3], r20 = p[4], r21 = p[5];
    return [
      1.0 - r01 - r02, r01, r02,
      r10, 1.0 - r10 - r12, r12,
      r20, r21, 1.0 - r20 - r21,
    ];
  }

  function quantizeMatrixQ14(m9) {
    const q = new Int32Array(9);
    for (let i = 0; i < 9; i++) q[i] = Math.round(m9[i] * 16384.0);
    for (let r = 0; r < 3; r++) {
      const s = q[r * 3] + q[r * 3 + 1] + q[r * 3 + 2];
      q[r * 3 + r] += 16384 - s;
    }
    return q;
  }

  function inv3x3(m) {
    const a = m[0], b = m[1], c = m[2], d = m[3], e = m[4], f = m[5], g = m[6], h = m[7], i = m[8];
    const det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g);
    return [
      (e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det,
      (f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det,
      (d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det,
    ];
  }

  function simulateRlispEffectiveMatrix(q14) {
    const m = new Float64Array(9);
    for (let r = 0; r < 3; r++) {
      let s = 0;
      for (let c = 0; c < 3; c++) {
        let acc = 0;
        for (let k = 0; k < 3; k++) acc += q14[r * 3 + k] * STD_MATRIX_Q10[k][c];
        const val = acc >= 0 ? Math.floor((acc + 8192) / 16384) : -Math.floor((-acc + 8192) / 16384);
        m[r * 3 + c] = val;
        s += val;
      }
      m[r * 3 + r] += 1024 - s;
    }
    const stdF = [
      1292 / 1024, -180 / 1024, -88 / 1024,
      -44 / 1024, 1340 / 1024, -272 / 1024,
      -24 / 1024, -108 / 1024, 1156 / 1024,
    ];
    const stdInv = inv3x3(stdF);
    const out = new Float64Array(9);
    for (let r = 0; r < 3; r++) {
      for (let c = 0; c < 3; c++) {
        out[r * 3 + c] =
          (m[r * 3] / 1024) * stdInv[c] +
          (m[r * 3 + 1] / 1024) * stdInv[3 + c] +
          (m[r * 3 + 2] / 1024) * stdInv[6 + c];
      }
    }
    return out;
  }

  function ispForward(linArr, m9, gamma96) {
    const n = linArr.length / 3;
    const out = new Float64Array(linArr.length);
    const scale = GREY_KNOT / ACR_GREY_LIN;
    const m0 = m9[0], m1 = m9[1], m2 = m9[2], m3 = m9[3], m4 = m9[4], m5 = m9[5], m6 = m9[6], m7 = m9[7], m8 = m9[8];
    for (let i = 0; i < n; i++) {
      const o = i * 3;
      const lr = linArr[o], lg = linArr[o + 1], lb = linArr[o + 2];
      const u0 = Math.max(0, m0 * lr + m1 * lg + m2 * lb) * scale;
      const u1 = Math.max(0, m3 * lr + m4 * lg + m5 * lb) * scale;
      const u2 = Math.max(0, m6 * lr + m7 * lg + m8 * lb) * scale;
      out[o] = Math.min(1, Math.max(0, interp1d(u0, KNOTS, gamma96) / 1023.0));
      out[o + 1] = Math.min(1, Math.max(0, interp1d(u1, KNOTS, gamma96) / 1023.0));
      out[o + 2] = Math.min(1, Math.max(0, interp1d(u2, KNOTS, gamma96) / 1023.0));
    }
    return out;
  }

  function solveSmallLinear(A, b, n) {
    const M = new Float64Array(n * (n + 1));
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) M[i * (n + 1) + j] = A[i * n + j];
      M[i * (n + 1) + n] = b[i];
    }
    for (let col = 0; col < n; col++) {
      let piv = col, maxV = Math.abs(M[col * (n + 1) + col]);
      for (let r = col + 1; r < n; r++) {
        const v = Math.abs(M[r * (n + 1) + col]);
        if (v > maxV) { maxV = v; piv = r; }
      }
      if (maxV < 1e-14) return null;
      if (piv !== col) {
        for (let j = col; j <= n; j++) {
          const t = M[col * (n + 1) + j];
          M[col * (n + 1) + j] = M[piv * (n + 1) + j];
          M[piv * (n + 1) + j] = t;
        }
      }
      const diag = M[col * (n + 1) + col];
      for (let r = col + 1; r < n; r++) {
        const f = M[r * (n + 1) + col] / diag;
        for (let j = col; j <= n; j++) M[r * (n + 1) + j] -= f * M[col * (n + 1) + j];
      }
    }
    const x = new Float64Array(n);
    for (let i = n - 1; i >= 0; i--) {
      let s = M[i * (n + 1) + n];
      for (let j = i + 1; j < n; j++) s -= M[i * (n + 1) + j] * x[j];
      x[i] = s / M[i * (n + 1) + i];
    }
    return x;
  }

  function buildTrainingSets(inputSpace) {
    const ccLinRaw = COLORCHECKER_24_SRGB.map(p => [srgb1ToLin(p[0]), srgb1ToLin(p[1]), srgb1ToLin(p[2])]);
    const ccN5Y = 0.2126 * ccLinRaw[21][0] + 0.7152 * ccLinRaw[21][1] + 0.0722 * ccLinRaw[21][2];
    const ccScale = ACR_GREY_LIN / ccN5Y;
    const ccLin0 = new Float64Array(24 * 3);
    for (let i = 0; i < 24; i++) {
      ccLin0[i * 3] = ccLinRaw[i][0] * ccScale;
      ccLin0[i * 3 + 1] = ccLinRaw[i][1] * ccScale;
      ccLin0[i * 3 + 2] = ccLinRaw[i][2] * ccScale;
    }

    const ccWBase = new Float64Array(24).fill(1.5);
    ccWBase[0] = 3.5; ccWBase[1] = 3.5;
    ccWBase[2] = 2.5; ccWBase[3] = 2.5;
    for (let i = 18; i < 24; i++) ccWBase[i] = 2.0;

    const ccPts = [], ccWs = [];
    for (const [ev, evW] of [[-1.0, 0.7], [0.0, 1.5], [1.0, 0.7]]) {
      const mul = Math.pow(2.0, ev);
      for (let i = 0; i < 24; i++) {
        const r = ccLin0[i * 3] * mul, g = ccLin0[i * 3 + 1] * mul, b = ccLin0[i * 3 + 2] * mul;
        if (Math.max(r, g, b) <= 0.98) {
          ccPts.push(r, g, b);
          ccWs.push(ccWBase[i] * evW);
        }
      }
    }

    const gamutScale = (inputSpace === "rec709" || inputSpace === "srgb-lin-018") ? (ACR_GREY_LIN / 0.18) : 1.0;
    const gridPts = [], gridWs = [];
    for (let ri = 0; ri < 9; ri++) {
      const sr = 0.06 + (0.86 * ri) / 8;
      for (let gi = 0; gi < 9; gi++) {
        const sg = 0.06 + (0.86 * gi) / 8;
        for (let bi = 0; bi < 9; bi++) {
          const sb = 0.06 + (0.86 * bi) / 8;
          gridPts.push(srgb1ToLin(sr) * gamutScale, srgb1ToLin(sg) * gamutScale, srgb1ToLin(sb) * gamutScale);
          const mx = Math.max(sr, sg, sb), mn = Math.min(sr, sg, sb);
          const sat = (mx - mn) / Math.max(mx, 1e-6);
          gridWs.push(sat < 0.75 ? 0.30 : 0.12);
        }
      }
    }

    const trainLin = Float64Array.from(ccPts.concat(gridPts));
    const trainW = Float64Array.from(ccWs.concat(gridWs));
    let meanW = 0;
    for (let i = 0; i < trainW.length; i++) meanW += trainW[i];
    meanW /= trainW.length;
    for (let i = 0; i < trainW.length; i++) trainW[i] /= meanW;

    // Dense 15^3 Stage-3 training set
    const s3Pts = ccPts.slice(), s3Ws = ccWs.slice();
    // Normalize ccWs in s3 using same pre-normalized base? Note import-lut.py uses train_w[:n_cc] (already /= mean(train_w))!
    const nCc = ccWs.length;
    for (let i = 0; i < nCc; i++) s3Ws[i] = trainW[i];

    for (let ri = 0; ri < 15; ri++) {
      const sr = 0.02 + (0.96 * ri) / 14;
      for (let gi = 0; gi < 15; gi++) {
        const sg = 0.02 + (0.96 * gi) / 14;
        for (let bi = 0; bi < 15; bi++) {
          const sb = 0.02 + (0.96 * bi) / 14;
          s3Pts.push(srgb1ToLin(sr) * gamutScale, srgb1ToLin(sg) * gamutScale, srgb1ToLin(sb) * gamutScale);
          const mx = Math.max(sr, sg, sb), mn = Math.min(sr, sg, sb);
          const sat = mx > 1e-6 ? (mx - mn) / mx : 0.0;
          s3Ws.push(sat < 0.75 ? 0.25 : 0.10);
        }
      }
    }
    if (gamutScale === 1.0) {
      for (let k = 0; k < 8; k++) {
        const lv = 0.85 + ((2.2 - 0.85) * k) / 7;
        s3Pts.push(lv, lv, lv);
        s3Ws.push(0.8);
      }
    }
    const s3Lin = Float64Array.from(s3Pts);
    const s3W = Float64Array.from(s3Ws);
    let m3 = 0;
    for (let i = 0; i < s3W.length; i++) m3 += s3W[i];
    m3 /= s3W.length;
    for (let i = 0; i < s3W.length; i++) s3W[i] /= m3;

    return {
      trainLin,
      trainW,
      s3Lin,
      s3W,
      ccLin: ccLin0,
      gridLin: Float64Array.from(gridPts),
    };
  }

  function arrayToLab(rgbArr) {
    const out = new Float64Array(rgbArr.length);
    for (let i = 0; i < rgbArr.length; i += 3) {
      srgbToLab3(rgbArr[i], rgbArr[i + 1], rgbArr[i + 2], out, i);
    }
    return out;
  }

  function optimizeMatrixLM(trainLin, trainW, targetLab, gamma96) {
    const nPts = trainW.length, nRes = nPts * 3;
    const sw = new Float64Array(nPts);
    for (let i = 0; i < nPts; i++) sw[i] = Math.sqrt(trainW[i]);
    let p = new Float64Array(6);
    const eps = 1e-4;
    const labTmp = new Float64Array(3), vecTmp = new Float64Array(3);

    function residuals(pv) {
      const pred = ispForward(trainLin, paramsToMatrix(pv), gamma96);
      const res = new Float64Array(nRes);
      for (let i = 0; i < nPts; i++) {
        const o = i * 3, w = sw[i];
        srgbToLab3(pred[o], pred[o + 1], pred[o + 2], labTmp, 0);
        ciede2000Vec3(labTmp[0], labTmp[1], labTmp[2], targetLab[o], targetLab[o + 1], targetLab[o + 2], vecTmp, 0);
        res[o] = w * vecTmp[0];
        res[o + 1] = w * vecTmp[1];
        res[o + 2] = w * vecTmp[2];
      }
      return res;
    }

    let r = residuals(p);
    let cost = 0;
    for (let i = 0; i < nRes; i++) cost += r[i] * r[i];
    cost /= nRes;
    let lam = 1e-2;
    const J = new Float64Array(6 * nRes);

    for (let iter = 0; iter < 50; iter++) {
      for (let j = 0; j < 6; j++) {
        const pj = Float64Array.from(p);
        pj[j] += eps;
        const rj = residuals(pj);
        const off = j * nRes;
        for (let i = 0; i < nRes; i++) J[off + i] = (rj[i] - r[i]) / eps;
      }
      const JTJ = new Float64Array(36), JTr = new Float64Array(6);
      for (let a = 0; a < 6; a++) {
        const oa = a * nRes;
        let sb = 0;
        for (let i = 0; i < nRes; i++) sb += J[oa + i] * r[i];
        JTr[a] = sb;
        for (let b = a; b < 6; b++) {
          const ob = b * nRes;
          let s = 0;
          for (let i = 0; i < nRes; i++) s += J[oa + i] * J[ob + i];
          JTJ[a * 6 + b] = JTJ[b * 6 + a] = s;
        }
      }

      let improved = false, stepNorm = 0;
      for (let tr = 0; tr < 10; tr++) {
        const A = Float64Array.from(JTJ);
        for (let d = 0; d < 6; d++) A[d * 6 + d] += lam * Math.max(JTJ[d * 6 + d], 1e-6);
        const negStep = solveSmallLinear(A, JTr, 6);
        if (!negStep) { lam *= 10.0; continue; }
        const pNew = new Float64Array(6);
        stepNorm = 0;
        for (let d = 0; d < 6; d++) {
          const st = -negStep[d];
          stepNorm += st * st;
          pNew[d] = Math.max(-0.85, Math.min(0.85, p[d] + st));
        }
        stepNorm = Math.sqrt(stepNorm);
        const rNew = residuals(pNew);
        let costNew = 0;
        for (let i = 0; i < nRes; i++) costNew += rNew[i] * rNew[i];
        costNew /= nRes;
        if (costNew < cost - 1e-10) {
          p = pNew; r = rNew; cost = costNew;
          lam = Math.max(lam * 0.3, 1e-7);
          improved = true;
          break;
        }
        lam *= 5.0;
      }
      if (!improved || stepNorm < 1e-6) break;
    }
    return p;
  }

  // Precompute 405x405 3D smoothness Laplacian L^T L
  const SMOOTH_5X9X9 = (() => {
    const S = new Float64Array(405 * 405);
    function addEdge(i, j) {
      S[i * 405 + i] += 1;
      S[j * 405 + j] += 1;
      S[i * 405 + j] -= 1;
      S[j * 405 + i] -= 1;
    }
    for (let y = 0; y < 5; y++) {
      for (let cb = 0; cb < 9; cb++) {
        for (let cr = 0; cr < 9; cr++) {
          const i = 81 * y + 9 * cb + cr;
          if (y + 1 < 5) addEdge(i, i + 81);
          if (cb + 1 < 9) addEdge(i, i + 9);
          if (cr + 1 < 9) addEdge(i, i + 1);
        }
      }
    }
    return S;
  })();

  const U_IDX_129 = (() => {
    const u = new Float64Array(129);
    for (let i = 0; i < 129; i++) u[i] = i;
    return u;
  })();

  function rgbToHwYcc(rgbArr, chromaT2) {
    const n = rgbArr.length / 3;
    const out = new Float64Array(rgbArr.length);
    for (let i = 0; i < n; i++) {
      const o = i * 3;
      const r = rgbArr[o], g = rgbArr[o + 1], b = rgbArr[o + 2];
      const y = YCC_KR * r + YCC_KG * g + YCC_KB * b;
      const cb = (b - y) / (2.0 * (1.0 - YCC_KB));
      const cr = (r - y) / (2.0 * (1.0 - YCC_KR));
      const cba = Math.min(512.0, Math.max(0.0, Math.abs(cb) * 1024.0));
      const cra = Math.min(512.0, Math.max(0.0, Math.abs(cr) * 1024.0));
      out[o] = y * 256.0;
      out[o + 1] = (cb < 0 ? -1 : cb > 0 ? 1 : 0) * interp1d(cba, chromaT2, U_IDX_129);
      out[o + 2] = (cr < 0 ? -1 : cr > 0 ? 1 : 0) * interp1d(cra, chromaT2, U_IDX_129);
    }
    return out;
  }

  function hwYccToRgb(hyccArr, chromaT2) {
    const n = hyccArr.length / 3;
    const out = new Float64Array(hyccArr.length);
    for (let i = 0; i < n; i++) {
      const o = i * 3;
      const y = hyccArr[o] / 256.0;
      const hcb = hyccArr[o + 1], hcr = hyccArr[o + 2];
      const cb = ((hcb < 0 ? -1 : hcb > 0 ? 1 : 0) * interp1d(Math.min(128, Math.abs(hcb)), U_IDX_129, chromaT2)) / 1024.0;
      const cr = ((hcr < 0 ? -1 : hcr > 0 ? 1 : 0) * interp1d(Math.min(128, Math.abs(hcr)), U_IDX_129, chromaT2)) / 1024.0;
      const r = y + 2.0 * (1.0 - YCC_KR) * cr;
      const b = y + 2.0 * (1.0 - YCC_KB) * cb;
      const g = (y - YCC_KR * r - YCC_KB * b) / YCC_KG;
      out[o] = r < 0 ? 0 : r > 1 ? 1 : r;
      out[o + 1] = g < 0 ? 0 : g > 1 ? 1 : g;
      out[o + 2] = b < 0 ? 0 : b > 1 ? 1 : b;
    }
    return out;
  }

  // Solve SPD 405x405 system via Cholesky + optional 40-sweep projected Gauss-Seidel box QP [-64, 63]
  function solveCholesky(A, b, n) {
    const L = new Float64Array(n * n);
    for (let i = 0; i < n; i++) {
      const rowI = i * n;
      for (let j = 0; j <= i; j++) {
        const rowJ = j * n;
        let sum = A[rowI + j];
        for (let k = 0; k < j; k++) sum -= L[rowI + k] * L[rowJ + k];
        if (i === j) {
          L[rowI + i] = Math.sqrt(Math.max(1e-12, sum));
        } else {
          L[rowI + j] = sum / L[rowJ + j];
        }
      }
    }
    const y = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      let s = b[i];
      const rowI = i * n;
      for (let k = 0; k < i; k++) s -= L[rowI + k] * y[k];
      y[i] = s / L[rowI + i];
    }
    const x = new Float64Array(n);
    for (let i = n - 1; i >= 0; i--) {
      let s = y[i];
      for (let k = i + 1; k < n; k++) s -= L[k * n + i] * x[k];
      x[i] = s / L[i * n + i];
    }
    return x;
  }

  function solveBoxQP405(A, b, lo, hi) {
    const n = 405;
    const x = solveCholesky(A, b, n);
    let allInside = true;
    for (let i = 0; i < n; i++) {
      if (x[i] < lo || x[i] > hi) { allInside = false; break; }
    }
    if (allInside) return x;
    for (let i = 0; i < n; i++) x[i] = x[i] < lo ? lo : x[i] > hi ? hi : x[i];

    for (let sw = 0; sw < 40; sw++) {
      let maxStep = 0;
      for (let i = 0; i < n; i++) {
        const row = i * n, diag = A[row + i];
        let dot = 0;
        for (let j = 0; j < n; j++) dot += A[row + j] * x[j];
        const r = b[i] - dot + diag * x[i];
        let xn = r / diag;
        if (xn < lo) xn = lo; else if (xn > hi) xn = hi;
        const d = Math.abs(xn - x[i]);
        if (d > maxStep) maxStep = d;
        x[i] = xn;
      }
      if (maxStep < 1e-4) break;
    }
    return x;
  }

  function fit3DLutImproved(srcRgb, tgtRgb, weights, blkYcc, whtYcc, chromaT2) {
    const srcYcc = rgbToHwYcc(srcRgb, chromaT2);
    const tgtYcc = rgbToHwYcc(tgtRgb, chromaT2);
    const n = weights.length;
    const chromaScale = 0.75;

    // Assemble A_base = W^T diag(weights) W + 1.5*SMOOTH + 0.02*I and rhs[3][405] exploiting 8-corner sparsity!
    const A_base = new Float64Array(405 * 405);
    for (let k = 0; k < 405 * 405; k++) A_base[k] = 1.5 * SMOOTH_5X9X9[k];
    for (let d = 0; d < 405; d++) A_base[d * 405 + d] += 0.02;

    const rhs0 = new Float64Array(405);
    const rhs1 = new Float64Array(405);
    const rhs2 = new Float64Array(405);
    const idxs = new Int32Array(8), ws = new Float64Array(8);

    for (let p = 0; p < n; p++) {
      const o = p * 3, wt = weights[p];
      const fy = Math.min(4.0, Math.max(0.0, srcYcc[o] / 64.0));
      const fcb = Math.min(8.0, Math.max(0.0, (srcYcc[o + 1] + 128.0) / 32.0));
      const fcr = Math.min(8.0, Math.max(0.0, (srcYcc[o + 2] + 128.0) / 32.0));
      const iy0 = Math.min(3, fy | 0), icb0 = Math.min(7, fcb | 0), icr0 = Math.min(7, fcr | 0);
      const ty = fy - iy0, tcb = fcb - icb0, tcr = fcr - icr0;

      let c = 0;
      for (let dy = 0; dy <= 1; dy++) {
        const wy = dy ? ty : 1.0 - ty;
        for (let dcb = 0; dcb <= 1; dcb++) {
          const wcb = dcb ? tcb : 1.0 - tcb;
          for (let dcr = 0; dcr <= 1; dcr++) {
            const wcr = dcr ? tcr : 1.0 - tcr;
            idxs[c] = 81 * (iy0 + dy) + 9 * (icb0 + dcb) + (icr0 + dcr);
            ws[c] = wy * wcb * wcr;
            c++;
          }
        }
      }

      const d0 = tgtYcc[o] - srcYcc[o];
      const d1 = (tgtYcc[o + 1] - srcYcc[o + 1]) / chromaScale;
      const d2 = (tgtYcc[o + 2] - srcYcc[o + 2]) / chromaScale;

      for (let a = 0; a < 8; a++) {
        const ia = idxs[a], waWt = ws[a] * wt;
        rhs0[ia] += waWt * d0;
        rhs1[ia] += waWt * d1;
        rhs2[ia] += waWt * d2;
        const rowA = ia * 405;
        for (let b = 0; b < 8; b++) {
          A_base[rowA + idxs[b]] += waWt * ws[b];
        }
      }
    }

    const blkIdx = 81 * 0 + 9 * 4 + 4;
    const whtIdx = 81 * 4 + 9 * 4 + 4;
    const blkNeutral = Math.max(Math.abs(blkYcc[1]), Math.abs(blkYcc[2])) < 1.0;
    const whtNeutral = Math.max(Math.abs(whtYcc[1]), Math.abs(whtYcc[2])) < 1.0;

    const rhss = [rhs0, rhs1, rhs2];
    const deltaI8 = new Int8Array(405 * 3);

    for (let ch = 0; ch < 3; ch++) {
      const Ach = Float64Array.from(A_base);
      const bch = Float64Array.from(rhss[ch]);
      if (ch > 0) {
        const blkT = Math.max(-64, Math.min(63, blkYcc[ch] / chromaScale));
        const whtT = Math.max(-64, Math.min(63, whtYcc[ch] / chromaScale));
        Ach[blkIdx * 405 + blkIdx] += blkNeutral ? 50.0 : 12.0;
        if (!blkNeutral) bch[blkIdx] += 12.0 * blkT;
        Ach[whtIdx * 405 + whtIdx] += whtNeutral ? 50.0 : 12.0;
        if (!whtNeutral) bch[whtIdx] += 12.0 * whtT;
      }
      const sol = solveBoxQP405(Ach, bch, -64.0, 63.0);
      for (let i = 0; i < 405; i++) {
        // Match NumPy round-half-to-even (np.rint)
        const v = sol[i];
        let ri = Math.round(v);
        if (Math.abs(v - Math.trunc(v)) === 0.5 && (ri & 1) !== 0) {
          ri = v > 0 ? ri - 1 : ri + 1;
        }
        deltaI8[i * 3 + ch] = ri < -64 ? -64 : ri > 63 ? 63 : ri;
      }
    }
    return deltaI8;
  }

  function apply3DLut5x9x9(srcRgb, deltaI8, chromaT2) {
    const srcYcc = rgbToHwYcc(srcRgb, chromaT2);
    const n = srcRgb.length / 3;
    for (let p = 0; p < n; p++) {
      const o = p * 3;
      const fy = Math.min(4.0, Math.max(0.0, srcYcc[o] / 64.0));
      const fcb = Math.min(8.0, Math.max(0.0, (srcYcc[o + 1] + 128.0) / 32.0));
      const fcr = Math.min(8.0, Math.max(0.0, (srcYcc[o + 2] + 128.0) / 32.0));
      const iy0 = Math.min(3, fy | 0), icb0 = Math.min(7, fcb | 0), icr0 = Math.min(7, fcr | 0);
      const ty = fy - iy0, tcb = fcb - icb0, tcr = fcr - icr0;

      let d0 = 0, d1 = 0, d2 = 0;
      for (let dy = 0; dy <= 1; dy++) {
        const wy = dy ? ty : 1.0 - ty;
        for (let dcb = 0; dcb <= 1; dcb++) {
          const wcb = dcb ? tcb : 1.0 - tcb;
          for (let dcr = 0; dcr <= 1; dcr++) {
            const w = wy * wcb * (dcr ? tcr : 1.0 - tcr);
            const idx3 = (81 * (iy0 + dy) + 9 * (icb0 + dcb) + (icr0 + dcr)) * 3;
            d0 += w * deltaI8[idx3];
            d1 += w * deltaI8[idx3 + 1];
            d2 += w * deltaI8[idx3 + 2];
          }
        }
      }
      srcYcc[o] += d0;
      srcYcc[o + 1] += d1 * 0.75;
      srcYcc[o + 2] += d2 * 0.75;
    }
    return hwYccToRgb(srcYcc, chromaT2);
  }

  function meanDe(rgbA, labB) {
    const labA = arrayToLab(rgbA);
    const n = rgbA.length / 3;
    let sum = 0, max = 0;
    const per = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const o = i * 3;
      const d = ciede2000Scalar(labA[o], labA[o + 1], labA[o + 2], labB[o], labB[o + 1], labB[o + 2]);
      per[i] = d;
      sum += d;
      if (d > max) max = d;
    }
    return { mean: sum / n, max, per };
  }

  // Full 3-stage fit matching tools/import-lut.py fit_3stage()
  function fit3Stage(cube, options) {
    const opts = options || {};
    const inputSpace = opts.inputSpace || "still";
    const stillTable = opts.stillTable ? Float64Array.from(opts.stillTable) : defaultStillTable();
    const chromaT2 = opts.chromaT2 ? Float64Array.from(opts.chromaT2) : defaultChromaT2();

    const look = makeLookEvaluator(cube, inputSpace, stillTable);
    const gamma96 = extractNeutralGamma96(look);
    const sets = buildTrainingSets(inputSpace);
    const tgtTrainLab = arrayToLab(look(sets.trainLin));

    const p6 = optimizeMatrixLM(sets.trainLin, sets.trainW, tgtTrainLab, gamma96);
    const q14 = quantizeMatrixQ14(paramsToMatrix(p6));
    const mEff = simulateRlispEffectiveMatrix(q14);

    const stage12S3 = ispForward(sets.s3Lin, mEff, gamma96);
    const tgtS3 = look(sets.s3Lin);
    const blkYcc = rgbToHwYcc(look(Float64Array.from([0, 0, 0])), chromaT2);
    const whtLin = (inputSpace === "rec709" || inputSpace === "srgb-lin-018") ? (ACR_GREY_LIN / 0.18) : 1.5;
    const whtYcc = rgbToHwYcc(look(Float64Array.from([whtLin, whtLin, whtLin])), chromaT2);
    const deltaI8 = fit3DLutImproved(stage12S3, tgtS3, sets.s3W, blkYcc, whtYcc, chromaT2);

    // Metrics
    const ccTgtLab = arrayToLab(look(sets.ccLin));
    const ccS12 = ispForward(sets.ccLin, mEff, gamma96);
    const ccS3 = apply3DLut5x9x9(ccS12, deltaI8, chromaT2);
    const mCc12 = meanDe(ccS12, ccTgtLab);
    const mCc3 = meanDe(ccS3, ccTgtLab);
    const skinDe = 0.5 * (mCc3.per[0] + mCc3.per[1]);
    const m3d = meanDe(apply3DLut5x9x9(ispForward(sets.gridLin, mEff, gamma96), deltaI8, chromaT2), arrayToLab(look(sets.gridLin)));

    const gammaInt = new Int32Array(96);
    for (let i = 0; i < 96; i++) gammaInt[i] = Math.round(gamma96[i]);

    return {
      gamma96: gammaInt,
      matrixQ14: q14,
      deltaI8,
      mEff,
      stillTable,
      chromaT2,
      look,
      metrics: {
        cc24_s12: mCc12.mean,
        cc24: mCc3.mean,
        cc24_max: mCc3.max,
        skin: skinDe,
        gamut3d: m3d.mean,
        grey18: gammaInt[34],
      },
    };
  }

  // IEEE 802.3 CRC32 table
  const CRC_TABLE = (() => {
    const t = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let c = i;
      for (let k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
      t[i] = c >>> 0;
    }
    return t;
  })();

  function crc32(bytes, len) {
    let c = 0xFFFFFFFF;
    for (let i = 0; i < len; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xFF] ^ (c >>> 8);
    return (c ^ 0xFFFFFFFF) >>> 0;
  }

  // Encode exact 1,528-byte RLLT v1 binary matching ExternalLuts.java
  function encodeRlt(target, label, gamma96, matrixQ14, deltaI8) {
    const buf = new Uint8Array(RLLT_SIZE);
    const dv = new DataView(buf.buffer);

    buf[0] = 0x52; buf[1] = 0x4C; buf[2] = 0x4C; buf[3] = 0x54; // "RLLT"
    dv.setUint32(4, 1, true);
    dv.setUint32(8, F_GAMMA | F_MATRIX | (deltaI8 ? F_LUT3D : 0), true);

    const tgtStr = (target || "").trim().toLowerCase();
    for (let i = 0; i < Math.min(32, tgtStr.length); i++) buf[12 + i] = tgtStr.charCodeAt(i) & 0x7F;

    let cleanLbl = "";
    const rawLbl = label || "Custom LUT";
    for (let i = 0; i < rawLbl.length; i++) {
      const code = rawLbl.charCodeAt(i);
      if (code >= 0x20 && code <= 0x7E) cleanLbl += rawLbl[i];
    }
    cleanLbl = cleanLbl.trim().slice(0, 24);
    for (let i = 0; i < cleanLbl.length; i++) buf[44 + i] = cleanLbl.charCodeAt(i);
    dv.setUint32(76, 0, true);

    let o = 80;
    for (let i = 0; i < 96; i++) {
      dv.setUint16(o, gamma96[i], true);
      o += 2;
    }
    for (let i = 0; i < 9; i++) {
      dv.setInt32(o, matrixQ14[i], true);
      o += 4;
    }
    if (deltaI8) {
      for (let i = 0; i < 1215; i++) buf[o + i] = deltaI8[i] & 0xFF;
    }
    // byte 1523 is 0x00 pad; bytes 1524..1527 are IEEE CRC32
    dv.setUint32(RLLT_SIZE - 4, crc32(buf, RLLT_SIZE - 4), true);
    return buf;
  }

  function make83Name(stem) {
    const clean = String(stem || "").replace(/[^A-Za-z0-9_]/g, "").toUpperCase().slice(0, 8);
    return (clean || "CUSTOM") + ".RLT";
  }

  // Fast RGBA canvas preview of both Raw .cube and Fitted 3-Stage Hardware .RLT
  function renderPreviewRgba(srcRgba, fitResult) {
    const nPx = srcRgba.length / 4;
    const still = fitResult.stillTable;
    // Build 256-entry inverse LUT from 8-bit Sony Still sRGB code -> scene-linear ACR
    const stX = new Float64Array(97), stY = new Float64Array(97);
    stX[0] = 0; stY[0] = 0;
    for (let i = 0; i < 96; i++) {
      stX[i + 1] = KNOTS[i];
      stY[i + 1] = Math.max(stY[i], still[i]);
    }
    let invLen = 97;
    for (let i = 10; i < 97; i++) {
      if (stY[i] >= 1022.5) { invLen = i + 1; break; }
    }
    const stXInv = stX.subarray(0, invLen), stYInv = stY.subarray(0, invLen);
    const byteToLin = new Float64Array(256);
    for (let b = 0; b < 256; b++) {
      const code = (b / 255.0) * stYInv[invLen - 1];
      byteToLin[b] = interp1d(code, stYInv, stXInv) * (ACR_GREY_LIN / GREY_KNOT);
    }

    const lin = new Float64Array(nPx * 3);
    for (let i = 0; i < nPx; i++) {
      lin[i * 3] = byteToLin[srcRgba[i * 4]];
      lin[i * 3 + 1] = byteToLin[srcRgba[i * 4 + 1]];
      lin[i * 3 + 2] = byteToLin[srcRgba[i * 4 + 2]];
    }

    const s12 = ispForward(lin, fitResult.mEff, fitResult.gamma96);
    const hwRgb = apply3DLut5x9x9(s12, fitResult.deltaI8, fitResult.chromaT2);
    const refRgb = fitResult.look(lin);

    const hwRgba = new Uint8ClampedArray(srcRgba.length);
    const refRgba = new Uint8ClampedArray(srcRgba.length);
    for (let i = 0; i < nPx; i++) {
      hwRgba[i * 4] = Math.round(hwRgb[i * 3] * 255);
      hwRgba[i * 4 + 1] = Math.round(hwRgb[i * 3 + 1] * 255);
      hwRgba[i * 4 + 2] = Math.round(hwRgb[i * 3 + 2] * 255);
      hwRgba[i * 4 + 3] = 255;

      refRgba[i * 4] = Math.round(refRgb[i * 3] * 255);
      refRgba[i * 4 + 1] = Math.round(refRgb[i * 3 + 1] * 255);
      refRgba[i * 4 + 2] = Math.round(refRgb[i * 3 + 2] * 255);
      refRgba[i * 4 + 3] = 255;
    }
    return { hwRgba, refRgba };
  }

  // Generate a built-in demo 17^3 Teal & Warm Film .cube string so users can try the converter in 1 click
  function generateDemoCube() {
    const N = 17;
    const lines = [
      'TITLE "Cinema Teal & Warm"',
      "LUT_3D_SIZE " + N,
      "DOMAIN_MIN 0.0 0.0 0.0",
      "DOMAIN_MAX 1.0 1.0 1.0",
    ];
    for (let bi = 0; bi < N; bi++) {
      const b = bi / (N - 1);
      for (let gi = 0; gi < N; gi++) {
        const g = gi / (N - 1);
        for (let ri = 0; ri < N; ri++) {
          const r = ri / (N - 1);
          // Filmic S-curve + selective foliage-to-teal & warm skin highlights
          const sc = x => {
            const lift = 0.03 + 0.94 * (x * x * (3 - 2 * x) * 0.45 + x * 0.55);
            return Math.min(1, Math.max(0, lift));
          };
          let nr = sc(r), ng = sc(g), nb = sc(b);
          const luma = 0.2126 * nr + 0.7152 * ng + 0.0722 * nb;
          const greenDom = Math.max(0, ng - Math.max(nr * 0.85, nb * 0.9));
          nr -= 0.18 * greenDom;
          nb += 0.20 * greenDom;
          // Subtle cool shadow / warm highlight split
          const sh = Math.pow(1 - luma, 1.8) * 0.035;
          const hi = Math.pow(luma, 1.5) * 0.025;
          nr = Math.min(1, Math.max(0, nr - sh * 0.6 + hi));
          nb = Math.min(1, Math.max(0, nb + sh - hi * 0.7));
          lines.push(nr.toFixed(6) + " " + ng.toFixed(6) + " " + nb.toFixed(6));
        }
      }
    }
    return lines.join("\n");
  }

  return {
    RLLT_SIZE,
    KNOTS,
    parseCube,
    parseHaldRgba,
    fit3Stage,
    encodeRlt,
    make83Name,
    renderPreviewRgba,
    generateDemoCube,
  };
});
