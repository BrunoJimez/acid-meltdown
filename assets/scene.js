/* Shared scene shell: engine, narration typing, chapter cards, timeline. */
(function () {
  "use strict";
  const A = window.Ascii;

  const PALETTES = {
    bone: ["#050908", "#7f9a8e", "#eef7ef"],
    amber: ["#0b0703", "#a3702c", "#ffe6b8"],
    ember: ["#0d0302", "#b23a1c", "#ffd9c4"],
    ghost: ["#030a0a", "#3f7d78", "#cfeae3"],
    office: ["#050607", "#6d7f74", "#edf2e4"],
    magenta: ["#0a0308", "#a3255d", "#ffd6e6"],
    acid: ["#060a02", "#6f9c17", "#e6ffb0"],
    blue: ["#02050c", "#33538f", "#d6e4ff"],
  };

  function parse(t) { return parseFloat(t) || 0; }

  function buildNarration(tl, root) {
    root.querySelectorAll(".narr").forEach(function (block) {
      const start = parse(tl.__base + (block.dataset.start || 0));
      const dur = parse(block.dataset.duration || 6);
      tl.fromTo(block, { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power1.out" }, start);
      tl.to(block, { opacity: 0, duration: 0.55, ease: "power1.in" }, start + dur - 0.55);
      let i = 0;
      block.querySelectorAll(".t").forEach(function (line) {
        if (!line.dataset.text) line.dataset.text = line.textContent;
        const text = line.dataset.text;
        line.textContent = "";
        const delay = start + 0.22 + i * 0.30;
        const speed = 42; // characters per second
        const p = { n: 0 };
        tl.fromTo(p, { n: 0 }, {
          n: text.length,
          duration: Math.min(text.length / speed, 2.2),
          ease: "none",
          onUpdate: function () { line.textContent = text.slice(0, Math.round(p.n)); },
          onStart: function () { line.classList.add("typing"); },
          onComplete: function () { line.classList.remove("typing"); line.textContent = text; },
        }, delay);
        i++;
      });
    });
  }

  function mount(cfg) {
    const canvas = document.getElementById("c");
    const eng = new A.Engine(canvas, { cols: cfg.cols || 320, rows: cfg.rows || 90, ss: 2 });
    const W = eng.cols, H = eng.rows;
    const dur = cfg.duration;
    const style = cfg.style || function () { return {}; };
    const draw = cfg.draw;
    const living = cfg.living !== false;

    window.__timelines = window.__timelines || {};
    const tl = gsap.timeline({ paused: true });
    tl.__base = 0;

    if (cfg.narration !== false) buildNarration(tl, document.getElementById("root"));

    const st = { t: 0 };
    tl.fromTo(st, { t: 0 }, {
      t: dur, ease: "none", duration: dur,
      onUpdate: function () {
        const o = Object.assign({
          ramp: "fine", palette: PALETTES.bone, seed: 3,
          jitter: 0.10, bloom: 0.40, bg: "#000000", churn: 0.2,
          floor: 0.030, gamma: 1.0,
        }, style(st.t));
        const t = st.t;
        const framed = living ? function (c, time) {
          // slow handheld camera: drift + breathing zoom, overscanned so edges never show
          const s = 1.10 + 0.050 * Math.sin(time * 0.17) + 0.020 * Math.sin(time * 0.061);
          const dx = Math.sin(time * 0.22) * 14 + Math.sin(time * 0.07 + 1.3) * 9;
          const dy = Math.cos(time * 0.16) * 9 + Math.sin(time * 0.08) * 4;
          const rot = 0.014 * Math.sin(time * 0.13) + 0.006 * Math.sin(time * 0.27);
          c.save();
          c.translate(W / 2, H / 2);
          c.rotate(rot);
          c.scale(s, s);
          c.translate(-W / 2 + dx, -H / 2 + dy);
          draw(c, time);
          c.restore();
          ambient(c, time, W, H, o.palette, (String(cfg.id).length * 13 + String(cfg.id).charCodeAt(0)) | 0);
        } : draw;
        eng.paint(t, framed, o);
      },
    }, 0);

    window.__timelines[cfg.id] = tl;

    const q = new URLSearchParams(location.search);
    const seekT = parseFloat(q.get("t") || "NaN");
    if (!isNaN(seekT)) tl.progress(A.clamp(seekT / dur, 0, 1));
    else tl.progress(0);

    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(function () { tl.progress(tl.progress()); });
    }
    return { eng: eng, tl: tl, W: W, H: H, style: style };
  }

  /* Continuous ambient motion shared by every scene: a dense, full-frame
     ASCII world (cloud strata, parallax terrain, tide of glyphs) plus
     drifting motes, a scan sweep and flicker. Deterministic in t. */
  function ambient(c, t, W, H, palette, seed) {
    const pal = palette || PALETTES.bone;
    seed = seed || 7;
    const M = 26;
    const x0 = -M, y0 = -M, w = W + 2 * M, h = H + 2 * M;
    c.save();

    // ---- sky strata: long horizontal wisps drifting at different speeds
    for (let band = 0; band < 9; band++) {
      const by = y0 + (band / 9) * h * 0.60;
      const sp = 4 + band * 1.5;
      for (let i = 0; i < 130; i++) {
        const bx = ((A.hash2(i, band, seed) * w + t * sp) % w) + x0;
        const yy = by + Math.sin(t * 0.45 + i * 0.8 + band) * 1.8 + (A.hash2(i, band + 3, seed) - 0.5) * 5;
        const v = A.hash2(i, band + 9, seed);
        if (v < 0.42) continue;
        c.fillStyle = hexA(pal[1], 0.16 + v * 0.22);
        c.fillRect(bx, yy, 0.9 + v * 2.0, 0.85);
      }
    }

    // ---- parallax terrain: three scrolling ridges made of dotted halftone
    const horizons = [0.60, 0.68, 0.78];
    for (let L = 0; L < 3; L++) {
      const hz = y0 + horizons[L] * h;
      const sp = 10 + L * 8.0;
      const amp = 14 + L * 14;
      const step = 1.15;
      for (let x = x0; x <= x0 + w; x += step) {
        const u = (x + t * sp) * 0.032;
        const ridge = A.fbm(u, L * 7.3, seed + L, 3);
        const y = hz - ridge * amp + Math.sin(u * 0.8 + t * 0.25) * 2.2;
        const depth = Math.pow((y - hz + amp) / amp, 1.4);
        // dotted body of the ridge
        const n = 5 + L * 3;
        for (let k = 0; k < n; k++) {
          const yy = y + k * 1.5;
          if (yy > y0 + h) break;
          const v = A.hash2(Math.round(x * 2), Math.round(yy * 2), seed + 11 + L);
          if (v < 0.35) continue;
          c.fillStyle = hexA(pal[L === 2 ? 1 : 0], 0.12 + 0.20 * depth * (1 - k / n));
          c.fillRect(x, yy, 0.95, 0.9);
        }
        // bright rim on the ridge line
        const rv = A.hash2(Math.round(x * 3), L, seed + 21);
        if (rv > 0.55) {
          c.fillStyle = hexA(pal[1], 0.20 + 0.25 * rv);
          c.fillRect(x, y, 0.95, 0.8);
        }
      }
    }

    // ---- tide: dense band of short glyphs along the bottom, like a crowd
    for (let row = 0; row < 8; row++) {
      const yy = y0 + h - 2 - row * 2.6;
      const sp = 8 + row * 4.0;
      for (let i = 0; i < 120; i++) {
        const bx = ((A.hash2(i, row, seed + 31) * w + t * sp) % w) + x0;
        const v = A.hash2(i, row + 5, seed + 31);
        if (v < 0.32) continue;
        c.fillStyle = hexA(pal[2], 0.15 + 0.22 * v);
        c.fillRect(bx, yy + Math.sin(t * 1.1 + i) * 0.5, 0.85 + v * 1.2, 0.8);
      }
    }

    // ---- a single slow sweeping ribbon across the frame
    for (let k = -4; k <= 4; k++) {
      const a = 0.05 * (1 - Math.abs(k) / 5);
      c.fillStyle = hexA(pal[2], a);
      c.beginPath();
      for (let x = x0; x <= x0 + w; x += 6) {
        const y = y0 + h * 0.42 + Math.sin(x * 0.021 + t * 0.75) * 16 + Math.sin(x * 0.007 - t * 0.45) * 10 + k;
        if (x === x0) c.moveTo(x, y); else c.lineTo(x, y);
      }
      c.lineWidth = 0.28;
      c.strokeStyle = hexA(pal[2], a);
      c.stroke();
    }

    // drifting dust / embers, two parallax layers
    for (let i = 0; i < 90; i++) {
      const layer = i % 2;
      const sp = layer ? 0.7 : 0.35;
      const x = ((A.hash2(i, 1, 41) * W + t * sp * (0.5 + A.hash2(i, 2, 41))) % (W + 8)) - 4;
      const y = ((A.hash2(i, 3, 41) * H - t * sp * (0.3 + A.hash2(i, 4, 41) * 0.5)) % (H + 8) + H + 8) % (H + 8) - 4;
      const a = (layer ? 0.10 : 0.05) + 0.10 * A.hash2(i, 5, 41) * (0.5 + 0.5 * Math.sin(t * 1.3 + i));
      c.fillStyle = hexA(pal[layer ? 2 : 1], a);
      c.fillRect(x, y, 0.18, 0.18 + A.hash2(i, 6, 41) * 0.3);
    }
    // scan sweep
    const period = 9;
    const ph = (t % period) / period;
    const sy = ph * (H + 30) - 15;
    for (let k = -5; k <= 5; k++) {
      const a = 0.035 * (1 - Math.abs(k) / 6) * Math.sin(ph * Math.PI);
      c.fillStyle = hexA(pal[2], a);
      c.fillRect(0, sy + k, W, 0.7);
    }
    // rare flicker glyphs
    const step = Math.floor(t * 8);
    for (let i = 0; i < 6; i++) {
      const h = A.hash2(i, step, 43);
      if (h < 0.72) continue;
      const x = A.hash2(i, step + 1, 43) * W, y = A.hash2(i, step + 2, 43) * H;
      c.fillStyle = hexA(pal[2], 0.12 + 0.2 * (h - 0.72));
      c.fillRect(x, y, 0.3, 0.3);
    }
    // parallax glyph streams - the classic living-ASCII texture
    if (window.Kit) {
      const ramp = ".:;+*#@";
      const gstep = Math.floor(t * 6);
      for (let i = 0; i < 130; i++) {
        const col = Math.floor(A.hash2(i, 1, 51 + seed) * W);
        const speed = 6 + 20 * A.hash2(i, 2, 51 + seed);
        const span = H + 24;
        const y = ((A.hash2(i, 3, 51 + seed) * span + t * speed) % span) - 12;
        const ch = ramp[Math.floor(A.hash2(i, gstep, 51 + seed) * ramp.length)] || ".";
        const a = 0.10 + 0.22 * A.hash2(i, 4, 51 + seed);
        Kit.stampText(c, ch, col, y, 0.42, 0.6, hexA(pal[2], a));
        if (y > 8) Kit.stampText(c, ch, col, y - 8, 0.34, 0.5, hexA(pal[1], a * 0.7));
        if (y > 16) Kit.stampText(c, ch, col, y - 16, 0.28, 0.42, hexA(pal[0], a * 0.9));
      }
    }
    c.restore();
  }

  function hexA(hex, a) {
    const n = A.hexToRgb(hex);
    return "rgba(" + n[0] + "," + n[1] + "," + n[2] + "," + A.clamp(a, 0, 1).toFixed(3) + ")";
  }

  /* Chapter card: number + title stamped, with a thin rule.
     Returns alpha so the scene can dim behind it. */
  function chapterCard(c, t, W, H, num, title, opt) {
    opt = opt || {};
    const t0 = opt.in == null ? 0.4 : opt.in;
    const t1 = opt.out == null ? 3.4 : opt.out;
    const a = A.smoothstep(t0, t0 + 0.5, t) * (1 - A.smoothstep(t1, t1 + 0.6, t));
    if (a <= 0.001) return 0;
    c.save();
    c.globalAlpha = a;
    const y = opt.y || H * 0.30;
    const sc = opt.scale || 2;
    const cx = W / 2;
    const tw = Kit.measure(title, sc);
    const col = opt.color || "#eafff4";
    const dim = opt.dim || "#cfeae0";
    // dark plate so the card reads over a busy frame
    c.fillStyle = "rgba(0,0,0,0.62)";
    c.fillRect(cx - tw / 2 - 16, y - 20, tw + 32, 64 + (opt.scale || 2) * 2);
    // numeral
    Kit.stampText(c, num, cx - Kit.measure(num, sc * 2) / 2, y - 26, sc * 2, sc * 2, col);
    // rule
    c.fillStyle = "rgba(220,255,240,0.55)";
    c.fillRect(cx - 60, y + 8, 120, 0.22);
    // title
    Kit.stampText(c, title, cx - tw / 2, y + 14, sc, sc, dim);
    c.restore();
    return a;
  }

  window.Scene = { mount: mount, chapterCard: chapterCard, PALETTES: PALETTES };
})();
