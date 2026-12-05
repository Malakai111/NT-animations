"""Build a gallery page that animates every Nitro Type loot item.

Loot covers the four animated categories the Nitro Type data archive publishes:
trails, nitros, nametags and doodads. Like the car pages, each item is composed
with nt-animator and rendered with PIXI; the spritesheet is inlined and sliced
into textures at load time so nothing is fetched.

Doodads are tiered (level 1-5), so the page filters the composed children by the
selected level the same way the archive does.
"""

from __future__ import annotations

import json
from pathlib import Path

from .carpreview import ANIMATOR_SHIM, CarDataError, _json

VENDOR = Path(__file__).with_name("vendor")
LOOT_DATA_PATH = VENDOR / "loot-data.json"
LOOT_NAMES_PATH = VENDOR / "loot-names.json"
LOOT_SHEETS_DIR = VENDOR / "loots"

LOOT_CATEGORIES = ("trails", "nitros", "nametags", "doodads")
CATEGORY_LABELS = {
    "trails": "Trails",
    "nitros": "Nitros",
    "nametags": "Nametags",
    "doodads": "Doodads",
}
DOODAD_LEVELS = (1, 2, 3, 4, 5)
DEFAULT_CATEGORY = "nametags"

SOURCE = "https://nitrotype.info/assets/animated"


