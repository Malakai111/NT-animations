"""Build ``race.html`` - a pseudo-3D race view of a generated track.

The road is drawn with PIXI from the Python-generated layout (segment curves and
lengths), and the racers are real nt-animator car compositions from the vendored
Nitro Type animation data, so wheels spin and petals fly while they race.

The page inlines the layout, the car compositions and the spritesheets, so the
only external file is ``nt-animator.js``.
"""

from __future__ import annotations

import json
from pathlib import Path

from .carpreview import (
    ANIMATOR_SHIM,
    CarDataError,
    _json,
    car_label,
    car_manifest,
    car_sheet_data_url,
    load_car_ids,
)

VENDOR = Path(__file__).with_name("vendor")

DEFAULT_RACERS = 5


def pick_cars(count: int, seed: str, exclude: tuple[str, ...] = ()) -> list[str]:
    """Pick ``count`` animated cars deterministically from the seed."""
    import random

    ids = load_car_ids()
    keys = []
    for key in ids.values():
        if key in exclude or key in keys:
            continue
        if not (VENDOR / "cars" / f"{key}.png").exists():
            continue
        keys.append(key)

    rng = random.Random(f"{seed}:{count}")
    rng.shuffle(keys)
    return keys[:count]


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>__TITLE__</title>
<style>
  html, body { margin: 0; height: 100%; background: #0b0e17; overflow: hidden; }
  #stage { position: fixed; inset: 0; }
  #stage canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
</style>
</head>
<body>
<div id="stage"></div>
__SHIM__
<script>
__SCRIPT__
</script>
</body>
</html>
"""

SCRIPT = r"""
(function () {
  "use strict";

  var TRACK = __TRACK__;
  var MANIFEST = __MANIFEST__;
  var CARS = __CARS__;
  var KEYS = __KEYS__;

  var NT = window.NT_ANIMATOR;
  if (!NT || !NT.PIXI) {
    document.body.innerHTML = "<p style='color:#fff;font:14px system-ui;padding:20px'>nt-animator.js not found</p>";
    return;
  }
  var PIXI = NT.PIXI;

  // ------------------------------------------------------------- constants
  var ROAD_WIDTH = 2000;
  var CAM_HEIGHT = ROAD_WIDTH / 2;
  var CAM_DEPTH = 0.84;
  var SEG_SCALE = 40;          // layout units -> world units
  var DRAW_SEGMENTS = 220;
  var MAX_SPEED = 30;          // layout units per second
  var CAR_WORLD_H = ROAD_WIDTH * 0.16;

  var W = 1, H = 1, DPR = 1;
  var camZ = 0;
  var last = 0;
  var raceTime = 0;
  var started = false;
  var finished = false;

  // --------------------------------------------------------------- renderer
  var renderer;
  try {
    if (PIXI.utils && PIXI.utils.isWebGLSupported && PIXI.utils.isWebGLSupported()) {
      renderer = new PIXI.Renderer({ width: W, height: H, transparent: false, antialias: true, resolution: DPR, autoDensity: true });
    }
  } catch (err) { }
  if (!renderer) {
    renderer = new PIXI.CanvasRenderer({ width: W, height: H, transparent: false, resolution: DPR, autoDensity: true });
  }
  var view = renderer.view;
  view.style.cssText = "position:absolute;inset:0;width:100%;height:100%;display:block";
  document.getElementById("stage").appendChild(view);

  var stage = new PIXI.Container();
  var sky = new PIXI.Sprite(makeSkyTexture());
  stage.addChild(sky);
  var road = new PIXI.Graphics();
  stage.addChild(road);
  var carLayer = new PIXI.Container();
  stage.addChild(carLayer);
  var hudLayer = new PIXI.Container();
  stage.addChild(hudLayer);

  function makeSkyTexture() {
    var c = document.createElement("canvas");
    c.width = 8; c.height = 256;
    var g = c.getContext("2d");
    var grad = g.createLinearGradient(0, 0, 0, 256);
    grad.addColorStop(0, "#0b1024");
    grad.addColorStop(0.55, "#243b55");
    grad.addColorStop(1, "#4a5a72");
    g.fillStyle = grad;
    g.fillRect(0, 0, 8, 256);
    return PIXI.Texture.from(c);
  }

  // ------------------------------------------------------------ projection
  function project(worldX, worldZ, cam) {
    var dz = (worldZ - cam) * SEG_SCALE;
    if (dz <= 0.0001) return null;
    var scale = CAM_DEPTH / dz;
    return {
      scale: scale,
      x: W / 2 + scale * worldX * W / 2,
      y: H / 2 + scale * CAM_HEIGHT * H / 2,
      w: scale * ROAD_WIDTH * W / 2
    };
  }

  // --------------------------------------------------------------- geometry
  var segs = [];
  var z = 0;
  for (var i = 0; i < TRACK.segments.length; i++) {
    var s = TRACK.segments[i];
    segs.push({ z1: z, z2: z + s.length, curve: s.curve, band: (Math.floor(i / 3) % 2) });
    z += s.length;
  }
  var TRACK_LEN = z;

  function buildSlices(cam) {
    var base = 0;
    for (var i = 0; i < segs.length; i++) { if (segs[i].z1 <= cam) base = i; else break; }
    var out = [];
    var x = 0, dx = 0;
    for (var n = 1; n <= DRAW_SEGMENTS; n++) {
      var sg = segs[(base + n) % segs.length];
      var z1 = sg.z1, z2 = sg.z2;
      while (z1 < cam) { z1 += TRACK_LEN; z2 += TRACK_LEN; }
      x += dx * (sg.z2 - sg.z1) * SEG_SCALE;
      dx += sg.curve * 0.01;
      out.push({ z1: z1, z2: z2, off: x, band: sg.band });
    }
    return out;
  }

  function sliceAt(slices, zz) {
    for (var i = 0; i < slices.length; i++) {
      if (zz >= slices[i].z1 && zz < slices[i].z2) return slices[i];
    }
    return slices[slices.length - 1];
  }

  // ------------------------------------------------------------------ cars
  var animator = new NT.Animator(MANIFEST, {
    baseUrl: "", seed: 20260118, animationUpdateFrequency: 1, emitterUpdateFrequency: 1
  });

  function installSheet(sheetId, image, frames) {
    var base = new PIXI.BaseTexture(image);
    var sheet = { hasPng: true, hasJpg: false, __initialized__: true };
    for (var name in frames) {
      var f = frames[name];
      if (!Array.isArray(f) || f.length < 4) continue;
      var tex = new PIXI.Texture(base, new PIXI.Rectangle(f[0], f[1], f[2], f[3]));
      tex.identity = name;
      sheet[name] = tex;
    }
    animator.manifest.spritesheets[sheetId] = sheet;
  }

  var racers = [];
  var pending = KEYS.length;

  KEYS.forEach(function (key, index) {
    var img = new Image();
    img.onload = function () {
      var sheetId = "cars/" + key;
      installSheet(sheetId, img, MANIFEST.spritesheets[sheetId]);
      animator.create(sheetId).then(function (displayObject) {
        var holder = new PIXI.Container();
        var bounds = displayObject.getLocalBounds();
        displayObject.position.set(-bounds.width / 2, -bounds.height);
        holder.addChild(displayObject);
        carLayer.addChild(holder);
        racers.push({
          key: key,
          lane: index % TRACK.lane_count,
          progress: (index / KEYS.length) * TRACK_LEN * 0.25,
          speed: 0,
          target: 0.86 + (index % 5) * 0.03,
          holder: holder,
          display: displayObject,
          baseH: bounds.height || 150,
          isPlayer: index === 0
        });
        if (--pending === 0) startCountdown();
      }).catch(function (err) {
        if (--pending === 0) startCountdown();
      });
    };
    img.onerror = function () { if (--pending === 0) startCountdown(); };
    img.src = CARS[key].png;
  });

  // ------------------------------------------------------------------- HUD
  var speedText = new PIXI.Text("", { fontFamily: "system-ui, sans-serif", fontSize: 20, fill: "#ffffff", fontWeight: "700" });
  var posText = new PIXI.Text("", { fontFamily: "system-ui, sans-serif", fontSize: 16, fill: "#9fb3c8" });
  var countText = new PIXI.Text("", {
    fontFamily: "system-ui, sans-serif", fontSize: 96, fill: "#ffffff", fontWeight: "800",
    stroke: "#0b0e17", strokeThickness: 8
  });
  countText.anchor.set(0.5);
  hudLayer.addChild(speedText);
  hudLayer.addChild(posText);
  hudLayer.addChild(countText);

  function startCountdown() {
    started = true;
    raceTime = 0;
    countText.text = "3";
    racers.forEach(function (r) { r.speed = 0; });
  }

  // ------------------------------------------------------------------ loop
  function frame(now) {
    var dt = last ? Math.min(0.05, (now - last) / 1000) : 0;
    last = now;

    if (started) {
      raceTime += dt;
      var count = raceTime < 1 ? "3" : raceTime < 2 ? "2" : raceTime < 3 ? "1" : raceTime < 3.6 ? "GO" : "";
      if (countText.text !== count) {
        countText.text = count;
        countText.scale.set(count ? 1.25 : 1);
      }
      if (count) {
        countText.scale.x += (1 - countText.scale.x) * Math.min(1, dt * 6);
        countText.scale.y = countText.scale.x;
      }
      if (raceTime >= 3 && !finished) {
        finished = true;
        racers.forEach(function (r) { r.speed = r.target * MAX_SPEED; });
      }
    }

    if (finished) {
      for (var i = 0; i < racers.length; i++) {
        var r = racers[i];
        var wobble = 0.9 + 0.1 * Math.sin(raceTime * 1.7 + i * 1.3);
        var target = (r.isPlayer ? 1 : r.target) * MAX_SPEED * wobble;
        r.speed += (target - r.speed) * Math.min(1, dt * 1.5);
        r.progress = (r.progress + r.speed * dt) % TRACK_LEN;
        if (r.display && r.display.update) r.display.update(dt * 60);
      }
      var player = racers[0];
      if (player) camZ = player.progress;
    }

    // ---- draw
    sky.width = W;
    sky.height = H * 0.55;

    road.clear();
    var slices = buildSlices(camZ);
    var grassA = 0x1f8a4c, grassB = 0x1a7a43;
    var roadA = 0x3b3f4a, roadB = 0x353945;
    var rumbleA = 0xe8e8e8, rumbleB = 0xd02a2a;
    var laneCol = 0xd9d9d9;

    for (var n = slices.length - 1; n >= 0; n--) {
      var sl = slices[n];
      var p1 = project(sl.off, sl.z1, camZ);
      var p2 = project(sl.off, sl.z2, camZ);
      if (!p1 || !p2) continue;
      if (p2.y > H && p1.y > H) continue;
      if (p1.y < 0 && p2.y < 0) continue;

      var y1 = Math.max(-2, Math.min(H + 2, p1.y));
      var y2 = Math.max(-2, Math.min(H + 2, p2.y));
      var hgt = Math.max(1, y1 - y2);

      road.beginFill(sl.band ? grassA : grassB);
      road.drawRect(0, y2, W, hgt + 1);
      road.endFill();

      var r1 = p1.w * 1.12, r2 = p2.w * 1.12;
      road.beginFill(sl.band ? rumbleA : rumbleB);
      road.drawPolygon([p1.x - r1, y1, p1.x + r1, y1, p2.x + r2, y2, p2.x - r2, y2]);
      road.endFill();

      road.beginFill(sl.band ? roadA : roadB);
      road.drawPolygon([p1.x - p1.w, y1, p1.x + p1.w, y1, p2.x + p2.w, y2, p2.x - p2.w, y2]);
      road.endFill();

      if (sl.band) {
        var laneW = (p1.w * 2) / TRACK.lane_count;
        var laneW2 = (p2.w * 2) / TRACK.lane_count;
        road.beginFill(laneCol, 0.55);
        for (var l = 1; l < TRACK.lane_count; l++) {
          var lx1 = p1.x - p1.w + laneW * l;
          var lx2 = p2.x - p2.w + laneW2 * l;
          var lw1 = Math.max(1, p1.w * 0.012);
          var lw2 = Math.max(1, p2.w * 0.012);
          road.drawPolygon([lx1 - lw1, y1, lx1 + lw1, y1, lx2 + lw2, y2, lx2 - lw2, y2]);
        }
        road.endFill();
      }
    }

    // ---- cars (far to near)
    var order = racers.slice().sort(function (a, b) { return b.progress - a.progress; });
    for (var k = 0; k < order.length; k++) {
      var racer = order[k];
      var zz = racer.progress;
      while (zz < camZ) zz += TRACK_LEN;
      var sl2 = sliceAt(slices, zz);
      var laneW = (ROAD_WIDTH * 2) / TRACK.lane_count;
      var worldX = sl2.off - ROAD_WIDTH + laneW * (racer.lane + 0.5);
      var pr = project(worldX, zz, camZ);
      if (!pr) { racer.holder.visible = false; continue; }
      racer.holder.visible = true;
      var carH = pr.scale * CAR_WORLD_H * H / 2;
      var carScale = carH / racer.baseH;
      racer.holder.position.set(pr.x, pr.y);
      racer.holder.scale.set(carScale);
      racer.holder.zIndex = 1000 - Math.round(pr.scale * 100000);
    }
    carLayer.sortChildren();

    // ---- hud
    speedText.text = "SPEED " + Math.round((racers[0] ? racers[0].speed : 0) / MAX_SPEED * 320) + " mph";
    speedText.position.set(20, 18);
    var place = 1;
    if (racers[0]) {
      for (var p = 0; p < racers.length; p++) {
        if (racers[p].progress > racers[0].progress) place++;
      }
    }
    posText.text = "POSITION " + place + " / " + racers.length + "   LAP 1";
    posText.position.set(20, 46);
    countText.position.set(W / 2, H * 0.42);

    renderer.render(stage);
    requestAnimationFrame(frame);
  }

  function resize() {
    W = window.innerWidth || 800;
    H = window.innerHeight || 600;
    DPR = Math.max(1, window.devicePixelRatio || 1);
    renderer.resize(W, H);
  }

  window.addEventListener("resize", resize);
  resize();
  requestAnimationFrame(frame);
})();
"""


def build_race_html(layout, car_keys: list[str], title: str | None = None) -> str:
    """Return a self-contained race view for ``layout`` with the given cars."""
    if not car_keys:
        raise CarDataError("no cars selected for the race")

    manifest = {"version": "1", "cars": {}, "spritesheets": {}}
    cars = {}
    for key in car_keys:
        part = car_manifest(key)
        manifest["cars"].update(part["cars"])
        manifest["spritesheets"].update(part["spritesheets"])
        cars[key] = {"name": car_label(key), "png": car_sheet_data_url(key)}

    script = (
        SCRIPT.replace("__TRACK__", _json(layout.to_dict()))
        .replace("__MANIFEST__", _json(manifest))
        .replace("__CARS__", _json(cars))
        .replace("__KEYS__", _json(car_keys))
    )

    title = title or f"{layout.name} - race"
    return (
        PAGE.replace("__TITLE__", title)
        .replace("__SHIM__", ANIMATOR_SHIM)
        .replace("__SCRIPT__", script)
    )