/* ASCII film engine — renders a low-res canvas scene as a character grid.
   Everything is a pure function of time so HyperFrames can seek it. */
(function () {
  "use strict";

  const RAMPS = {
    fine: " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
    dense: " .,:;i1tfLCG08@",
    block: " .:-=+*#%@",
    shade: " .:-~=+ox*OX#%@",
    soft: " .·:-=+*#%▓█",
    runes: " .·˙:;+=xX$&8@",
    wire: " .-+*#",
    ascii: " .:-=+*#%",
  };

  function mulberry32(a) {
    return function () {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function hash2(x, y, seed) {
    let h = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(seed | 0, 1442695041);
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  }

  function hash3(x, y, z, seed) {
    return hash2(Math.imul(x | 0, 73856093) ^ Math.imul(z | 0, 19349663), y | 0, seed);
  }

  function smooth(t) {
    return t * t * (3 - 2 * t);
  }

  function noise2(x, y, seed) {
    const xi = Math.floor(x), yi = Math.floor(y);
    const xf = smooth(x - xi), yf = smooth(y - yi);
    const a = hash2(xi, yi, seed), b = hash2(xi + 1, yi, seed);
    const c = hash2(xi, yi + 1, seed), d = hash2(xi + 1, yi + 1, seed);
    return (a * (1 - xf) + b * xf) * (1 - yf) + (c * (1 - xf) + d * xf) * yf;
  }

  function fbm(x, y, seed, oct) {
    oct = oct || 4;
    let v = 0, amp = 0.5, f = 1, sum = 0;
    for (let i = 0; i < oct; i++) {
      v += amp * noise2(x * f, y * f, seed + i * 37);
      sum += amp;
      amp *= 0.5;
      f *= 2.03;
    }
    return v / sum;
  }

  function lerp(a, b, t) { return a + (b - a) * t; }
  function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }
  function smoothstep(a, b, x) { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }

  function hexToRgb(h) {
    h = h.replace("#", "");
    if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
    const n = parseInt(h, 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  function mixRgb(a, b, t) {
    return [lerp(a[0], b[0], t) | 0, lerp(a[1], b[1], t) | 0, lerp(a[2], b[2], t) | 0];
  }

  class Engine {
    constructor(canvas, opts) {
      opts = opts || {};
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.cols = opts.cols || 240;
      this.rows = opts.rows || 67;
      this.ss = opts.ss || 2;
      this.cw = canvas.width / this.cols;
      this.chh = canvas.height / this.rows;

      this.low = document.createElement("canvas");
      this.low.width = this.cols * this.ss;
      this.low.height = this.rows * this.ss;
      this.lctx = this.low.getContext("2d", { willReadFrequently: true });
      this.lctx.imageSmoothingEnabled = true;

      this.glowA = document.createElement("canvas");
      this.glowA.width = Math.ceil(canvas.width / 3);
      this.glowA.height = Math.ceil(canvas.height / 3);
      this.gctxA = this.glowA.getContext("2d");

      this.glowB = document.createElement("canvas");
      this.glowB.width = Math.ceil(canvas.width / 9);
      this.glowB.height = Math.ceil(canvas.height / 9);
      this.gctxB = this.glowB.getContext("2d");

      this.buf = null;
      this.lastDraw = null;
      this._pal = null;
    }

    /* Begin a scene: returns a 2D context in grid coordinates (cols x rows). */
    begin(bg, alpha) {
      const c = this.lctx;
      c.setTransform(1, 0, 0, 1, 0, 0);
      c.globalAlpha = 1;
      c.globalCompositeOperation = "source-over";
      if (bg) {
        c.fillStyle = bg;
        c.fillRect(0, 0, this.low.width, this.low.height);
      } else {
        c.clearRect(0, 0, this.low.width, this.low.height);
      }
      if (alpha != null) c.globalAlpha = alpha;
      c.setTransform(this.ss, 0, 0, this.ss, 0, 0);
      c.imageSmoothingEnabled = true;
      return c;
    }

    /* Sample the low canvas and draw characters to the real canvas. */
    render(o) {
      o = o || {};
      const ramp = typeof o.ramp === "string" ? o.ramp : (RAMPS[o.ramp] || RAMPS.fine);
      const cols = this.cols, rows = this.rows;
      const w = this.low.width, h = this.low.height;
      const img = this.lctx.getImageData(0, 0, w, h).data;
      const ss = this.ss;
      const ctx = this.ctx;
      const cw = this.cw, chh = this.chh;
      const palette = (o.palette || ["#202a26", "#9fe8cc", "#f4ffe9"]).map(hexToRgb);
      const dim = o.dim == null ? 1 : o.dim;
      const colorMode = o.colorMode || "mono";
      const jitter = o.jitter == null ? 0.06 : o.jitter;
      const seed = o.seed || 7;
      const time = o.t || 0;
      const churn = o.churn || 0; // 0..1 extra character swapping on bright cells
      const rmax = ramp.length - 1;
      const glitch = o.glitch || 0;
      const floor = o.floor == null ? 0.028 : o.floor; // cut haze, keep blacks black
      const gamma = o.gamma == null ? 1 : o.gamma;
      const glitchSeed = Math.floor(time * 12) + seed;

      // Color bucketing: one fillStyle per bucket instead of one per glyph.
      // Additive ("lighter") blending is order independent, so grouping is safe.
      const LEVELS = colorMode === "color" ? 26 : 32;
      const lut = new Array(LEVELS + 1);
      for (let i = 0; i <= LEVELS; i++) {
        const p = i / LEVELS;
        let col;
        if (colorMode === "color") {
          // p encodes the dominant channel scale; real rgb is stored per bucket
          col = null;
        } else {
          let cc;
          if (p < 0.5) cc = mixRgb(palette[0], palette[1], p * 2);
          else cc = mixRgb(palette[1], palette[2], (p - 0.5) * 2);
          if (dim !== 1) cc = [cc[0] * dim | 0, cc[1] * dim | 0, cc[2] * dim | 0];
          col = "rgb(" + cc[0] + "," + cc[1] + "," + cc[2] + ")";
        }
        lut[i] = col;
      }
      const bucketMap = colorMode === "color" ? new Map() : null;
      const buckets = new Array(LEVELS + 1);
      for (let i = 0; i <= LEVELS; i++) buckets[i] = [];

      for (let y = 0; y < rows; y++) {
        let shift = 0;
        if (glitch > 0) {
          const g = hash2(y, glitchSeed, seed);
          if (g < glitch * 0.35) shift = Math.round((hash2(y, glitchSeed + 9, seed) - 0.5) * cols * 0.35 * glitch);
        }
        for (let x = 0; x < cols; x++) {
          // average the ss x ss block
          let r = 0, g = 0, b = 0;
          const x0 = x * ss, y0 = y * ss;
          for (let yy = 0; yy < ss; yy++) {
            let idx = ((y0 + yy) * w + x0) * 4;
            for (let xx = 0; xx < ss; xx++) {
              r += img[idx]; g += img[idx + 1]; b += img[idx + 2];
              idx += 4;
            }
          }
          const n = ss * ss;
          r /= n; g /= n; b /= n;
          let lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
          if (lum <= floor * 0.5) continue;
          // deterministic shimmer
          if (jitter > 0) {
            const jj = hash2(x, y, seed) - 0.5;
            lum = clamp(lum + jj * jitter * (0.4 + lum), 0, 1);
          }
          if (lum <= floor) continue;
          lum = clamp((lum - floor) / (1 - floor), 0, 1);
          if (gamma !== 1) lum = Math.pow(lum, gamma);
          let ci = Math.round(Math.pow(lum, 0.92) * rmax);
          if (churn > 0) {
            const c = hash2(x + (time * 7 | 0), y, seed + 3);
            if (c < churn * 0.25) ci = Math.round(clamp(ci + (c * 2 - 0.4) * rmax * 0.25, 0, rmax));
          }
          let glyph = ramp[ci];
          if (!glyph || glyph === " ") continue;
          const px = (x + 0.5) * cw + shift, py = (y + 0.5) * chh;
          if (colorMode === "color") {
            const rr = clamp(r * 1.55, 0, 255) | 0, gg = clamp(g * 1.55, 0, 255) | 0, bb = clamp(b * 1.55, 0, 255) | 0;
            // quantize to 5 bits per channel to share fillStyle
            const key = ((rr >> 3) << 10) | ((gg >> 3) << 5) | (bb >> 3);
            let arr = bucketMap.get(key);
            if (!arr) { arr = []; bucketMap.set(key, arr); arr.col = "rgb(" + (rr & 248) + "," + (gg & 248) + "," + (bb & 248) + ")"; }
            arr.push(glyph, px, py);
          } else {
            const p = Math.pow(lum, 0.85);
            const li = Math.round(p * LEVELS);
            buckets[li].push(glyph, px, py);
          }
        }
      }

      ctx.save();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.fillStyle = o.bg || "#000000";
      ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);
      ctx.globalCompositeOperation = "lighter";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.font = (o.fontSize || Math.round(chh * 0.86)) + "px " + (o.font || "'IBM Plex Mono', monospace");

      if (colorMode === "color") {
        bucketMap.forEach(function (arr) {
          ctx.fillStyle = arr.col;
          for (let i = 0; i < arr.length; i += 3) ctx.fillText(arr[i], arr[i + 1], arr[i + 2]);
        });
      } else {
        for (let li = 0; li <= LEVELS; li++) {
          const arr = buckets[li];
          if (!arr.length) continue;
          ctx.fillStyle = lut[li];
          for (let i = 0; i < arr.length; i += 3) ctx.fillText(arr[i], arr[i + 1], arr[i + 2]);
        }
      }
      ctx.restore();

      // cheap bloom: two downscaled additive passes
      if (o.bloom !== 0) {
        const amount = o.bloom == null ? 0.32 : o.bloom;
        const a = this.gctxA, bb = this.gctxB;
        a.setTransform(1, 0, 0, 1, 0, 0);
        a.clearRect(0, 0, this.glowA.width, this.glowA.height);
        a.drawImage(this.canvas, 0, 0, this.glowA.width, this.glowA.height);
        bb.setTransform(1, 0, 0, 1, 0, 0);
        bb.clearRect(0, 0, this.glowB.width, this.glowB.height);
        bb.drawImage(this.glowA, 0, 0, this.glowB.width, this.glowB.height);
        ctx.save();
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.globalCompositeOperation = "lighter";
        ctx.imageSmoothingEnabled = true;
        ctx.globalAlpha = amount * 0.55;
        ctx.drawImage(this.glowA, 0, 0, this.canvas.width, this.canvas.height);
        ctx.globalAlpha = amount * 0.5;
        ctx.drawImage(this.glowB, 0, 0, this.canvas.width, this.canvas.height);
        ctx.restore();
      }

      // fade to black
      if (o.fade > 0) {
        ctx.save();
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.fillStyle = `rgba(0,0,0,${clamp(o.fade, 0, 1)})`;
        ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);
        ctx.restore();
      }
    }

    /* Renders via a draw callback, remembering it for font-load redraws. */
    paint(t, draw, opts) {
      const ctx = this.begin(opts && opts.bg);
      draw(ctx, t, this);
      this.render(Object.assign({ t }, opts));
      this.lastDraw = { t, draw, opts };
    }

    redraw() {
      if (this.lastDraw) {
        const d = this.lastDraw;
        this.paint(d.t, d.draw, d.opts);
      }
    }
  }

  /* ---------------- projection helpers ---------------- */
  function camera(o) {
    return Object.assign({ x: 0, y: 0, z: 0, yaw: 0, pitch: 0, fov: 1.6, roll: 0 }, o || {});
  }

  function project(p, cam, cx, cy) {
    // translate
    let x = p.x - cam.x, y = p.y - cam.y, z = p.z - cam.z;
    // yaw
    const cyaw = Math.cos(cam.yaw), syaw = Math.sin(cam.yaw);
    let x1 = x * cyaw - z * syaw;
    let z1 = x * syaw + z * cyaw;
    // pitch
    const cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
    let y1 = y * cp - z1 * sp;
    let z2 = y * sp + z1 * cp;
    if (z2 < 0.05) return null;
    const s = (cam.fov * Math.min(cx, cy)) / z2;
    return { x: cx + x1 * s, y: cy - y1 * s, z: z2, s };
  }

  window.Ascii = {
    Engine, RAMPS, mulberry32, hash2, hash3, noise2, fbm,
    lerp, clamp, smoothstep, hexToRgb, mixRgb, camera, project,
  };
})();