def _load_json(path: Path) -> dict:
    if not path.exists():
        raise CarDataError(f"missing vendored data file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_loot_data() -> dict:
    return _load_json(LOOT_DATA_PATH)


def load_loot_names() -> dict[str, dict]:
    if not LOOT_NAMES_PATH.exists():
        return {}
    return _load_json(LOOT_NAMES_PATH)


def loot_sheet_path(category: str, key: str) -> Path:
    return LOOT_SHEETS_DIR / category / f"{key}.png"


LAYER_TYPES = {"sprite", "marker", "group", "mask", "emitter", "repeater", "var"}


def _unsupported(node) -> str | None:
    """Return a reason when a composition uses something nt-animator cannot build."""
    if isinstance(node, dict):
        compose = node.get("compose")
        if isinstance(compose, list):
            for layer in compose:
                if not isinstance(layer, dict) or "type" not in layer:
                    return "layer without a type"
                if layer.get("type") not in LAYER_TYPES:
                    return f"unknown layer type {layer.get('type')!r}"
                if layer.get("type") == "repeater":
                    return "repeater layers are not supported"
                reason = _unsupported(layer)
                if reason:
                    return reason
        for key, value in node.items():
            if key == "compose":
                continue
            reason = _unsupported(value)
            if reason:
                return reason
    elif isinstance(node, list):
        for value in node:
            reason = _unsupported(value)
            if reason:
                return reason
    return None


def _loot_entries() -> tuple[list[dict], list[tuple[str, str]]]:
    data = load_loot_data()
    names = load_loot_names()
    index = []
    skipped = []
    for category in LOOT_CATEGORIES:
        for key in sorted(data.get(category, {})):
            if not loot_sheet_path(category, key).exists():
                skipped.append((f"{category}/{key}", "no spritesheet"))
                continue
            reason = _unsupported(data[category][key])
            if reason:
                skipped.append((f"{category}/{key}", reason))
                continue
            entry = names.get(f"{category}/{key}") or {}
            index.append(
                {
                    "id": f"{category}/{key}",
                    "category": category,
                    "key": key,
                    "name": entry.get("name") or key,
                    "ids": entry.get("ids") or [],
                }
            )
    return index, skipped


def loot_index() -> list[dict]:
    """List every loot item that has a composition and a spritesheet and can be built."""
    return _loot_entries()[0]


def loot_skipped() -> list[tuple[str, str]]:
    """List the animated items the page cannot build, with the reason."""
    return _loot_entries()[1]


LOOT_SCRIPT = r"""
(function () {
  "use strict";

  var MANIFEST = __MANIFEST__;
  var ITEMS = __ITEMS__;
  var CATS = __CATS__;
  var LEVELS = __LEVELS__;
  var LABELS = __LABELS__;
  var DEFAULT_CATEGORY = __DEFAULT_CATEGORY__;
  var PARTICLES_PNG = __PARTICLES_PNG__;

  var hud = document.getElementById("nt-loot-hud");
  var host = document.getElementById("nt-loot-stage");
  var catPicker = document.getElementById("nt-loot-cats");
  var itemPicker = document.getElementById("nt-loot-items");
  var levelPicker = document.getElementById("nt-loot-level");
  var levelBox = document.getElementById("nt-loot-level-box");

  function say(text) {
    if (hud) hud.textContent = text;
  }

  var NT = window.NT_ANIMATOR;
  if (!NT || !NT.PIXI) {
    say("nt-animator.js not found next to this page");
    return;
  }
  var PIXI = NT.PIXI;

  var W = 1, H = 1, DPR = 1;
  var car = null;
  var currentSheet = null;
  var loadToken = 0;
  var last = 0;
  var level = LEVELS[0];
  var emitTimer = 0;
  var currentItem = null;

  // --- renderer ---------------------------------------------------------
  function createRenderer() {
    var opts = {
      width: W, height: H, transparent: true, antialias: true,
      resolution: DPR, autoDensity: true
    };
    try {
      if (PIXI.utils && PIXI.utils.isWebGLSupported && PIXI.utils.isWebGLSupported()) {
        return new PIXI.Renderer(opts);
      }
    } catch (err) { /* fall through to canvas */ }
    try {
      return new PIXI.CanvasRenderer(opts);
    } catch (err) {
      return null;
    }
  }

  var renderer = null;

  // --- stage ------------------------------------------------------------
  var stage = new PIXI.Container();
  stage.movement = 0.56;
  stage.base_speed = 0.56;
  stage.normalized_pointer_x = 0.5;
  stage.normalized_pointer_y = 0.5;
  stage.center_normalized_pointer_x = 0;
  stage.center_normalized_pointer_y = 0;
  stage.current_pointer_x = 0;
  stage.current_pointer_y = 0;
  stage.isPlayerRoot = true;

  function resize() {
    W = host.clientWidth || window.innerWidth || 800;
    H = host.clientHeight || window.innerHeight || 600;
    DPR = Math.max(1, window.devicePixelRatio || 1);
    if (!renderer) {
      renderer = createRenderer();
      if (!renderer) {
        say("no renderer available");
        return;
      }
      renderer.view.style.cssText =
        "position:absolute;inset:0;width:100%;height:100%;display:block;";
      host.appendChild(renderer.view);
    }
    renderer.resize(W, H);
    layout();
  }

  function layout() {
    if (!car) return;
    var b = car.getLocalBounds();
    if (b && b.width > 0 && b.height > 0) {
      var pad = Math.min(120, Math.min(W, H) * 0.12);
      var s = Math.min((W - pad * 2) / b.width, (H - pad * 2) / b.height);
      car.scale.set(s);
      car.x = W / 2 - (b.x + b.width / 2) * s;
      car.y = H / 2 - (b.y + b.height / 2) * s;
      return;
    }
    // particle only compositions report no bounds: frame the emitter itself
    var anchor = currentItem && currentItem.anchor ? currentItem.anchor : 0.5;
    car.scale.set(stage.movement >= 0.7 ? 0.74 : 0.9);
    car.x = W * anchor;
    car.y = H * 0.5;
  }

  function onPointerMove(event) {
    var rect = renderer ? renderer.view.getBoundingClientRect() : { left: 0, top: 0, width: W, height: H };
    var nx = (event.clientX - rect.left) / Math.max(1, rect.width);
    var ny = (event.clientY - rect.top) / Math.max(1, rect.height);
    nx = Math.max(0, Math.min(1, nx));
    ny = Math.max(0, Math.min(1, ny));
    stage.normalized_pointer_x = nx;
    stage.normalized_pointer_y = ny;
    stage.center_normalized_pointer_x = 2 * nx - 1;
    stage.center_normalized_pointer_y = 2 * ny - 1;
    stage.current_pointer_x = nx * W;
    stage.current_pointer_y = ny * H;
  }

  window.addEventListener("resize", resize);
  window.addEventListener("mousemove", onPointerMove, { passive: true });

  function frame(now) {
    var dt = last ? Math.min(2, Math.max(0.1, (now - last) / 16.6667)) : 1;
    last = now;
    if (car && typeof car.update === "function") car.update(dt);
    if (renderer) renderer.render(stage);
    requestAnimationFrame(frame);
  }

  // --- spritesheets -----------------------------------------------------
  function installSheet(animator, sheetId, image, frames, track) {
    var base = new PIXI.BaseTexture(image);
    var sheet = { hasPng: true, hasJpg: false, __initialized__: true };
    var textures = [];
    for (var name in frames) {
      var f = frames[name];
      if (!Array.isArray(f) || f.length < 4) continue;
      var texture = new PIXI.Texture(base, new PIXI.Rectangle(f[0], f[1], f[2], f[3]));
      texture.identity = name;
      sheet[name] = texture;
      textures.push(texture);
    }
    animator.manifest.spritesheets[sheetId] = sheet;
    if (track !== false) currentSheet = { base: base, textures: textures };
  }

  function clearSheet() {
    if (!currentSheet) return;
    for (var i = 0; i < currentSheet.textures.length; i++) {
      try { currentSheet.textures[i].destroy(false); } catch (err) { }
    }
    try { currentSheet.base.destroy(); } catch (err) { }
    currentSheet = null;
  }

  function disposeItem() {
    if (emitTimer) {
      clearInterval(emitTimer);
      emitTimer = 0;
    }
    if (!car) return;
    try { stage.removeChild(car); } catch (err) { }
    try { if (car.dispose) car.dispose(); } catch (err) { }
    try { car.destroy({ children: true }); } catch (err) { }
    car = null;
    clearSheet();
  }

  // --- emitters ---------------------------------------------------------
  function collectEmitters(displayObject) {
    var found = [];
    (function walk(node) {
      if (!node) return;
      if (node.emitter) found.push(node.emitter);
      var kids = node.children || [];
      for (var i = 0; i < kids.length; i++) walk(kids[i]);
    })(displayObject);
    return found;
  }

  function startEmitters(displayObject, repeat) {
    var emitters = collectEmitters(displayObject);
    if (!emitters.length) return;

    var activate = function () {
      for (var i = 0; i < emitters.length; i++) {
        var emitter = emitters[i];
        if (!emitter) continue;
        if (typeof emitter.activate === "function") {
          try { emitter.activate(); } catch (err) { }
        } else {
          emitter.emit = true;
        }
      }
    };

    activate();
    if (repeat) {
      // nitros are bursts: re-trigger often enough that one is always alive
      emitTimer = setInterval(activate, 900);
    }
  }

  // --- doodad tiers -----------------------------------------------------
  var PREDICATES = {
    ":eq": function (value, target) { return value === target; },
    ":gte": function (value, target) { return value >= target; },
    ":gt": function (value, target) { return value > target; },
    ":lte": function (value, target) { return value <= target; },
    ":lt": function (value, target) { return value < target; },
    ":mod": function (value, target) { return value % target === 0; },
    ":even": function (value) { return value % 2 === 0; },
    ":odd": function (value) { return value % 2 !== 0; }
  };

  function toNumber(value) {
    if (typeof value === "number" && isFinite(value)) return value;
    if (typeof value === "string" && /^-?\d+(\.\d+)?$/.test(value.trim())) return Number(value);
    return value;
  }

  function matchesSpec(spec, value) {
    if (!Array.isArray(spec) || spec.length === 0) return true;
    var name = spec[0];
    if (typeof name !== "string") return true;
    var key = name.toLowerCase();
    key = key === "only" ? ":eq" : key.charAt(0) === ":" ? key : ":" + key;
    var predicate = PREDICATES[key];
    if (typeof predicate !== "function") return true;
    var targets = spec.slice(1).map(toNumber);
    if (targets.length === 0) return !!predicate(value);
    return targets.some(function (target) { return predicate(value, target); });
  }

  function applyLevel(displayObject) {
    var doomed = [];
    (function walk(list) {
      for (var i = list.length - 1; i >= 0; i--) {
        var node = list[i];
        if (!node) continue;
        var config = node.config || {};
        if (matchesSpec(config.doodad, level) && matchesSpec(config.tier, level)) {
          if (node.children && node.children.length) walk(node.children);
        } else {
          node.visible = false;
          doomed.push(node);
        }
      }
    })(displayObject.children);

    for (var j = 0; j < doomed.length; j++) {
      var node2 = doomed[j];
      try { if (node2.parent) node2.parent.removeChild(node2); } catch (err) { }
      try { if (node2.destroy) node2.destroy({ children: true }); } catch (err) { }
    }
  }

  // --- loading ----------------------------------------------------------
  function loadItem(id) {
    var entry = ITEMS[id];
    if (!entry) return;
    var token = ++loadToken;
    disposeItem();
    currentItem = entry;

    stage.movement = entry.category === "trails" || entry.category === "nitros" ? 0.72 : 0.56;
    stage.base_speed = stage.movement;
    say(entry.name);

    var img = new Image();
    img.onload = function () {
      if (token !== loadToken) return;
      var animator = window.__ntAnimator;
      var sheetId = entry.category + "/" + entry.key;
      installSheet(animator, sheetId, img, MANIFEST.spritesheets[sheetId]);
      animator.create(sheetId)
        .then(function (displayObject) {
          if (token !== loadToken) {
            try { displayObject.destroy({ children: true }); } catch (err) { }
            return;
          }
          if (entry.category === "doodads") applyLevel(displayObject);
          car = displayObject;
          stage.addChild(car);
          startEmitters(car, entry.category === "nitros");
          layout();
        })
        .catch(function (err) {
          say("failed to compose " + sheetId + ": " + err);
        });
    };
    img.onerror = function () {
      say("failed to load the spritesheet for " + id);
    };
    img.src = entry.png;
  }

  // --- pickers ----------------------------------------------------------
  function itemsFor(category) {
    return Object.keys(ITEMS).filter(function (id) {
      return ITEMS[id].category === category;
    }).sort(function (a, b) {
      return ITEMS[a].name.toLowerCase().localeCompare(ITEMS[b].name.toLowerCase());
    });
  }

  function fillItemPicker(category, selected) {
    if (!itemPicker) return;
    itemPicker.innerHTML = "";
    var ids = itemsFor(category);
    for (var i = 0; i < ids.length; i++) {
      var option = document.createElement("option");
      option.value = ids[i];
      option.textContent = ITEMS[ids[i]].name;
      itemPicker.appendChild(option);
    }
    if (selected && ITEMS[selected]) itemPicker.value = selected;
    else if (ids.length) itemPicker.value = ids[0];
  }

  function currentCategory() {
    return catPicker && catPicker.value ? catPicker.value : DEFAULT_CATEGORY;
  }

  function fillCategoryPicker() {
    if (!catPicker) return;
    for (var i = 0; i < CATS.length; i++) {
      var option = document.createElement("option");
      option.value = CATS[i];
      var count = itemsFor(CATS[i]).length;
      option.textContent = LABELS[CATS[i]] + " (" + count + ")";
      catPicker.appendChild(option);
    }
  }

  function fillLevelPicker() {
    if (!levelPicker) return;
    for (var i = 0; i < LEVELS.length; i++) {
      var option = document.createElement("option");
      option.value = String(LEVELS[i]);
      option.textContent = "Level " + LEVELS[i];
      levelPicker.appendChild(option);
    }
    levelPicker.value = String(level);
  }

  function onCategoryChange() {
    var category = currentCategory();
    if (levelBox) levelBox.style.display = category === "doodads" ? "" : "none";
    fillItemPicker(category, null);
    if (itemPicker && itemPicker.value) loadItem(itemPicker.value);
  }

  function boot() {
    resize();
    requestAnimationFrame(frame);
    fillCategoryPicker();
    fillLevelPicker();

    var animator;
    try {
      // the frequencies must be set explicitly: nt-animator's throttled
      // updaters do `frame % options[key]`, which is NaN (never 0) when unset,
      // so emitters and animations would never tick
      animator = new NT.Animator(MANIFEST, {
        baseUrl: "",
        seed: 20260118,
        animationUpdateFrequency: 1,
        emitterUpdateFrequency: 1
      });
      window.__ntAnimator = animator;
    } catch (err) {
      say("failed to start nt-animator: " + err);
      return;
    }

    var initial = (location.hash || "").replace(/^#/, "");
    var initialCategory = null;
    var initialItem = null;
    if (initial) {
      var parts = initial.split("/");
      if (parts.length > 1 && ITEMS[initial]) {
        initialItem = initial;
        initialCategory = ITEMS[initial].category;
      }
    }

    if (catPicker) {
      catPicker.value = initialCategory || DEFAULT_CATEGORY;
      catPicker.addEventListener("change", onCategoryChange);
    }
    if (levelBox) levelBox.style.display = currentCategory() === "doodads" ? "" : "none";
    fillItemPicker(currentCategory(), initialItem);

    if (itemPicker) {
      itemPicker.addEventListener("change", function () { loadItem(itemPicker.value); });
    }
    if (levelPicker) {
      levelPicker.addEventListener("change", function () {
        level = Number(levelPicker.value) || LEVELS[0];
        if (itemPicker && itemPicker.value) loadItem(itemPicker.value);
      });
    }

    // some items emit particles from the shared particles sheet
    var particles = new Image();
    var start = function () {
      if (itemPicker && itemPicker.value) loadItem(itemPicker.value);
    };
    particles.onload = function () {
      if (MANIFEST.spritesheets.particles) {
        installSheet(animator, "particles", particles, MANIFEST.spritesheets.particles, false);
      }
      start();
    };
    particles.onerror = start;
    particles.src = PARTICLES_PNG;
  }

  boot();
})();
"""


def _prepare_composition(category: str, comp: dict) -> dict:
    """Nitros are authored as one-shot bursts; make them loop for the preview.

    A manual emitter (``auto: false``) is only reachable through its
    container's ``activate()`` and nt-animator does not expose the emitter, so
    the burst would never restart. Emitting continuously keeps it visible.
    """
    if category != "nitros":
        return comp

    comp = json.loads(json.dumps(comp))

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "emitter":
                node["auto"] = True
                node.pop("autoStart", None)
                emit = node.get("emit")
                if isinstance(emit, dict):
                    emit.pop("duration", None)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(comp)
    return comp


def build_loot_gallery_html(title: str | None = None) -> str:
    """Return a page that can animate every animated loot item.

    All compositions and spritesheets are inlined, so the page is a single
    self contained file (plus ``nt-animator.js``). ``loots.html#trails/binary``
    opens on a specific item.
    """
    data = load_loot_data()

    manifest = {"version": data.get("version", "1"), "spritesheets": data.get("spritesheets", {})}
    for category in LOOT_CATEGORIES:
        manifest[category] = {
            key: _prepare_composition(category, comp)
            for key, comp in data.get(category, {}).items()
        }

    items = {}
    for item in loot_index():
        anchor = 0.5
        if item["category"] == "trails":
            anchor = 0.72
        elif item["category"] == "nitros":
            anchor = 0.3
        items[item["id"]] = {
            "name": item["name"],
            "category": item["category"],
            "key": item["key"],
            "anchor": anchor,
            "png": _data_url(item["category"], item["key"]),
        }

    if not items:
        raise CarDataError(
            f"no loot spritesheets found in {LOOT_SHEETS_DIR}; "
            f"download them from {SOURCE}/<category>/<key>.png"
        )

    js = (
        LOOT_SCRIPT.replace("__MANIFEST__", _json(manifest))
        .replace("__ITEMS__", _json(items))
        .replace("__CATS__", _json(list(LOOT_CATEGORIES)))
        .replace("__LEVELS__", _json(list(DOODAD_LEVELS)))
        .replace("__LABELS__", _json(CATEGORY_LABELS))
        .replace("__DEFAULT_CATEGORY__", _json(DEFAULT_CATEGORY))
        .replace("__PARTICLES_PNG__", _json(_particles_data_url()))
    )

    title = title or "Animated Nitro Type loot - nt-track-py"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title}</title>
