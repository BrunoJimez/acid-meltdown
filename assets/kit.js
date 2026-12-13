/* Kit for the ASCII film: bitmap display type, perspective helpers, atmosphere. */
(function () {
  "use strict";
  const A = window.Ascii;
  const { clamp, lerp, smoothstep, hash2, project, camera } = A;

  /* ---------------- 5x7 display font ---------------- */
  const F = {};
  const add = (ch, rows) => { F[ch] = rows; };
  add("A", ["01110","10001","10001","11111","10001","10001","10001"]);
  add("B", ["11110","10001","10001","11110","10001","10001","11110"]);
  add("C", ["01110","10001","10000","10000","10000","10001","01110"]);
  add("D", ["11110","10001","10001","10001","10001","10001","11110"]);
  add("E", ["11111","10000","10000","11110","10000","10000","11111"]);
  add("F", ["11111","10000","10000","11110","10000","10000","10000"]);
  add("G", ["01110","10001","10000","10111","10001","10001","01110"]);
  add("H", ["10001","10001","10001","11111","10001","10001","10001"]);
  add("I", ["11111","00100","00100","00100","00100","00100","11111"]);
  add("J", ["00111","00010","00010","00010","00010","10010","01100"]);
  add("K", ["10001","10010","10100","11000","10100","10010","10001"]);
  add("L", ["10000","10000","10000","10000","10000","10000","11111"]);
  add("M", ["10001","11011","10101","10101","10001","10001","10001"]);
  add("N", ["10001","11001","10101","10011","10001","10001","10001"]);
  add("O", ["01110","10001","10001","10001","10001","10001","01110"]);
  add("P", ["11110","10001","10001","11110","10000","10000","10000"]);
  add("Q", ["01110","10001","10001","10001","10101","10010","01101"]);
  add("R", ["11110","10001","10001","11110","10100","10010","10001"]);
  add("S", ["01111","10000","10000","01110","00001","00001","11110"]);
  add("T", ["11111","00100","00100","00100","00100","00100","00100"]);
  add("U", ["10001","10001","10001","10001","10001","10001","01110"]);
  add("V", ["10001","10001","10001","10001","10001","01010","00100"]);
  add("W", ["10001","10001","10001","10101","10101","11011","10001"]);
  add("X", ["10001","10001","01010","00100","01010","10001","10001"]);
  add("Y", ["10001","10001","01010","00100","00100","00100","00100"]);
  add("Z", ["11111","00001","00010","00100","01000","10000","11111"]);
  add("0", ["01110","10001","10011","10101","11001","10001","01110"]);
  add("1", ["00100","01100","00100","00100","00100","00100","01110"]);
  add("2", ["01110","10001","00001","00010","00100","01000","11111"]);
  add("3", ["11111","00010","00100","00010","00001","10001","01110"]);
  add("4", ["00010","00110","01010","10010","11111","00010","00010"]);
  add("5", ["11111","10000","11110","00001","00001","10001","01110"]);
  add("6", ["00110","01000","10000","11110","10001","10001","01110"]);
  add("7", ["11111","00001","00010","00100","01000","01000","01000"]);
  add("8", ["01110","10001","10001","01110","10001","10001","01110"]);
  add("9", ["01110","10001","10001","01111","00001","00010","01100"]);
  add(" ", ["00000","00000","00000","00000","00000","00000","00000"]);
  add(".", ["00000","00000","00000","00000","00000","01100","01100"]);
  add(",", ["00000","00000","00000","00000","01100","01100","01000"]);
  add(":", ["00000","01100","01100","00000","01100","01100","00000"]);
  add(";", ["00000","01100","01100","00000","01100","01100","01000"]);
  add("!", ["00100","00100","00100","00100","00100","00000","00100"]);
  add("?", ["01110","10001","00001","00010","00100","00000","00100"]);
  add("-", ["00000","00000","00000","11111","00000","00000","00000"]);
  add("+", ["00000","00100","00100","11111","00100","00100","00000"]);
  add("/", ["00001","00010","00010","00100","01000","01000","10000"]);
  add("\\", ["10000","01000","01000","00100","00010","00010","00001"]);
  add("'", ["00100","00100","00000","00000","00000","00000","00000"]);
  add('"', ["01010","01010","00000","00000","00000","00000","00000"]);
  add("(", ["00010","00100","01000","01000","01000","00100","00010"]);
  add(")", ["01000","00100","00010","00010","00010","00100","01000"]);
  add("[", ["01110","01000","01000","01000","01000","01000","01110"]);
  add("]", ["01110","00010","00010","00010","00010","00010","01110"]);
  add("*", ["00000","10101","01110","11111","01110","10101","00000"]);
  add("#", ["01010","01010","11111","01010","11111","01010","01010"]);
  add("@", ["01110","10001","10111","10101","10111","10000","01110"]);
  add("%", ["11001","11010","00010","00100","01000","01011","10011"]);
  add("&", ["01100","10010","10100","01000","10101","10010","01101"]);
  add("=", ["00000","00000","11111","00000","11111","00000","00000"]);
  add(">", ["01000","00100","00010","00001","00010","00100","01000"]);
  add("<", ["00010","00100","01000","10000","01000","00100","00010"]);
  add("|", ["00100","00100","00100","00100","00100","00100","00100"]);
  add("_", ["00000","00000","00000","00000","00000","00000","11111"]);
  add("^", ["00100","01110","10101","00100","00100","00100","00100"]);
  add("~", ["00000","00000","01001","10110","00000","00000","00000"]);
  add("→", ["00000","00100","00110","11111","00110","00100","00000"]);
  add("•", ["00000","00000","01110","01110","01110","00000","00000"]);
  add("█", ["11111","11111","11111","11111","11111","11111","11111"]);

  function textWidth(str, sx, gap) {
    return str.length * 5 * sx + Math.max(0, str.length - 1) * (gap == null ? sx : gap);
  }

  /* Stamp 5x7 bitmap text one character cell per pixel. */
  function stampText(c, str, x, y, sx, sy, color, alpha) {
    sx = sx || 1; sy = sy || sx;
    c.save();
    if (alpha != null) c.globalAlpha = alpha;
    c.fillStyle = color || "#ffffff";
    const gap = sx;
    let cx = x;
    for (let i = 0; i < str.length; i++) {
      const g = F[str[i]] || F["?"];
      for (let r = 0; r < 7; r++) {
        const row = g[r];
        for (let k = 0; k < 5; k++) {
          if (row[k] === "1") c.fillRect(cx + k * sx, y + r * sy, sx, sy);
        }
      }
      cx += 5 * sx + gap;
    }
    c.restore();
    return cx;
  }

  function measure(str, sx) { return str.length * 6 * sx - sx; }

  /* ---------------- 3D ---------------- */
  function box(c, cam, cx, cy, bx, by, bz, w, h, d, shade, fogColor, fog, opts) {
    const P = (x, y, z) => project({ x, y, z }, cam, cx, cy);
    const p = [
      P(bx - w, by, bz - d), P(bx + w, by, bz - d), P(bx + w, by, bz + d), P(bx - w, by, bz + d),
      P(bx - w, by + h, bz - d), P(bx + w, by + h, bz - d), P(bx + w, by + h, bz + d), P(bx - w, by + h, bz + d),
    ];
    if (p.some(q => !q)) return null;
    const faces = [
      [0, 1, 5, 4, 0.55], [1, 2, 6, 5, 0.36], [3, 0, 4, 7, 0.44],
      [4, 5, 6, 7, 0.95], [0, 3, 2, 1, 0.16],
    ];
    const midz = (p[0].z + p[1].z + p[2].z) / 3;
    const ff = fog == null ? 1 : clamp(1 - midz / fog, 0, 1);
    if (ff <= 0.01) return null;
    for (const f of faces) {
      const g = Math.round(255 * shade * f[4] * ff);
      if (g <= 2) continue;
      c.fillStyle = fogColor ? `rgba(${g},${Math.round(g * 0.98)},${Math.round(g * 0.95)},1)` : `rgb(${g},${g},${g})`;
      c.beginPath();
      c.moveTo(p[f[0]].x, p[f[0]].y);
      for (let k = 1; k < 4; k++) c.lineTo(p[f[k]].x, p[f[k]].y);
      c.closePath();
      c.fill();
    }
    return { p, fog: ff, midz };
  }

  function groundGrid(c, cam, cx, cy, y, xr, z0, z1, alpha) {
    c.save();
    c.strokeStyle = `rgba(150,200,190,${alpha || 0.22})`;
    c.lineWidth = 0.09;
    for (let i = -xr; i <= xr; i++) {
      const a = project({ x: i * 2, y, z: z0 }, cam, cx, cy);
      const b = project({ x: i * 2, y, z: z1 }, cam, cx, cy);
      if (a && b) { c.beginPath(); c.moveTo(a.x, a.y); c.lineTo(b.x, b.y); c.stroke(); }
    }
    for (let z = z0; z < z1; z += 2) {
      const a = project({ x: -xr * 2, y, z }, cam, cx, cy);
      const b = project({ x: xr * 2, y, z }, cam, cx, cy);
      if (a && b) { c.beginPath(); c.moveTo(a.x, a.y); c.lineTo(b.x, b.y); c.stroke(); }
    }
    c.restore();
  }

  /* ---------------- atmosphere ---------------- */
  function rain(c, W, H, t, n, alpha, slant) {
    c.save();
    c.strokeStyle = `rgba(200,235,228,${alpha == null ? 0.2 : alpha})`;
    c.lineWidth = 0.08;
    for (let i = 0; i < n; i++) {
      const sp = 26 + 42 * hash2(i, 2, 8);
      const x = (hash2(i, 5, 3) * W * 1.2 - t * 6) % W;
      const y = (hash2(i, 9, 4) * H + t * sp) % (H + 8) - 4;
      const len = 0.7 + 1.8 * hash2(i, 11, 6);
      c.beginPath();
      c.moveTo(x, y);
      c.lineTo(x + (slant || -0.55) * len, y + len);
      c.stroke();
    }
    c.restore();
  }

  function stars(c, W, H, t, n, seed, alpha) {
    c.save();
    for (let i = 0; i < n; i++) {
      const x = hash2(i, 1, seed) * W;
      const y = hash2(i, 2, seed) * H * 0.62;
      const tw = 0.35 + 0.65 * Math.abs(Math.sin(t * (0.4 + hash2(i, 3, seed)) + i));
      const s = 0.14 + 0.2 * hash2(i, 4, seed);
      c.fillStyle = `rgba(220,235,255,${(alpha == null ? 0.75 : alpha) * tw})`;
      c.fillRect(x, y, s, s);
    }
    c.restore();
  }

  function dust(c, W, H, t, n, seed, alpha, color) {
    c.save();
    c.fillStyle = color || `rgba(220,240,230,${alpha == null ? 0.5 : alpha})`;
    for (let i = 0; i < n; i++) {
      const sp = 0.4 + hash2(i, 6, seed) * 1.6;
      const x = (hash2(i, 1, seed) * W + Math.sin(t * 0.3 + i) * 3 + t * 0.4 * sp) % W;
      const y = (hash2(i, 2, seed) * H - t * sp) % H;
      const s = 0.12 + 0.16 * hash2(i, 3, seed);
      c.fillRect((x + W) % W, (y + H) % H, s, s);
    }
    c.restore();
  }

  function noiseField(c, W, H, t, seed, amount, color) {
    c.save();
    c.fillStyle = color || "#fff";
    const n = Math.floor(W * H * amount);
    for (let i = 0; i < n; i++) {
      const x = hash2(i, 1, seed) * W;
      const y = hash2(i, 2, seed) * H;
      const v = hash2(i, Math.floor(t * 24) + 3, seed);
      if (v > 0.5) c.fillRect(x, y, 0.18, 0.18);
    }
    c.restore();
  }

  /* Simple standing figure silhouette, height h in cells, feet at (x, y). */
  function figure(c, x, y, h, color, opt) {
    opt = opt || {};
    c.save();
    c.fillStyle = color || "#fff";
    const u = h / 28;
    const lean = opt.lean || 0;
    // head
    c.beginPath(); c.ellipse(x + lean * 3 * u, y - 24.5 * u, 2.1 * u, 2.6 * u, 0, 0, 6.3); c.fill();
    // neck
    c.fillRect(x + lean * 2.6 * u - 0.8 * u, y - 22 * u, 1.6 * u, 1.6 * u);
    // torso
    c.beginPath();
    c.moveTo(x - 3.4 * u + lean * 2 * u, y - 20.4 * u);
    c.lineTo(x + 3.4 * u + lean * 2 * u, y - 20.4 * u);
    c.lineTo(x + 2.4 * u + lean * u, y - 11 * u);
    c.lineTo(x - 2.4 * u + lean * u, y - 11 * u);
    c.closePath(); c.fill();
    // arms
    const arm = opt.arm == null ? 0 : opt.arm;
    c.save();
    c.translate(x + lean * 2 * u, y - 19.5 * u);
    c.rotate(arm);
    c.fillRect(-0.9 * u, 0, 1.8 * u, 9.4 * u);
    c.restore();
    c.save();
    c.translate(x - 0.2 * u + lean * u, y - 19.5 * u);
    c.rotate(-(opt.arm2 || 0));
    c.fillRect(-0.9 * u, 0, 1.8 * u, 9.4 * u);
    c.restore();
    // legs
    const stride = opt.stride || 0;
    c.save();
    c.translate(x - 1.2 * u + lean * u, y - 11 * u);
    c.rotate(stride);
    c.fillRect(-1 * u, 0, 2 * u, 11 * u);
    c.restore();
    c.save();
    c.translate(x + 1.2 * u + lean * u, y - 11 * u);
    c.rotate(-stride * 0.7);
    c.fillRect(-1 * u, 0, 2 * u, 11 * u);
    c.restore();
    c.restore();
  }

  /* A pool of light / glow blob drawn as concentric rings of chars. */
  function glow(c, x, y, r, color, alpha) {
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color);
    g.addColorStop(1, "rgba(0,0,0,0)");
    c.save();
    c.globalAlpha = alpha == null ? 1 : alpha;
    c.fillStyle = g;
    c.beginPath(); c.arc(x, y, r, 0, 6.3); c.fill();
    c.restore();
  }

  /* Horizon: sky gradient + sea band with horizontal character streaks. */
  function sea(c, W, H, t, horizon, seed, color) {
    const g = c.createLinearGradient(0, horizon - H * 0.1, 0, H);
    g.addColorStop(0, "rgba(0,0,0,0)");
    g.addColorStop(0.15, color || "rgba(90,130,150,0.16)");
    g.addColorStop(1, "rgba(0,0,0,0)");
    c.fillStyle = g;
    c.fillRect(0, horizon - H * 0.1, W, H - horizon + H * 0.1);
    c.save();
    c.strokeStyle = "rgba(180,220,235,0.30)";
    for (let i = 0; i < 90; i++) {
      const yy = horizon + Math.pow(hash2(i, 2, seed), 1.6) * (H - horizon);
      const len = 2 + 26 * hash2(i, 3, seed) * ((yy - horizon) / (H - horizon));
      const xx = (hash2(i, 4, seed) * W + Math.sin(t * 0.6 + i * 1.7) * 3) % W;
      c.globalAlpha = 0.1 + 0.5 * hash2(i, 5, seed);
      c.lineWidth = 0.1;
      c.beginPath(); c.moveTo(xx, yy); c.lineTo(xx + len, yy); c.stroke();
    }
    c.restore();
  }

  window.Kit = {
    FONT: F, stampText, textWidth, measure, box, groundGrid,
    rain, stars, dust, noiseField, figure, glow, sea,
  };
})();
