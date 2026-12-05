"""Build ``generate.html`` - a procedural Nitro Type loot designer.

The page draws a spritesheet on a canvas, turns it into PIXI textures and feeds a
generated nt-animator composition, so the result is a real animation (spinning
wheels, emitting particles, twinkling doodads) rather than a static drawing.

Everything is inlined except ``nt-animator.js``, so the page runs from ``file://``.
"""

from __future__ import annotations

from pathlib import Path

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>nt-track-py - loot designer</title>
<style>
  :root {
    --bg: #0b0e17; --panel: #141a26; --line: #2a3142; --text: #e8ecf4; --muted: #9fb3c8;
    --accent: #4fd1c5;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; background: var(--bg); color: var(--text);
    font: 14px/1.45 system-ui, -apple-system, Segoe UI, sans-serif; overflow: hidden; }
  #app { display: flex; height: 100%; }
  #panel { width: 320px; flex: 0 0 320px; background: var(--panel); border-right: 1px solid var(--line);
    padding: 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; }
  #stage { position: relative; flex: 1 1 auto; min-width: 0; }
  #stage canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
  h1 { font-size: 15px; margin: 0 0 2px; letter-spacing: 0.02em; }
  .sub { color: var(--muted); font-size: 12px; margin: 0 0 4px; }
  label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
  select, input[type=text], input[type=number] {
    width: 100%; background: #0f1420; color: var(--text); border: 1px solid var(--line);
    border-radius: 8px; padding: 8px 10px; font: inherit; }
  input[type=range] { width: 100%; accent-color: var(--accent); }
  .row { display: flex; gap: 8px; }
  .row > * { flex: 1 1 0; }
  button {
    background: #1b2333; color: var(--text); border: 1px solid var(--line); border-radius: 8px;
    padding: 9px 12px; font: inherit; cursor: pointer; transition: background 0.12s, border-color 0.12s;
  }
  button:hover { background: #232d42; border-color: #3a465e; }
  button.primary { background: var(--accent); border-color: var(--accent); color: #06231f; font-weight: 600; }
  button.primary:hover { background: #6fe3d7; }
  .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .swatch { display: flex; gap: 6px; margin-top: 6px; }
  .swatch i { width: 22px; height: 22px; border-radius: 6px; border: 1px solid rgba(255,255,255,0.15); }
  #hud { position: absolute; left: 18px; top: 14px; color: var(--muted); font-size: 12px;
    pointer-events: none; text-shadow: 0 1px 3px rgba(0,0,0,0.6); }
  #hud b { color: var(--text); font-weight: 600; }
  .hint { color: var(--muted); font-size: 11px; }
  .sep { height: 1px; background: var(--line); margin: 4px 0; }
</style>
</head>
<body>
<div id="app">
  <div id="panel">
    <div>
      <h1>nt-track-py &middot; loot designer</h1>
      <p class="sub">Procedural cars, trails, nametags, nitros and doodads &mdash; animated with nt-animator.</p>
    </div>

    <div>
      <label for="type">Type</label>
      <select id="type">
        <option value="car">Car</option>
        <option value="trail">Trail</option>
        <option value="nametag">Nametag</option>
        <option value="nitro">Nitro</option>
        <option value="doodad">Doodad</option>
      </select>
    </div>

    <div id="nameRow">
      <label for="name">Name</label>
      <input id="name" type="text" maxlength="22" value="Slidr" />
    </div>

    <div>
      <label for="seed">Seed</label>
      <div class="row">
        <input id="seed" type="number" value="1337" />
        <button id="dice" title="Random seed">&#9861;</button>
      </div>
    </div>

    <div>
      <label for="hue">Hue <span id="hueVal">190</span></label>
      <input id="hue" type="range" min="0" max="360" value="190" />
      <div class="swatch" id="swatch"></div>
    </div>

    <div class="sep"></div>

    <button id="generate" class="primary">Generate</button>

    <div class="grid2">
      <button id="dlPng">PNG</button>
      <button id="dlJson">JSON</button>
    </div>
    <button id="dlHtml">Download standalone HTML</button>

    <p class="hint">Every design is a real nt-animator composition: the spritesheet is drawn at
      runtime, sliced into textures and animated (wheels, particles, twinkles).</p>
  </div>

  <div id="stage">
    <div id="hud"><b>car</b> &middot; seed 1337</div>
  </div>
</div>

<script>
window.module = window.module || { exports: {} };
window.require = window.require || function (id) {
  if (id === "url") {
    return {
      parse: function (u) { return { protocol: "", host: "", pathname: String(u), hash: "", search: "", query: {} }; },
      format: function (o) { return String((o && o.pathname) || ""); },
      resolve: function (a, b) { return String(b); }
    };
  }
  return {};
};
</script>
<script src="nt-animator.js"></script>
<script>window.NT_ANIMATOR = window.module.exports;</script>
<script>
(function () {
  "use strict";

  var NT = window.NT_ANIMATOR;
  var PIXI = NT.PIXI;
  var STANDALONE_T = __STANDALONE__;

  // ---------------------------------------------------------------- utils
  function rng(seed) {
    var a = seed >>> 0;
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function hsl(h, s, l, a) {
    h = ((h % 360) + 360) % 360;
    return "hsla(" + h.toFixed(1) + "," + s + "%," + l + "%," + (a === undefined ? 1 : a) + ")";
  }

  function palette(hue, rand) {
    var h = hue + (rand() - 0.5) * 14;
    var accent = h + 150 + rand() * 40;
    return {
      hue: h,
      body: hsl(h, 72, 52),
      bodyLight: hsl(h, 78, 66),
      bodyDark: hsl(h, 60, 30),
      accent: hsl(accent, 88, 60),
      accentSoft: hsl(accent, 90, 70, 0.55),
      glow: hsl(accent, 95, 62),
      ink: hsl(h, 40, 12),
      glass: hsl(h + 12, 60, 78, 0.85)
    };
  }

  function roundRect(g, x, y, w, h, r) {
    r = Math.min(r, w / 2, h / 2);
    g.beginPath();
    g.moveTo(x + r, y);
    g.arcTo(x + w, y, x + w, y + h, r);
    g.arcTo(x + w, y + h, x, y + h, r);
    g.arcTo(x, y + h, x, y, r);
    g.arcTo(x, y, x + w, y, r);
    g.closePath();
  }

  function radial(g, x, y, r, stops) {
    var grad = g.createRadialGradient(x, y, 0, x, y, r);
    for (var i = 0; i < stops.length; i++) grad.addColorStop(stops[i][0], stops[i][1]);
    return grad;
  }

  function makeCanvas(w, h) {
    var c = document.createElement("canvas");
    c.width = Math.max(1, Math.ceil(w));
    c.height = Math.max(1, Math.ceil(h));
    return c;
  }

  // ------------------------------------------------------------- painters
  // Every painter draws into a box of (w, h) at the origin.

  function paintCarBody(g, w, h, pal) {
    var x0 = w * 0.03, x1 = w * 0.97, yb = h * 0.80;

    // main silhouette
    g.beginPath();
    g.moveTo(x0, yb);
    g.lineTo(x0, h * 0.56);
    g.quadraticCurveTo(w * 0.09, h * 0.44, w * 0.21, h * 0.41);
    g.quadraticCurveTo(w * 0.29, h * 0.15, w * 0.42, h * 0.13);
    g.lineTo(w * 0.61, h * 0.13);
    g.quadraticCurveTo(w * 0.73, h * 0.15, w * 0.80, h * 0.41);
    g.quadraticCurveTo(w * 0.92, h * 0.45, x1, h * 0.57);
    g.lineTo(x1, yb);
    g.closePath();

    var grad = g.createLinearGradient(0, h * 0.1, 0, yb);
    grad.addColorStop(0, pal.bodyLight);
    grad.addColorStop(0.45, pal.body);
    grad.addColorStop(1, pal.bodyDark);
    g.fillStyle = grad;
    g.fill();

    // lower skirt
    g.save();
    g.clip();
    g.fillStyle = "rgba(0,0,0,0.28)";
    g.fillRect(0, h * 0.70, w, h * 0.14);
    // accent stripe
    g.fillStyle = pal.accent;
    g.fillRect(0, h * 0.52, w, h * 0.055);
    g.fillStyle = "rgba(255,255,255,0.35)";
    g.fillRect(0, h * 0.505, w, h * 0.012);
    // top highlight
    var hl = g.createLinearGradient(0, h * 0.1, 0, h * 0.34);
    hl.addColorStop(0, "rgba(255,255,255,0.55)");
    hl.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = hl;
    g.fillRect(0, h * 0.08, w, h * 0.28);
    g.restore();

    // cabin glass
    g.beginPath();
    g.moveTo(w * 0.27, h * 0.40);
    g.quadraticCurveTo(w * 0.32, h * 0.19, w * 0.43, h * 0.18);
    g.lineTo(w * 0.60, h * 0.18);
    g.quadraticCurveTo(w * 0.69, h * 0.20, w * 0.74, h * 0.40);
    g.closePath();
    var glass = g.createLinearGradient(w * 0.3, h * 0.18, w * 0.6, h * 0.42);
    glass.addColorStop(0, pal.glass);
    glass.addColorStop(0.5, "rgba(20,30,45,0.92)");
    glass.addColorStop(1, "rgba(10,16,26,0.95)");
    g.fillStyle = glass;
    g.fill();
    g.strokeStyle = "rgba(255,255,255,0.25)";
    g.lineWidth = Math.max(1, w * 0.006);
    g.stroke();

    // lights
    g.fillStyle = "rgba(255,246,200,0.95)";
    g.beginPath();
    g.ellipse(w * 0.93, h * 0.62, w * 0.035, h * 0.05, 0, 0, Math.PI * 2);
    g.fill();
    g.fillStyle = "rgba(255,80,80,0.9)";
    g.beginPath();
    g.ellipse(w * 0.06, h * 0.62, w * 0.028, h * 0.045, 0, 0, Math.PI * 2);
    g.fill();

    // outline
    g.strokeStyle = "rgba(0,0,0,0.35)";
    g.lineWidth = Math.max(1, w * 0.008);
    g.stroke();
  }

  function paintWheel(g, s, pal) {
    var c = s / 2, r = s * 0.46;
    g.fillStyle = "#0d1017";
    g.beginPath(); g.arc(c, c, r, 0, Math.PI * 2); g.fill();

    g.fillStyle = "#1d2330";
    g.beginPath(); g.arc(c, c, r * 0.82, 0, Math.PI * 2); g.fill();

    var rim = g.createRadialGradient(c, c, 0, c, c, r * 0.62);
    rim.addColorStop(0, "#f2f5fa");
    rim.addColorStop(0.6, "#b9c2d0");
    rim.addColorStop(1, "#6d7686");
    g.fillStyle = rim;
    g.beginPath(); g.arc(c, c, r * 0.6, 0, Math.PI * 2); g.fill();

    g.strokeStyle = "rgba(30,36,48,0.85)";
    g.lineWidth = Math.max(1.5, s * 0.05);
    for (var i = 0; i < 5; i++) {
      var a = (i / 5) * Math.PI * 2;
      g.beginPath();
      g.moveTo(c + Math.cos(a) * r * 0.14, c + Math.sin(a) * r * 0.14);
      g.lineTo(c + Math.cos(a) * r * 0.52, c + Math.sin(a) * r * 0.52);
      g.stroke();
    }

    g.fillStyle = pal.accent;
    g.beginPath(); g.arc(c, c, r * 0.16, 0, Math.PI * 2); g.fill();
  }

  function paintShadow(g, w, h) {
    var grad = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    grad.addColorStop(0, "rgba(0,0,0,0.55)");
    grad.addColorStop(0.55, "rgba(0,0,0,0.28)");
    grad.addColorStop(1, "rgba(0,0,0,0)");
    g.save();
    g.translate(w / 2, h / 2);
    g.scale(1, h / w);
    g.translate(-w / 2, -w / 2);
    g.fillStyle = grad;
    g.fillRect(0, 0, w, w);
    g.restore();
  }

  function paintGlow(g, s, color) {
    g.fillStyle = radial(g, s / 2, s / 2, s / 2, [
      [0, "rgba(255,255,255,0.95)"],
      [0.25, color],
      [1, "rgba(0,0,0,0)"]
    ]);
    g.fillRect(0, 0, s, s);
  }

  function paintParticle(g, s, color, soft) {
    var c = s / 2;
    g.fillStyle = radial(g, c, c, c, [
      [0, "rgba(255,255,255," + (soft ? 0.75 : 1) + ")"],
      [0.35, color],
      [1, "rgba(0,0,0,0)"]
    ]);
    g.beginPath(); g.arc(c, c, c, 0, Math.PI * 2); g.fill();
  }

  function paintStar(g, s, color) {
    var c = s / 2, R = c * 0.95, r = c * 0.34;
    g.beginPath();
    for (var i = 0; i < 8; i++) {
      var a = (i / 8) * Math.PI * 2 - Math.PI / 2;
      var rad = i % 2 === 0 ? R : r;
      if (i === 0) g.moveTo(c + Math.cos(a) * rad, c + Math.sin(a) * rad);
      else g.lineTo(c + Math.cos(a) * rad, c + Math.sin(a) * rad);
    }
    g.closePath();
    g.fillStyle = radial(g, c, c, R, [
      [0, "rgba(255,255,255,0.95)"],
      [0.4, color],
      [1, "rgba(0,0,0,0)"]
    ]);
    g.fill();
  }

  function paintPlate(g, w, h, pal, rand) {
    var r = h * 0.28;
    roundRect(g, 2, 2, w - 4, h - 4, r);
    var grad = g.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, pal.bodyLight);
    grad.addColorStop(0.5, pal.body);
    grad.addColorStop(1, pal.bodyDark);
    g.fillStyle = grad;
    g.fill();

    g.save();
    g.clip();
    var sheen = g.createLinearGradient(0, 0, w, h);
    sheen.addColorStop(0, "rgba(255,255,255,0.35)");
    sheen.addColorStop(0.4, "rgba(255,255,255,0.05)");
    sheen.addColorStop(1, "rgba(255,255,255,0.18)");
    g.fillStyle = sheen;
    g.fillRect(0, 0, w, h);
    // corner studs
    g.fillStyle = pal.accent;
    for (var i = 0; i < 4; i++) {
      var sx = (i % 2 === 0) ? h * 0.32 : w - h * 0.32;
      var sy = (i < 2) ? h * 0.3 : h - h * 0.3;
      g.beginPath(); g.arc(sx, sy, h * 0.06, 0, Math.PI * 2); g.fill();
    }
    g.restore();

    roundRect(g, 2, 2, w - 4, h - 4, r);
    g.strokeStyle = pal.accent;
    g.lineWidth = Math.max(2, h * 0.03);
    g.stroke();
    roundRect(g, h * 0.06, h * 0.06, w - h * 0.12, h - h * 0.12, r * 0.8);
    g.strokeStyle = "rgba(255,255,255,0.35)";
    g.lineWidth = Math.max(1, h * 0.012);
    g.stroke();
  }

  function paintName(g, w, h, text, pal) {
    var size = Math.floor(h * 0.62);
    g.font = "italic 800 " + size + "px system-ui, -apple-system, Segoe UI, sans-serif";
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.lineJoin = "round";
    g.strokeStyle = "rgba(0,0,0,0.55)";
    g.lineWidth = Math.max(3, size * 0.16);
    g.strokeText(text, w / 2, h / 2);
    var grad = g.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, "#ffffff");
    grad.addColorStop(0.55, "#f0f4ff");
    grad.addColorStop(1, pal.accentSoft);
    g.fillStyle = grad;
    g.fillText(text, w / 2, h / 2);
  }

  function paintFlame(g, w, h, color) {
    g.beginPath();
    g.moveTo(w * 0.5, 0);
    g.quadraticCurveTo(w * 0.95, h * 0.45, w * 0.5, h);
    g.quadraticCurveTo(w * 0.05, h * 0.45, w * 0.5, 0);
    g.closePath();
    var grad = g.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, "rgba(255,255,255,0.95)");
    grad.addColorStop(0.35, color);
    grad.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = grad;
    g.fill();
  }

  function paintLaurel(g, s, color) {
    g.strokeStyle = color;
    g.lineWidth = Math.max(2, s * 0.06);
    g.beginPath();
    g.arc(s * 0.5, s * 0.55, s * 0.34, Math.PI * 0.15, Math.PI * 0.85, true);
    g.stroke();
    g.fillStyle = color;
    for (var i = 0; i < 5; i++) {
      var t = i / 4;
      var a = Math.PI * (0.2 + t * 0.6);
      var x = s * 0.5 + Math.cos(a) * s * 0.34;
      var y = s * 0.55 - Math.sin(a) * s * 0.34;
      g.save();
      g.translate(x, y);
      g.rotate(a - Math.PI / 2);
      g.beginPath();
      g.ellipse(0, 0, s * 0.05, s * 0.1, 0, 0, Math.PI * 2);
      g.fill();
      g.restore();
    }
  }

  function paintBubble(g, s, color) {
    g.strokeStyle = color;
    g.lineWidth = Math.max(1.5, s * 0.07);
    g.beginPath(); g.arc(s / 2, s / 2, s * 0.4, 0, Math.PI * 2); g.stroke();
    g.fillStyle = "rgba(255,255,255,0.55)";
    g.beginPath(); g.arc(s * 0.38, s * 0.36, s * 0.09, 0, Math.PI * 2); g.fill();
  }

  // ------------------------------------------------------------ sheet pack
  function Sheet(width) {
    this.width = width || 1024;
    this.canvas = makeCanvas(this.width, 1);
    this.g = this.canvas.getContext("2d");
    this.frames = {};
    this.x = 1;
    this.y = 1;
    this.rowH = 0;
  }

  Sheet.prototype.add = function (name, w, h, painter) {
    w = Math.ceil(w); h = Math.ceil(h);
    if (this.x + w + 1 > this.width) {
      this.x = 1;
      this.y += this.rowH + 1;
      this.rowH = 0;
    }
    var c = makeCanvas(w, h);
    painter(c.getContext("2d"), w, h);
    this.g.drawImage(c, this.x, this.y);
    this.frames[name] = [this.x, this.y, w, h];
    this.x += w + 1;
    this.rowH = Math.max(this.rowH, h);
    var need = this.y + this.rowH + 1;
    if (need > this.canvas.height) {
      this.canvas.height = need;
      this.g = this.canvas.getContext("2d");
    }
    return this;
  };

  // --------------------------------------------------------- compositions
  // Coordinates are in spritesheet pixels; sprites are positioned by top-left.

  function buildCar(sheet, pal, rand) {
    var W = 340, H = 150;
    sheet.add("base", W, H, function (g, w, h) { paintCarBody(g, w, h, pal); });
    sheet.add("wheel", 72, 72, function (g, w) { paintWheel(g, w, pal); });
    sheet.add("shadow", 300, 70, function (g, w, h) { paintShadow(g, w, h); });
    sheet.add("glow", 96, 96, function (g, w) { paintGlow(g, w, pal.accentSoft); });

    var wheelY = H * 0.60, wheelX = W * 0.26;
    return {
      type: "car",
      compose: [
        { type: "sprite", image: "glow", props: { x: W * 0.5 - 48, y: H * 0.5 - 48, alpha: 0.55, blend: "add" } },
        { type: "sprite", image: "shadow", props: { x: W * 0.5 - 150, y: H * 0.72, alpha: 0.85 } },
        { type: "group", compose: [
            { type: "sprite", image: "wheel", props: { x: wheelX - 36, y: wheelY - 36, rotation: [":mod", { of: 360 }, { scale: 9 }] } },
            { type: "sprite", image: "wheel", props: { x: W - wheelX - 36, y: wheelY - 36, rotation: [":mod", { of: 360 }, { scale: 9 }, "invert"] } }
        ] },
        { type: "sprite", image: "base", props: { x: 0, y: 0 } }
      ]
    };
  }

  function buildTrail(sheet, pal, rand) {
    var tints = [pal.accent, pal.glow, "#ffffff"];
    for (var i = 0; i < 3; i++) {
      sheet.add("p" + i, 48, 48, (function (t) {
        return function (g, w) { paintParticle(g, w, t, i === 2); };
      })(tints[i]));
    }
    sheet.add("star", 40, 40, function (g, w) { paintStar(g, w, pal.accent); });

    var emit = {
      blend: "add",
      randomFlip: "any",
      duration: 0,
      freq: 12 + Math.floor(rand() * 10),
      max: 40,
      life: [0.5, 1.1],
      speed: [60, 260],
      scale: [0.25, 1.1],
      alpha: [1, 1, 0],
      dir: [160, 200],
      pos: { x: 0, y: 0 }
    };

    return {
      type: "trail",
      compose: [
        { type: "emitter", images: ["p0", "p1", "p2"], props: { x: 40, y: 24 }, emit: emit },
        { type: "sprite", image: "star", props: { x: 20, y: 4, blend: "add", scale: 1.1,
            rotation: [":mod", { of: 360 }, { scale: 0.02 }] } }
      ]
    };
  }

  function buildNametag(sheet, pal, rand, name) {
    var PW = 520, PH = 150;
    sheet.add("plate", PW, PH, function (g, w, h) { paintPlate(g, w, h, pal, rand); });
    var text = (name || "Slidr").slice(0, 22);
    var g0 = makeCanvas(10, 10).getContext("2d");
    g0.font = "italic 800 90px system-ui, sans-serif";
    var tw = Math.ceil(g0.measureText(text).width) + 40;
    var TH = 120;
    sheet.add("text", tw, TH, function (g, w, h) { paintName(g, w, h, text, pal); });
    sheet.add("spark", 36, 36, function (g, w) { paintStar(g, w, pal.accent); });

    return {
      type: "namecard",
      compose: [
        { type: "sprite", image: "plate", props: { x: 0, y: 0 } },
        { type: "sprite", image: "text", props: { x: (PW - tw) / 2, y: (PH - TH) / 2 } },
        { type: "emitter", images: ["spark"], props: { x: PW * 0.5, y: 0 },
          emit: { blend: "add", freq: 26, max: 14, life: [0.5, 0.9], speed: [20, 70],
                  scale: [0.2, 0.7], alpha: [1, 0], dir: [0, 360], pos: { x: 0, y: 0 } } }
      ]
    };
  }

  function buildNitro(sheet, pal, rand) {
    sheet.add("core", 120, 120, function (g, w) { paintGlow(g, w, pal.glow); });
    sheet.add("f0", 56, 96, function (g, w, h) { paintFlame(g, w, h, pal.accent); });
    sheet.add("f1", 56, 96, function (g, w, h) { paintFlame(g, w, h, pal.bodyLight); });

    return {
      type: "nitro",
      compose: [
        { type: "sprite", image: "core", props: { x: -60, y: -60, alpha: 0.9, blend: "add",
            scale: [":cos", { min: 0.9 }, { max: 1.15 }, { scale: 0.05 }] } },
        { type: "emitter", images: ["f0", "f1"], auto: true,
          props: { x: 0, y: 0 },
          emit: { blend: "add", freq: 9, max: 26, life: [0.35, 0.7], speed: [120, 320],
                  scale: [0.4, 1.2], alpha: [1, 1, 0], dir: [170, 190],
                  startRotation: 180, rect: [0, 26], pos: { x: 0, y: 0 } } }
      ]
    };
  }

  function buildDoodad(sheet, pal, rand) {
    var tints = [pal.accent, "#ffd76e", "#ff8fb1", "#8ef0c8"];
    for (var i = 0; i < 4; i++) {
      sheet.add("s" + i, 64, 64, (function (t) {
        return function (g, w) { paintStar(g, w, t); };
      })(tints[i]));
    }
    sheet.add("laurel", 72, 72, function (g, w) { paintLaurel(g, w, pal.accent); });
    sheet.add("bubble", 40, 40, function (g, w) { paintBubble(g, w, pal.accentSoft); });

    var levels = [
      { doodad: 1, sprites: [["s0", -30, -10, 0.7]] },
      { doodad: 2, sprites: [["laurel", -36, 6, 0.8], ["s0", 22, -18, 0.7]] },
      { doodad: 3, sprites: [["laurel", -36, 6, 0.8], ["s1", 26, -20, 0.8], ["bubble", -10, -34, 0.9]] },
      { doodad: 4, sprites: [["laurel", -40, 8, 0.9], ["s1", 30, -24, 0.9], ["s2", -18, -38, 0.8], ["bubble", 6, -30, 1]] },
      { doodad: 5, sprites: [["laurel", -44, 10, 1], ["s1", 34, -28, 1], ["s2", -22, -42, 0.9],
                             ["s3", 12, -46, 0.9], ["bubble", -2, -30, 1.1], ["bubble", 24, -8, 0.8]] }
    ];

    var compose = [];
    for (var i = 0; i < levels.length; i++) {
      var lvl = levels[i];
      var children = [];
      for (var j = 0; j < lvl.sprites.length; j++) {
        var s = lvl.sprites[j];
        var size = s[3] === undefined ? 1 : s[3];
        children.push({
          type: "sprite",
          image: s[0],
          props: {
            x: s[1], y: s[2], scale: size,
            rotation: [":sin", { min: -12 }, { max: 12 }, { scale: 0.02 + j * 0.004 }],
            alpha: [":cos", { min: 0.55 }, { max: 1 }, { scale: 0.03 + j * 0.005 }]
          }
        });
      }
      compose.push({ type: "group", doodad: [":eq", lvl.doodad], compose: children });
    }

    return { type: "doodad", compose: compose };
  }

  // ------------------------------------------------------------- generator
  var BUILDERS = {
    car: buildCar,
    trail: buildTrail,
    nametag: buildNametag,
    nitro: buildNitro,
    doodad: buildDoodad
  };

  function generate(type, seed, hue, name) {
    var rand = rng(seed);
    var pal = palette(hue, rand);
    var sheet = new Sheet(1024);
    var comp = BUILDERS[type](sheet, pal, rand, name);

    // grow the canvas to the packed height
    var height = sheet.canvas.height;
    var packed = makeCanvas(sheet.width, height);
    packed.getContext("2d").drawImage(sheet.canvas, 0, 0);

    return {
      type: type,
      seed: seed,
      hue: hue,
      name: name,
      palette: pal,
      composition: comp,
      frames: sheet.frames,
      canvas: packed,
      key: type + "_" + (seed >>> 0).toString(36)
    };
  }

  // --------------------------------------------------------------- preview
  var host = document.getElementById("stage");
  var hud = document.getElementById("hud");
  var renderer = null;
  var stage = null;
  var animator = null;
  var current = null;
  var currentSheet = null;
  var loadToken = 0;
  var W = 1, H = 1, DPR = 1;

  stage = new PIXI.Container();
  stage.movement = 0.56;
  stage.base_speed = 0.56;
  stage.normalized_pointer_x = 0.5;
  stage.normalized_pointer_y = 0.5;
  stage.center_normalized_pointer_x = 0;
  stage.center_normalized_pointer_y = 0;
  stage.current_pointer_x = 0;
  stage.current_pointer_y = 0;

  animator = new NT.Animator({ version: "1", cars: {}, trails: {}, nitros: {}, nametags: {}, doodads: {}, spritesheets: {} }, {
    baseUrl: "", seed: 1, animationUpdateFrequency: 1, emitterUpdateFrequency: 1
  });

  function createRenderer() {
    var opts = { width: W, height: H, transparent: true, antialias: true, resolution: DPR, autoDensity: true };
    try {
      if (PIXI.utils && PIXI.utils.isWebGLSupported && PIXI.utils.isWebGLSupported()) return new PIXI.Renderer(opts);
    } catch (err) { /* fall through */ }
    try { return new PIXI.CanvasRenderer(opts); } catch (err) { return null; }
  }

  function resize() {
    W = host.clientWidth || window.innerWidth || 800;
    H = host.clientHeight || window.innerHeight || 600;
    DPR = Math.max(1, window.devicePixelRatio || 1);
    if (!renderer) {
      renderer = createRenderer();
      if (!renderer) { hud.textContent = "no renderer available"; return; }
      renderer.view.style.cssText = "position:absolute;inset:0;width:100%;height:100%;display:block;";
      host.appendChild(renderer.view);
    }
    renderer.resize(W, H);
    layout();
  }

  function layout() {
    if (!current) return;
    var b = current.getLocalBounds();
    if (!b || b.width <= 0 || b.height <= 0) {
      current.scale.set(1);
      current.x = W * 0.5;
      current.y = H * 0.5;
      return;
    }
    var pad = Math.min(140, Math.min(W, H) * 0.16);
    var s = Math.min((W - pad * 2) / b.width, (H - pad * 2) / b.height);
    current.scale.set(s);
    current.x = W / 2 - (b.x + b.width / 2) * s;
    current.y = H / 2 - (b.y + b.height / 2) * s;
  }

  window.addEventListener("resize", resize);
  window.addEventListener("mousemove", function (e) {
    var r = renderer ? renderer.view.getBoundingClientRect() : { left: 0, top: 0, width: W, height: H };
    var nx = Math.max(0, Math.min(1, (e.clientX - r.left) / Math.max(1, r.width)));
    var ny = Math.max(0, Math.min(1, (e.clientY - r.top) / Math.max(1, r.height)));
    stage.normalized_pointer_x = nx;
    stage.normalized_pointer_y = ny;
    stage.center_normalized_pointer_x = 2 * nx - 1;
    stage.center_normalized_pointer_y = 2 * ny - 1;
    stage.current_pointer_x = nx * W;
    stage.current_pointer_y = ny * H;
  }, { passive: true });

  var last = 0;
  function frame(now) {
    var dt = last ? Math.min(2, Math.max(0.1, (now - last) / 16.6667)) : 1;
    last = now;
    if (current && typeof current.update === "function") current.update(dt);
    if (renderer) renderer.render(stage);
    requestAnimationFrame(frame);
  }

  function clearSheet() {
    if (!currentSheet) return;
    for (var i = 0; i < currentSheet.textures.length; i++) {
      try { currentSheet.textures[i].destroy(false); } catch (err) { }
    }
    try { currentSheet.base.destroy(); } catch (err) { }
    currentSheet = null;
  }

  function disposeCurrent() {
    if (!current) return;
    try { stage.removeChild(current); } catch (err) { }
    try { if (current.dispose) current.dispose(); } catch (err) { }
    try { current.destroy({ children: true }); } catch (err) { }
    current = null;
    clearSheet();
  }

  function installSheet(sheetId, canvas, frames) {
    var base = new PIXI.BaseTexture(canvas);
    var sheet = { hasPng: true, hasJpg: false, __initialized__: true };
    var textures = [];
    for (var name in frames) {
      var f = frames[name];
      var tex = new PIXI.Texture(base, new PIXI.Rectangle(f[0], f[1], f[2], f[3]));
      tex.identity = name;
      sheet[name] = tex;
      textures.push(tex);
    }
    animator.manifest.spritesheets[sheetId] = sheet;
    currentSheet = { base: base, textures: textures };
  }

  function show(design) {
    var token = ++loadToken;
    disposeCurrent();

    var sheetId = design.type + "/" + design.key;
    animator.manifest[design.type] = animator.manifest[design.type] || {};
    animator.manifest[design.type][design.key] = design.composition;
    installSheet(sheetId, design.canvas, design.frames);

    stage.movement = (design.type === "trail" || design.type === "nitro") ? 0.72 : 0.56;
    stage.base_speed = stage.movement;

    animator.create(sheetId).then(function (displayObject) {
      if (token !== loadToken) {
        try { displayObject.destroy({ children: true }); } catch (err) { }
        return;
      }
      if (design.type === "doodad") applyLevel(displayObject, 1);
      current = displayObject;
      stage.addChild(current);
      layout();
      hud.innerHTML = "<b>" + design.type + "</b> &middot; seed " + design.seed +
        " &middot; hue " + design.hue + (design.name ? " &middot; " + escapeHtml(design.name) : "");
      paintSwatch(design.palette);
    }).catch(function (err) {
      hud.textContent = "failed to compose: " + err;
    });
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  // doodad tiers ---------------------------------------------------------
  var PREDICATES = {
    ":eq": function (v, t) { return v === t; },
    ":gte": function (v, t) { return v >= t; },
    ":gt": function (v, t) { return v > t; },
    ":lte": function (v, t) { return v <= t; },
    ":lt": function (v, t) { return v < t; },
    ":mod": function (v, t) { return v % t === 0; },
    ":even": function (v) { return v % 2 === 0; },
    ":odd": function (v) { return v % 2 !== 0; }
  };

  function matchesSpec(spec, value) {
    if (!Array.isArray(spec) || !spec.length) return true;
    var name = spec[0];
    if (typeof name !== "string") return true;
    var key = name.toLowerCase();
    key = key === "only" ? ":eq" : key.charAt(0) === ":" ? key : ":" + key;
    var pred = PREDICATES[key];
    if (typeof pred !== "function") return true;
    var targets = spec.slice(1).map(Number);
    if (!targets.length) return !!pred(value);
    return targets.some(function (t) { return pred(value, t); });
  }

  function applyLevel(displayObject, level) {
    var doomed = [];
    (function walk(list) {
      for (var i = list.length - 1; i >= 0; i--) {
        var node = list[i];
        if (!node) continue;
        var cfg = node.config || {};
        if (matchesSpec(cfg.doodad, level) && matchesSpec(cfg.tier, level)) {
          if (node.children && node.children.length) walk(node.children);
        } else {
          node.visible = false;
          doomed.push(node);
        }
      }
    })(displayObject.children);
    for (var j = 0; j < doomed.length; j++) {
      try { if (doomed[j].parent) doomed[j].parent.removeChild(doomed[j]); } catch (err) { }
      try { if (doomed[j].destroy) doomed[j].destroy({ children: true }); } catch (err) { }
    }
  }

  // ------------------------------------------------------------------- UI
  var el = {
    type: document.getElementById("type"),
    name: document.getElementById("name"),
    nameRow: document.getElementById("nameRow"),
    seed: document.getElementById("seed"),
    hue: document.getElementById("hue"),
    hueVal: document.getElementById("hueVal"),
    swatch: document.getElementById("swatch"),
    generate: document.getElementById("generate"),
    dice: document.getElementById("dice"),
    dlPng: document.getElementById("dlPng"),
    dlJson: document.getElementById("dlJson"),
    dlHtml: document.getElementById("dlHtml")
  };

  var design = null;

  function paintSwatch(pal) {
    el.swatch.innerHTML = "";
    var colors = [pal.body, pal.bodyLight, pal.bodyDark, pal.accent, pal.glow];
    for (var i = 0; i < colors.length; i++) {
      var s = document.createElement("i");
      s.style.background = colors[i];
      el.swatch.appendChild(s);
    }
  }

  function currentType() {
    return el.type.value;
  }

  function syncNameRow() {
    el.nameRow.style.display = currentType() === "nametag" ? "" : "none";
  }

  function generateNow() {
    var type = currentType();
    var seed = (parseInt(el.seed.value, 10) || 0) >>> 0;
    var hue = parseInt(el.hue.value, 10) || 0;
    design = generate(type, seed, hue, el.name.value);
    show(design);
  }

  el.type.addEventListener("change", function () { syncNameRow(); generateNow(); });
  el.generate.addEventListener("click", generateNow);
  el.name.addEventListener("input", function () { if (currentType() === "nametag") generateNow(); });
  el.seed.addEventListener("change", generateNow);
  el.hue.addEventListener("input", function () {
    el.hueVal.textContent = el.hue.value;
    generateNow();
  });
  el.dice.addEventListener("click", function () {
    el.seed.value = Math.floor(Math.random() * 1000000);
    el.hue.value = Math.floor(Math.random() * 360);
    el.hueVal.textContent = el.hue.value;
    generateNow();
  });

  function download(name, href) {
    var a = document.createElement("a");
    a.href = href;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  }

  el.dlPng.addEventListener("click", function () {
    if (!design) return;
    download("nt-" + design.type + "-" + design.seed + ".png", design.canvas.toDataURL("image/png"));
  });

  el.dlJson.addEventListener("click", function () {
    if (!design) return;
    var payload = {
      type: design.type,
      seed: design.seed,
      hue: design.hue,
      name: design.name,
      key: design.key,
      canvas: { width: design.canvas.width, height: design.canvas.height },
      frames: design.frames,
      composition: design.composition
    };
    var blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    var url = URL.createObjectURL(blob);
    download("nt-" + design.type + "-" + design.seed + ".json", url);
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
  });

  el.dlHtml.addEventListener("click", function () {
    if (!design) return;
    var manifest = {
      version: "1",
      spritesheets: {}
    };
    manifest[design.type] = {};
    manifest[design.type][design.key] = design.composition;
    manifest.spritesheets[design.type + "/" + design.key] = (function () {
      var sheet = { hasPng: true, hasJpg: false, __initialized__: false };
      for (var n in design.frames) {
        var f = design.frames[n];
        sheet[n] = [f[0], f[1], f[2], f[3], "png"];
      }
      return sheet;
    })();

    var dataUrl = design.canvas.toDataURL("image/png");
    var html = STANDALONE_T
      .replace("__TITLE__", escapeHtml(design.type + " " + design.seed))
      .replace("__MANIFEST__", JSON.stringify(manifest).replace(/<\//g, "<\\/"))
      .replace("__PNG__", dataUrl)
      .replace("__KEY__", design.key)
      .replace("__TYPE__", design.type);

    var blob = new Blob([html], { type: "text/html" });
    var url = URL.createObjectURL(blob);
    download("nt-" + design.type + "-" + design.seed + ".html", url);
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
  });

  // -------------------------------------------------------------- start up
  var params = new URLSearchParams(location.search);
  if (params.get("type")) el.type.value = params.get("type");
  if (params.get("seed")) el.seed.value = params.get("seed");
  if (params.get("hue")) { el.hue.value = params.get("hue"); el.hueVal.textContent = params.get("hue"); }

  resize();
  requestAnimationFrame(frame);
  syncNameRow();
  generateNow();
})();
</script>
</body>
</html>
"""

STANDALONE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>__TITLE__</title>
<style>html,body{margin:0;height:100%;background:#0b0e17;overflow:hidden}</style>
</head>
<body>
<script>
window.module = window.module || { exports: {} };
window.require = window.require || function (id) {
  if (id === "url") return { parse: function (u) { return { protocol: "", host: "", pathname: String(u), hash: "", search: "", query: {} }; }, format: function (o) { return String((o && o.pathname) || ""); }, resolve: function (a, b) { return String(b); } };
  return {};
};
</script>
<script src="nt-animator.js"></script>
<script>window.NT_ANIMATOR = window.module.exports;</script>
<script>
(function () {
  var NT = window.NT_ANIMATOR;
  var PIXI = NT.PIXI;
  var MANIFEST = __MANIFEST__;
  var PNG = __PNG__;
  var KEY = __KEY__;
  var TYPE = __TYPE__;

  var W = innerWidth, H = innerHeight, DPR = Math.max(1, devicePixelRatio || 1);
  var renderer;
  try {
    if (PIXI.utils && PIXI.utils.isWebGLSupported && PIXI.utils.isWebGLSupported()) {
      renderer = new PIXI.Renderer({ width: W, height: H, transparent: true, antialias: true, resolution: DPR, autoDensity: true });
    }
  } catch (e) { }
  if (!renderer) renderer = new PIXI.CanvasRenderer({ width: W, height: H, transparent: true, resolution: DPR, autoDensity: true });
  document.body.appendChild(renderer.view);
  renderer.view.style.cssText = "position:fixed;inset:0;width:100%;height:100%;display:block";

  var stage = new PIXI.Container();
  stage.movement = (TYPE === "trail" || TYPE === "nitro") ? 0.72 : 0.56;
  stage.base_speed = stage.movement;
  stage.normalized_pointer_x = 0.5;
  stage.normalized_pointer_y = 0.5;
  stage.center_normalized_pointer_x = 0;
  stage.center_normalized_pointer_y = 0;
  stage.current_pointer_x = 0;
  stage.current_pointer_y = 0;

  addEventListener("resize", function () {
    W = innerWidth; H = innerHeight;
    renderer.resize(W, H);
    layout();
  });
  addEventListener("mousemove", function (e) {
    var nx = e.clientX / Math.max(1, W), ny = e.clientY / Math.max(1, H);
    stage.normalized_pointer_x = nx; stage.normalized_pointer_y = ny;
    stage.center_normalized_pointer_x = 2 * nx - 1; stage.center_normalized_pointer_y = 2 * ny - 1;
    stage.current_pointer_x = nx * W; stage.current_pointer_y = ny * H;
  }, { passive: true });

  var animator = new NT.Animator(MANIFEST, { baseUrl: "", seed: 1, animationUpdateFrequency: 1, emitterUpdateFrequency: 1 });
  var sheetId = TYPE + "/" + KEY;

  var img = new Image();
  img.onload = function () {
    var frames = MANIFEST.spritesheets[sheetId];
    var base = new PIXI.BaseTexture(img);
    var sheet = { hasPng: true, hasJpg: false, __initialized__: true };
    for (var name in frames) {
      var f = frames[name];
      if (!Array.isArray(f)) continue;
      var tex = new PIXI.Texture(base, new PIXI.Rectangle(f[0], f[1], f[2], f[3]));
      tex.identity = name;
      sheet[name] = tex;
    }
    animator.manifest.spritesheets[sheetId] = sheet;

    animator.create(sheetId).then(function (displayObject) {
      if (TYPE === "doodad") applyLevel(displayObject, 1);
      stage.addChild(displayObject);
      current = displayObject;
      layout();
      requestAnimationFrame(frame);
    }).catch(function (e) { document.title = "failed: " + e.message; });
  };
  img.onerror = function () { document.title = "image failed"; };
  img.src = PNG;

  var current = null, last = 0;
  function layout() {
    if (!current) return;
    var b = current.getLocalBounds();
    if (!b || b.width <= 0 || b.height <= 0) { current.x = W / 2; current.y = H / 2; return; }
    var pad = Math.min(140, Math.min(W, H) * 0.16);
    var s = Math.min((W - pad * 2) / b.width, (H - pad * 2) / b.height);
    current.scale.set(s);
    current.x = W / 2 - (b.x + b.width / 2) * s;
    current.y = H / 2 - (b.y + b.height / 2) * s;
  }

  function frame(now) {
    var dt = last ? Math.min(2, Math.max(0.1, (now - last) / 16.6667)) : 1;
    last = now;
    if (current && current.update) current.update(dt);
    renderer.render(stage);
    requestAnimationFrame(frame);
  }

  var PREDICATES = {
    ":eq": function (v, t) { return v === t; }, ":gte": function (v, t) { return v >= t; },
    ":gt": function (v, t) { return v > t; }, ":lte": function (v, t) { return v <= t; },
    ":lt": function (v, t) { return v < t; }, ":mod": function (v, t) { return v % t === 0; },
    ":even": function (v) { return v % 2 === 0; }, ":odd": function (v) { return v % 2 !== 0; }
  };

  function matchesSpec(spec, value) {
    if (!Array.isArray(spec) || !spec.length) return true;
    var name = spec[0];
    if (typeof name !== "string") return true;
    var key = name.toLowerCase();
    key = key === "only" ? ":eq" : key.charAt(0) === ":" ? key : ":" + key;
    var pred = PREDICATES[key];
    if (!pred) return true;
    var targets = spec.slice(1).map(Number);
    if (!targets.length) return !!pred(value);
    return targets.some(function (t) { return pred(value, t); });
  }

  function applyLevel(displayObject, level) {
    var doomed = [];
    (function walk(list) {
      for (var i = list.length - 1; i >= 0; i--) {
        var node = list[i];
        if (!node) continue;
        var cfg = node.config || {};
        if (matchesSpec(cfg.doodad, level) && matchesSpec(cfg.tier, level)) {
          if (node.children && node.children.length) walk(node.children);
        } else { node.visible = false; doomed.push(node); }
      }
    })(displayObject.children);
    for (var j = 0; j < doomed.length; j++) {
      try { if (doomed[j].parent) doomed[j].parent.removeChild(doomed[j]); } catch (e) { }
      try { if (doomed[j].destroy) doomed[j].destroy({ children: true }); } catch (e) { }
    }
  }
})();
</script>
</body>
</html>
"""


def build_generator_html(title: str | None = None) -> str:
    """Return the procedural loot designer page."""
    import json

    standalone = json.dumps(STANDALONE, separators=(",", ":")).replace("</", "<\\/")
    return (
        PAGE.replace("__TITLE__", title or "nt-track-py loot designer")
        .replace("__STANDALONE__", standalone)
    )


def build_standalone_html(title: str | None = None) -> str:
    """Return the template used for exported single-design pages."""
    return STANDALONE