<style>
  html, body {{ margin: 0; height: 100%; background: #0b0e17; overflow: hidden; }}
  #nt-loot-stage {{ position: fixed; inset: 0; }}
  #nt-loot-hud {{
    position: fixed; left: 20px; top: 16px; z-index: 10;
    color: #ffffff; font: 600 18px system-ui, sans-serif;
    text-shadow: 0 1px 3px rgba(0, 0, 0, 0.6); pointer-events: none;
  }}
  .nt-loot-bar {{
    position: fixed; left: 20px; bottom: 18px; z-index: 10;
    display: flex; gap: 8px; align-items: center; flex-wrap: wrap;
    padding: 8px 10px; border-radius: 10px;
    background: rgba(20, 24, 34, 0.85); border: 1px solid #2a3142;
    color: #e8ecf4; font: 500 14px system-ui, sans-serif;
  }}
  .nt-loot-bar select {{
    background: #151a26; color: #e8ecf4; border: 1px solid #2a3142;
    border-radius: 6px; padding: 4px 6px; font: inherit;
  }}
</style>
</head>
<body>
<div id="nt-loot-stage"></div>
<div id="nt-loot-hud">loading...</div>
<div class="nt-loot-bar">
  <select id="nt-loot-cats"></select>
  <select id="nt-loot-items"></select>
  <span id="nt-loot-level-box" style="display:none"><select id="nt-loot-level"></select></span>
</div>
{ANIMATOR_SHIM}
<script>
{js}
</script>
</body>
</html>
"""


def _data_url(category: str, key: str) -> str:
    import base64

    path = loot_sheet_path(category, key)
    if not path.exists():
        raise CarDataError(
            f"missing spritesheet for {category}/{key}: {path}\n"
            f"download it from {SOURCE}/{category}/{key}.png"
        )
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{payload}"


def _particles_data_url() -> str:
    import base64

    path = LOOT_SHEETS_DIR / "particles.png"
    if not path.exists():
        return ""
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{payload}"