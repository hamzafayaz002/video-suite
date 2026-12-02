"""rig: the paper-cutout animation engine behind video-studio (Vox-style 2.5D parallax, word-synced).

A project's build.py does:

    from vedit import rig
    rig.init(__file__, hold=1.0)          # optional palette={"RED": "#c8102e"} for brand colours
    from vedit.rig import *               # after init, so TOTAL and the colours are current

    def hook() -> str:
        p = "hook"
        t = ph(p, 1, 2)                       # time of word 2 of script line 1, local to the scene
        front = cut("hk-dave", "dave", 330, 560, 400, 7) + label("hk-t", "THIS IS DAVE.", 330, 450, 64, "yellow")
        js = hide("#hk-dave") + pop("#hk-dave", t) + hide("#hk-t") + type_in("#hk-t", t)
        return scene(p, back="", mid="", front=front, js=js)

    BUILDERS = [("hook", hook), ...]           # one per scene id in script.txt, in order
    def sfx():                                 # (file, absolute time, volume)
        return [("pop", at("hook", 1, 2), 0.35)]
    if __name__ == "__main__":
        build(BUILDERS, sfx, key_words={"DAVE"}, red_words={"BURNED"})

Coordinates are a 1080x1920 frame. Each scene is a diorama on three layers (back, mid, front) that drift at
different speeds while the camera pushes in; labels and stamps (class "abs ui") go on a static layer above.
Everything a scene shows must be hidden at t=0 with hide() and brought in with a motion helper, timed with ph().
Images are assets/cut/NAME.png (torn-paper cutouts), textures assets/tex/NAME.jpg, sounds assets/sfx/NAME.mp3.
See the make-video skill's references/rig.md for the full catalogue and layout rules.
"""

import json
import re
import subprocess
from pathlib import Path

W, H = 1080, 1920
SHIFT = 130  # scenes sit lower so captions and the Reels UI frame them
CAPTION_TOP = 1420

# Motion language (see the make-video skill's references/vox-craft.md). Paper physics: 3-5 % overshoot, never linear.
EASE_IN = "power3.out"        # entrances: fast start, gentle landing
EASE_OUT = "power2.in"        # exits: gentle start, fast departure (and ~35 % shorter than entrances)
EASE_MOVE = "power2.inOut"    # on-screen moves and camera moves
EASE_POP = "back.out(1.3)"    # paper pops: ~4 % overshoot
EASE_AMBIENT = "sine.inOut"   # drift, float, breathing
PERSPECTIVE = 1600            # px; layers sit at different depths so camera moves give real parallax
DEPTH = {"back": -520, "mid": -220, "front": 0}
OVERLAP = 0.45                # seconds a transition overlaps the previous scene

PAPER = "#ece6d8"
INK = "#1b1915"
YELLOW = "#f2c419"
RED = "#d2232a"
GREEN = "#3f7a4a"
BLUE = "#2f6f9f"
CREAM = "#f3eee0"

ROOT: Path = Path(".")
TIMING: dict = {}
SCENES: dict = {}
PHRASES: dict = {}
TOTAL: float = 0.0


def init(build_file: str, hold: float = 1.0, palette: dict | None = None, shift: int = SHIFT) -> None:
    """Load timing.json next to build.py. hold = seconds the last scene stays after the last word.
    palette may override PAPER, INK, YELLOW, RED, GREEN, BLUE, CREAM (e.g. a brand's colours)."""
    global ROOT, TOTAL, SHIFT
    ROOT = Path(build_file).resolve().parent
    # filled in place, so names imported with `from vedit.rig import *` see the data
    TIMING.clear(); TIMING.update(json.loads((ROOT / "timing.json").read_text()))
    SCENES.clear(); SCENES.update({s["id"]: s for s in TIMING["scenes"]})
    PHRASES.clear(); PHRASES.update({p["n"]: p for p in TIMING["phrases"]})
    TIMING["scenes"][-1]["dur"] = round(TIMING["scenes"][-1]["dur"] + hold, 3)
    TOTAL = round(TIMING["total"] + hold, 2)
    SHIFT = shift
    for k, v in (palette or {}).items():
        globals()[k.upper()] = v


def ph(scene: str, n: int, i: int = 0, nudge: float = 0.0) -> float:
    """Scene-local time (s) of word i (0-based) in phrase n (1-based line of script.txt). Never before 0.1."""
    words = PHRASES[n]["words"]
    w = words[min(i, len(words) - 1)]
    return round(max(0.1, w["start"] - SCENES[scene]["start"] + nudge), 3)


def fill(tpl: str, **vals) -> str:
    for k, v in vals.items():
        tpl = tpl.replace(f"<<{k}>>", str(v))
    return tpl


def chars(text: str) -> str:
    return "".join(f'<span class="ch">{"&nbsp;" if c == " " else c}</span>' for c in text)


def cut(id_: str, name: str, x: int, y: int, w: int, z: int = 1) -> str:
    return f'<img id="{id_}" class="cut" src="assets/cut/{name}.png" style="left:{x}px;top:{y}px;width:{w}px;z-index:{z}">'


def label(id_: str, text: str, x: int, y: int, size: int = 40, kind: str = "paper", rot: float = -2) -> str:
    return (f'<div id="{id_}" class="abs ui" style="left:{x}px;top:{y}px;z-index:20"><div class="lbl {kind}" '
            f'style="font-size:{size}px;transform:rotate({rot}deg)">{chars(text)}</div></div>')


def stamp(id_: str, text: str, x: int, y: int, size: int = 56, color: str | None = None, rot: float = -6) -> str:
    color = color or RED
    return (f'<div id="{id_}" class="abs ui" style="left:{x}px;top:{y}px;z-index:21"><div class="stamp" '
            f'style="font-size:{size}px;color:{color};border-color:{color};transform:rotate({rot}deg)">{text}</div></div>')


def torn_strip(id_: str, tex: str, x: int, y: int, w: int, h: int, seed: int, z: int = 2) -> str:
    """A strip of textured paper with a torn top edge (for the ground cutaway)."""
    import random
    r = random.Random(seed)
    pts = [f"{i * 100 / 24:.1f}% {r.uniform(0, 9):.1f}px" for i in range(25)]
    clip = "polygon(" + ", ".join(pts) + ", 100% 100%, 0 100%)"
    if x <= 40 and w >= 1000:  # full-width strips bleed past the frame so parallax never shows an edge
        x, w = -140, 1360
    return (f'<div id="{id_}" class="abs strip" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;z-index:{z};'
            f'background:url(assets/tex/{tex}.jpg) center/cover;clip-path:{clip}"></div>')


# ---------------------------------------------------------------- motion helpers (GSAP strings)

def _t(t: float) -> float:
    """Entrances never start before 0.05 s: a negative start would run before hide() and leave the element invisible."""
    return round(max(0.05, t), 3)


def pop(sel: str, t: float, dur: float = 0.45, origin: str = "50% 100%") -> str:
    t = _t(t)
    return (f'tl.fromTo("{sel}", {{ scale: 0, opacity: 1, transformOrigin: "{origin}" }}, '
            f'{{ scale: 1, duration: {dur}, ease: "{EASE_POP}" }}, {t});\n')


def rise(sel: str, t: float, dy: int = 500, dur: float = 0.7) -> str:
    t = _t(t)
    return f'tl.fromTo("{sel}", {{ y: {dy}, opacity: 1 }}, {{ y: 0, duration: {dur}, ease: "power3.out" }}, {t});\n'


def slide(sel: str, t: float, dx: int, dur: float = 0.7, ease: str = "power3.out") -> str:
    t = _t(t)
    return f'tl.fromTo("{sel}", {{ x: {dx}, opacity: 1 }}, {{ x: 0, duration: {dur}, ease: "{ease}" }}, {t});\n'


def hide(sel: str) -> str:
    return f'tl.set("{sel}", {{ opacity: 0 }}, 0);\n'


TORN = "0% 5%, 3% 0%, 35% 4%, 70% 0%, 100% 3%, 99% 55%, 100% 97%, 65% 100%, 30% 96%, 4% 100%, 0% 94%, 1% 45%"
TORN_START = "0% 5%, 0% 0%, 0% 4%, 0% 0%, 0% 3%, 0% 55%, 0% 97%, 0% 100%, 0% 96%, 0% 100%, 0% 94%, 0% 45%"


def type_in(sel: str, t: float, per: float = 0.04, n: int = 16) -> str:
    """Typewriter for label(): the torn strip grows left to right while the letters appear (n ~ letter count)."""
    t = _t(t)
    grow = round(min(0.6, max(0.2, per * n)), 3)
    return (f'tl.fromTo("{sel}", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.01 }}, {t});\n'
            f'tl.fromTo("{sel} .lbl", {{ clipPath: "polygon({TORN_START})" }}, {{ clipPath: "polygon({TORN})", duration: {grow}, ease: "power2.out" }}, {t});\n'
            f'tl.fromTo("{sel} .ch", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.01, stagger: {per} }}, {t});\n')


def slam(sel: str, t: float, scale: float = 2.2) -> str:
    t = _t(t)
    return (f'tl.fromTo("{sel}", {{ opacity: 0, scale: {scale} }}, {{ opacity: 1, scale: 1, duration: 0.16, ease: "power4.in" }}, {t});\n'
            f'tl.to("{sel}", {{ keyframes: [{{ x: -7 }}, {{ x: 6 }}, {{ x: -3 }}, {{ x: 0 }}], duration: 0.12 }}, {round(t + 0.16, 3)});\n')


def wipe(sel: str, t: float, dur: float = 0.8, ease: str = "power1.inOut") -> str:
    t = _t(t)
    return f'tl.fromTo("{sel}", {{ clipPath: "inset(0 100% 0 0)" }}, {{ clipPath: "inset(0 0% 0 0)", duration: {dur}, ease: "{ease}" }}, {t});\n'


def shake(sel: str, t: float, amp: int = 12) -> str:
    t = _t(t)
    return (f'tl.to("{sel}", {{ keyframes: [{{ x: -{amp}, y: {amp // 2} }}, {{ x: {amp}, y: -{amp // 2} }}, {{ x: -{amp // 2}, y: {amp // 3} }}, '
            f'{{ x: 0, y: 0 }}], duration: 0.28 }}, {t});\n')


def bob(sel: str, t: float, n: int = 6, amp: int = 12, dur: float = 1.4) -> str:
    t = _t(t)
    frames = ", ".join(f"{{ y: {-amp if k % 2 == 0 else 0} }}" for k in range(n * 2))
    return f'tl.to("{sel}", {{ keyframes: [{frames}], duration: {dur}, ease: "none" }}, {t});\n'


def count(sel: str, t: float, a: float, b: float, dur: float, var: str) -> str:
    t = _t(t)
    return (f'const {var} = {{ v: {a} }};\n'
            f'tl.fromTo({var}, {{ v: {a} }}, {{ v: {b}, duration: {dur}, ease: "power2.out", '
            f'onUpdate: () => {{ document.querySelector("{sel}").textContent = Math.round({var}.v); }} }}, {t});\n')




# ---------------------------------------------------------------- Vox devices

def stagger_for(n: int, budget: float = 0.45, most: float = 0.1) -> float:
    """Per-item stagger that keeps a whole cascade under `budget` seconds (motion rule: total stagger < 0.5 s)."""
    return round(min(most, budget / max(1, n - 1)), 3)


def marker(id_: str, text: str, x: int, y: int, size: int = 64, color: str | None = None, rot: float = -1.5) -> str:
    """Ink text with a highlighter stroke swiped behind it (animate with highlight())."""
    color = color or YELLOW
    return (f'<div id="{id_}" class="abs ui" style="left:{x}px;top:{y}px;z-index:20">'
            f'<div class="mark" style="font-size:{size}px;transform:rotate({rot}deg)"><span class="bar" style="background:{color}"></span>'
            f'<span class="tx">{text}</span></div></div>')


def highlight(sel: str, t: float, dur: float = 0.4) -> str:
    """Text fades up, then the marker swipes left to right behind it."""
    t = _t(t)
    return (f'tl.fromTo("{sel}", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.3, ease: "{EASE_IN}" }}, {t});\n'
            f'tl.fromTo("{sel} .bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {dur}, ease: "power2.out" }}, {round(t + 0.15, 3)});\n')


def headline(id_: str, text: str, x: int, y: int, size: int = 84, width: int = 940, color: str | None = None) -> str:
    """Big serif headline whose words rise out of masks one after another (animate with words_in())."""
    words = "".join(f'<span class="m"><span class="w">{w}</span></span> ' for w in text.split())
    return (f'<div id="{id_}" class="abs ui" style="left:{x}px;top:{y}px;z-index:20">'
            f'<div class="head" style="font-size:{size}px;width:{width}px;color:{color or INK}">{words.strip()}</div></div>')


def words_in(sel: str, t: float, n_words: int = 6, dur: float = 0.55) -> str:
    t = _t(t)
    return (f'tl.set("{sel}", {{ opacity: 1 }}, {t});\n'
            f'tl.fromTo("{sel} .w", {{ yPercent: 110 }}, {{ yPercent: 0, duration: {dur}, ease: "{EASE_IN}", stagger: {stagger_for(n_words)} }}, {t});\n')


def circle(id_: str, x: int, y: int, w: int, h: int, color: str | None = None, stroke: int = 10, z: int = 9) -> str:
    """Hand-drawn ellipse around something: one marker-pen loop that runs a little past its start. Animate with draw()."""
    import math
    cx, cy, rx, ry = w / 2, h / 2, w / 2 - stroke, h / 2 - stroke
    pts = []
    for k in range(73):
        a = math.radians(-110 + k * 5.3)                      # 380 degrees: overshoots the start
        wob = 1 + 0.035 * math.sin(3 * a + 0.7)               # slight hand wobble
        pts.append(f"{cx + rx * wob * math.cos(a):.1f} {cy + ry * wob * math.sin(a) + k * 0.25:.1f}")
    d = "M " + " L ".join(pts)
    return (f'<svg id="{id_}" class="abs" style="left:{x}px;top:{y}px;z-index:{z};overflow:visible" width="{w}" height="{h}">'
            f'<path d="{d}" fill="none" stroke="{color or RED}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round" '
            f'pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/></svg>')


def arrow(id_: str, x1: int, y1: int, x2: int, y2: int, bend: float = 0.25, color: str | None = None, stroke: int = 10, z: int = 9) -> str:
    """Curved hand-drawn arrow from (x1,y1) to (x2,y2) in layer coordinates. Animate with draw()."""
    import math
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    dx, dy = x2 - x1, y2 - y1
    cx, cy = mx - dy * bend, my + dx * bend
    ang = math.atan2(y2 - cy, x2 - cx)
    head = [(x2, y2), (x2 - 34 * math.cos(ang - 0.45), y2 - 34 * math.sin(ang - 0.45)), (x2 - 34 * math.cos(ang + 0.45), y2 - 34 * math.sin(ang + 0.45))]
    c = color or RED
    return (f'<svg id="{id_}" class="abs" style="left:0;top:0;z-index:{z};overflow:visible" width="1080" height="1920">'
            f'<path d="M {x1} {y1} Q {cx:.0f} {cy:.0f} {x2} {y2}" fill="none" stroke="{c}" stroke-width="{stroke}" stroke-linecap="round" '
            f'pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>'
            f'<polyline class="hd" points="{" ".join(f"{a:.0f},{b:.0f}" for a, b in [head[1], head[0], head[2]])}" fill="none" stroke="{c}" '
            f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round" opacity="0"/></svg>')


def draw(sel: str, t: float, dur: float = 0.5) -> str:
    """Draw a circle() or arrow() like a pen stroke."""
    t = _t(t)
    return (f'tl.fromTo("{sel} path", {{ strokeDashoffset: 1 }}, {{ strokeDashoffset: 0, duration: {dur}, ease: "power2.inOut" }}, {t});\n'
            f'tl.fromTo("{sel} .hd", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.08 }}, {round(t + dur - 0.05, 3)});\n')


def cam(p: str, t: float, x: float = 0, y: float = 0, zoom: float = 1.0, dur: float = 0.9) -> str:
    """Camera move inside a scene: pan by (x, y) px and zoom, eased. Positive x moves the view right
    (the world slides left). Use it to travel from one detail to the next instead of cutting."""
    t = _t(t)
    return f'tl.to("#{p}-push", {{ x: {-x}, y: {-y}, scale: {zoom}, duration: {dur}, ease: "{EASE_MOVE}" }}, {t});\n'


def float_(sel: str, t: float, until: float, amp: float = 8, rot: float = 1.2, period: float = 2.4) -> str:
    """Ambient life: a gentle sine bob and sway from t until `until` (scene-local seconds)."""
    t = _t(t)
    reps = max(0, int((until - t) / (period / 2)) - 1)
    return (f'tl.to("{sel}", {{ y: "-={amp}", rotation: "+={rot}", duration: {period / 2}, ease: "{EASE_AMBIENT}", '
            f'yoyo: true, repeat: {reps} }}, {t});\n')


def exit_(sel: str, t: float, to: str = "down", dur: float = 0.3) -> str:
    """Leave the frame (shorter than an entrance, accelerating). to: down, up, left, right, fade."""
    t = _t(t)
    vec = {"down": "y: 600", "up": "y: -600", "left": "x: -900", "right": "x: 900", "fade": "y: 20"}[to]
    return f'tl.to("{sel}", {{ {vec}, opacity: 0, duration: {dur}, ease: "{EASE_OUT}" }}, {t});\n'


def total() -> float:
    """Video length in seconds including the end hold (use this, not the TOTAL name, inside build.py)."""
    return TOTAL


def at(scene: str, n: int, i: int = 0, nudge: float = 0.0) -> float:
    """Absolute video time of word i in phrase n (for sound cues)."""
    return SCENES[scene]["start"] + ph(scene, n, i, nudge)


# ---------------------------------------------------------------- scene shell

def base_css() -> str:
    return f"""
#root {{ position: absolute; inset: 0; overflow: hidden; }}
.sheet {{ position: absolute; inset: 0; overflow: hidden; background: {PAPER}; box-shadow: 0 -30px 60px rgba(30,20,10,.45); }}
.bg {{ position: absolute; inset: 0; background: url(assets/tex/paper-light.jpg) center / cover; }}
.cam, .lay {{ position: absolute; inset: 0; }}
.stage {{ position: absolute; inset: 0; perspective: {PERSPECTIVE}px; perspective-origin: 50% 45%; }}
.push {{ position: absolute; inset: 0; transform-style: preserve-3d; }}
.abs {{ position: absolute; }}
.cut {{ position: absolute; display: block; height: auto; filter: drop-shadow(0 10px 14px rgba(40,30,15,.35)); }}
.strip {{ box-shadow: 0 8px 18px rgba(0,0,0,.3); }}
.lbl {{ display: inline-block; font-family: 'Playfair Display', serif; font-weight: 900; line-height: 1; padding: 12px 20px 9px; white-space: nowrap;
  box-shadow: 0 6px 14px rgba(0,0,0,.25); clip-path: polygon({TORN}); }}
.lbl.paper {{ background: {CREAM}; color: {INK}; }}
.lbl.yellow {{ background: {YELLOW}; color: {INK}; }}
.lbl.red {{ background: {RED}; color: #fff; }}
.cut.smoke {{ filter: grayscale(1) brightness(.62) drop-shadow(0 10px 14px rgba(40,30,15,.35)); }}
.lbl.dark {{ background: {INK}; color: {CREAM}; font-family: 'Inter', sans-serif; letter-spacing: .06em; }}
.stamp {{ display: inline-block; border: 9px solid; font-family: 'Archivo Black', sans-serif; text-transform: uppercase; line-height: 1;
  padding: 14px 22px 9px; letter-spacing: .04em; mix-blend-mode: multiply; opacity: .92; white-space: nowrap; background: rgba(243,238,224,.55); }}
.big {{ font-family: 'League Gothic', 'Oswald', sans-serif; color: {INK}; line-height: .85; font-variant-numeric: tabular-nums; }}
.ch {{ display: inline-block; }}
.mark {{ position: relative; display: inline-block; font-family: 'Playfair Display', serif; font-weight: 900; line-height: 1.05; color: {INK}; white-space: nowrap; }}
.mark .bar {{ position: absolute; left: -10px; right: -10px; top: 18%; bottom: 4%; transform-origin: 0 50%; transform: skewX(-8deg); opacity: .85; }}
.mark .tx {{ position: relative; }}
.head {{ font-family: 'Playfair Display', serif; font-weight: 900; line-height: 1.02; color: {INK}; }}
.head .m {{ display: inline-block; overflow: hidden; vertical-align: top; padding: 0 .08em .06em 0; }}
.head .w {{ display: inline-block; }}
"""


UI_RE = re.compile(r'<div id="[^"]+" class="abs ui"[^>]*><div[^>]*>.*?</div></div>', re.S)

TRANSITIONS = ("paper", "whip", "zoom", "cut")


def scene(p: str, back: str, mid: str, front: str, js: str, drift: tuple = (-18, -45, -90), push: float = 1.06,
          enter: str = "paper", dof: bool = True) -> str:
    """One scene. back/mid/front sit at real depths (DEPTH) under a perspective camera that dollies in by `push`
    and drifts sideways by `drift` px per layer, all eased. `enter` is how the scene arrives over the previous one:
    paper (slides up like a new sheet), whip (fast pan with motion blur), zoom (pushes through a blur), cut.
    The transition overlaps the previous scene by OVERLAP s; scene-local times (ph) are unaffected.
    dof: soft-focus the back layer like a shallow depth of field."""
    if enter not in TRANSITIONS:
        raise SystemExit(f"scene {p}: enter must be one of {TRANSITIONS}")
    first = p == TIMING["scenes"][0]["id"]
    ov = 0.0 if first or enter == "cut" else OVERLAP
    SCENES[p]["overlap"] = ov
    dur = SCENES[p]["dur"]
    ui = "".join(UI_RE.findall(back + mid + front))
    back, mid, front = (UI_RE.sub("", x) for x in (back, mid, front))
    dolly = round(PERSPECTIVE * (1 - 1 / push), 1) if push != 1.0 else 0
    depth = "".join(f'tl.set("#{p}-{n}", {{ z: {z}, scale: {round((PERSPECTIVE - z) / PERSPECTIVE, 4)} }}, 0);\n' for n, z in DEPTH.items())
    move = (f'tl.fromTo("#{p}-push", {{ z: 0 }}, {{ z: {dolly}, duration: {dur}, ease: "{EASE_AMBIENT}" }}, 0);\n' if dolly else "")
    move += "".join(f'tl.fromTo("#{p}-{n}", {{ x: 0 }}, {{ x: {d}, duration: {dur}, ease: "{EASE_AMBIENT}" }}, 0);\n'
                    for n, d in zip(("back", "mid", "front"), drift))
    blur = f'tl.set("#{p}-back", {{ filter: "blur(1.6px)" }}, 0);\n' if dof else ""
    trans = {
        "paper": f'master.fromTo("#{p}-sheet", {{ y: 2100, rotation: 3 }}, {{ y: 0, rotation: 0, duration: {ov + 0.1}, ease: "{EASE_IN}" }}, 0);\n',
        "whip": f'master.fromTo("#{p}-sheet", {{ x: 1200, filter: "blur(18px)" }}, {{ x: 0, filter: "blur(0px)", duration: {ov}, ease: "power4.out" }}, 0);\n',
        "zoom": f'master.fromTo("#{p}-sheet", {{ scale: 1.35, opacity: 0, filter: "blur(14px)" }}, {{ scale: 1, opacity: 1, filter: "blur(0px)", duration: {ov}, ease: "{EASE_IN}" }}, 0);\n',
        "cut": "",
    }[enter] if ov else ""
    return fill(f"""<template>
  <style>
{base_css()}
  </style>
  <div id="root" data-composition-id="<<p>>" data-width="{W}" data-height="{H}">
    <div id="<<p>>-sheet" class="sheet">
      <div class="bg"></div>
      <div id="<<p>>-cam" class="cam" style="top:{SHIFT}px;bottom:-{SHIFT}px" data-layout-allow-overflow data-layout-allow-overlap>
        <div class="stage" data-layout-allow-overflow data-layout-allow-overlap>
          <div id="<<p>>-push" class="push" data-layout-allow-overflow data-layout-allow-overlap>
            <div id="<<p>>-back" class="lay" data-layout-allow-overflow data-layout-allow-overlap>{back}</div>
            <div id="<<p>>-mid" class="lay" data-layout-allow-overflow data-layout-allow-overlap>{mid}</div>
            <div id="<<p>>-front" class="lay" data-layout-allow-overflow data-layout-allow-overlap>{front}</div>
          </div>
        </div>
        <div id="<<p>>-ui" class="lay" data-layout-allow-overlap>{ui}</div>
      </div>
    </div>
  </div>
  <script>
    const master = gsap.timeline({{ paused: true }});
    // Scene-local times are shifted by the transition overlap; anything at time 0 (hidden states, depth,
    // camera drift) applies from the first frame of the transition so the incoming sheet is already set.
    const OV = {ov};
    const at = (p) => (typeof p === "number" && p > 0 ? p + OV : 0);
    const tl = {{
      set: (t, v, p) => master.set(t, v, at(p)),
      to: (t, v, p) => master.to(t, v, at(p)),
      from: (t, v, p) => master.from(t, v, at(p)),
      fromTo: (t, a, b, p) => master.fromTo(t, a, b, at(p)),
    }};
{depth}{blur}{move}{js}
{trans}    window.__timelines["<<p>>"] = master;
  </script>
</template>
""", p=p)


def transition_time(p: str) -> float:
    """Absolute time a scene's entrance transition starts (for its whoosh)."""
    return round(SCENES[p]["start"] - SCENES[p].get("overlap", OVERLAP if p != TIMING["scenes"][0]["id"] else 0), 3)


def lawn(id_: str, y: int = 860, z: int = 2) -> str:
    return (f'<div id="{id_}" class="abs" style="left:-160px;top:{y}px;width:1400px;height:{1960 - y}px;z-index:{z};background:#7d9a55;'
            f'clip-path:polygon(0 6%, 12% 2%, 30% 5%, 50% 0, 70% 4%, 88% 1%, 100% 5%, 100% 100%, 0 100%)"></div>')

def drops(p: str, n: int, x0: int, y0: int) -> str:
    return "".join(f'<div id="{p}-dr{i}" class="abs" style="left:{x0 + i * 95}px;top:{y0}px;width:20px;height:30px;z-index:9;'
                   f'border-radius:50% 50% 50% 50% / 60% 60% 40% 40%;background:#4f8fb8"></div>' for i in range(n))


def steam(p: str, xs: list, y: int) -> str:
    return "".join(f'<div id="{p}-sm{i}" class="abs" style="left:{x}px;top:{y}px;width:70px;height:170px;z-index:8;border-radius:50%;'
                   f'background:radial-gradient(ellipse, rgba(255,255,255,.8), rgba(255,255,255,0) 70%)"></div>' for i, x in enumerate(xs))


def steam_js(p: str, n: int, t: float, dur: float = 2.6) -> str:
    t = _t(t)
    return "".join(f'tl.fromTo("#{p}-sm{i}", {{ y: 40, opacity: 0 }}, {{ keyframes: [{{ y: 0, opacity: .9 }}, {{ y: -150, opacity: 0 }}], duration: {dur}, ease: "none" }}, {round(t + i * 0.3, 3)});\n'
                   for i in range(n))




# ---------------------------------------------------------------- scenery

def sky(id_: str, color: str = "#a9cfdc") -> str:
    return f'<div id="{id_}" class="abs" style="left:-160px;top:-260px;width:1400px;height:1500px;z-index:0;background:{color}"></div>'


def fences(p: str, y: int = 760) -> str:
    return "".join(cut(f"{p}-fn{i}", "fence", -120 + i * 470, y, 520, 1) for i in range(3))


def deck(id_: str, x: int, y: int, w: int, h: int, z: int = 2) -> str:
    return (f'<div id="{id_}" class="abs strip" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;z-index:{z};'
            f'background:repeating-linear-gradient(0deg,#9a6a3e 0 46px,#6e4826 46px 52px);'
            f'clip-path:polygon(0 3%, 30% 0, 62% 2%, 100% 0, 100% 100%, 0 100%)"></div>')


FLAME = ("M50 0 C58 28 96 48 92 84 C90 110 72 126 50 126 C28 126 10 110 8 84 C6 60 30 52 34 30 C40 40 44 44 46 46 C48 30 50 16 50 0 Z")


def flames(p: str, xs: list, y: int, size: int = 120) -> str:
    return "".join(f'<svg id="{p}-fl{i}" class="abs" style="left:{x}px;top:{y}px;z-index:7;overflow:visible" width="{size}" height="{int(size * 1.26)}" '
                   f'viewBox="0 0 100 126"><path d="{FLAME}" fill="#e8461c"/><path d="{FLAME}" fill="#f7a21b" transform="translate(20 38) scale(.6)"/>'
                   f'<path d="{FLAME}" fill="#ffe27a" transform="translate(33 72) scale(.34)"/></svg>' for i, x in enumerate(xs))


def flames_js(p: str, n: int, t: float, scale: float = 1.0, dur: float = 1.2) -> str:
    t = _t(t)
    return "".join(f'tl.fromTo("#{p}-fl{i}", {{ scale: 0, opacity: 1, transformOrigin: "50% 100%" }}, '
                   f'{{ keyframes: [{{ scale: {scale}, duration: 0.25 }}, {{ scale: {scale * 0.75}, duration: 0.2 }}, {{ scale: {scale * 1.1}, duration: 0.2 }}, '
                   f'{{ scale: {scale * 0.85}, duration: {dur - 0.65} }}] }}, {round(t + i * 0.06, 3)});\n' for i in range(n))


def smoke(p: str, spots: list) -> str:
    return "".join(cut(f"{p}-sk{i}", "cloud_cream", x, y, w, 9).replace('class="cut"', 'class="cut smoke"')
                   for i, (x, y, w) in enumerate(spots))


def smoke_js(p: str, n: int, t: float, step: float = 0.18) -> str:
    t = _t(t)
    return "".join(f'tl.fromTo("#{p}-sk{i}", {{ scale: 0.2, y: 260, opacity: 0, transformOrigin: "50% 100%" }}, '
                   f'{{ scale: 1, y: 0, opacity: 0.95, duration: 1.1, ease: "power2.out" }}, {round(t + i * step, 3)});\n' for i in range(n))


def ring(p: str, n: int, cx: int, cy: int, r: int, color: str | None = None) -> str:
    color = color or RED
    return "".join(f'<div id="{p}-rg{i}" class="abs" style="left:{cx - r}px;top:{cy - r}px;width:{2 * r}px;height:{2 * r}px;z-index:8;'
                   f'border-radius:50%;border:10px solid {color}"></div>' for i in range(n))


def ring_js(p: str, n: int, t: float, every: float = 0.35, reps: int = 2) -> str:
    t = _t(t)
    out = ""
    for k in range(reps):
        for i in range(n):
            out += (f'tl.fromTo("#{p}-rg{i}", {{ scale: 0.3, opacity: 1 }}, {{ scale: 1.6, opacity: 0, duration: 0.6, ease: "power1.out", immediateRender: false }}, '
                    f'{round(t + (k * n + i) * every, 3)});\n')
    return hide(",".join(f"#{p}-rg{i}" for i in range(n))) + out


def grate(id_: str, x: int, y: int, w: int, h: int, z: int = 4, bar: int = 30, gap: int = 26, gap_color: str = "#0d0c0b") -> str:
    return (f'<div id="{id_}" class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;z-index:{z};border-radius:22px;'
            f'border:16px solid #171615;box-shadow:0 18px 30px rgba(0,0,0,.4);'
            f'background:repeating-linear-gradient(90deg,#3b3936 0,#57534e {bar // 2}px,#2a2826 {bar}px,{gap_color} {bar}px {bar + gap}px)"></div>')


def wobble(sel: str, t: float, dur: float, amp: float = 3) -> str:
    t = _t(t)
    return (f'tl.to("{sel}", {{ keyframes: [{{ rotation: -{amp} }}, {{ rotation: {amp} }}, {{ rotation: -{amp} }}, {{ rotation: {amp} }}, {{ rotation: 0 }}], '
            f'duration: {dur}, transformOrigin: "50% 100%" }}, {t});\n')



# ---------------------------------------------------------------- captions

def _norm(word: str) -> str:
    return re.sub(r"[^\w$%'-]", "", word.upper())


def caption_words(caption_text: dict, no_caption: set) -> list[dict]:
    """Script words (with caption_text swaps, e.g. "twelve" -> "12") on whisper timings; spread by length when counts differ."""
    out = []
    for p in TIMING["phrases"]:
        if p["scene"] in no_caption:
            continue
        text = p["text"]
        for a, b in caption_text.items():
            text = text.replace(a, b)
        script = re.sub(r"\s+", " ", text).strip().split(" ")
        ws = p["words"]
        if len(script) == len(ws):
            times = [(w["start"], w["end"]) for w in ws]
        else:
            t0, t1 = ws[0]["start"], ws[-1]["end"]
            weights = [len(s) + 2 for s in script]
            acc, times = 0, []
            for wgt in weights:
                a = t0 + (t1 - t0) * acc / sum(weights)
                acc += wgt
                times.append((round(a, 3), round(t0 + (t1 - t0) * acc / sum(weights), 3)))
        for t, (s, e) in zip(script, times):
            out.append({"text": t.upper(), "start": s, "end": e, "n": p["n"]})
    return out


def caption_groups(caption_text: dict, no_caption: set) -> list[dict]:
    words = caption_words(caption_text, no_caption)
    groups, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        nxt = words[k + 1] if k + 1 < len(words) else None
        if len(cur) == 3 or w["text"][-1] in ".,?!" or nxt is None or nxt["n"] != w["n"] or nxt["start"] - w["end"] >= 0.2:
            groups.append(cur)
            cur = []
    out = []
    for g, ws in enumerate(groups):
        start = max(0.15, ws[0]["start"] - 0.04)
        nstart = groups[g + 1][0]["start"] - 0.04 if g + 1 < len(groups) else TOTAL
        out.append({"words": ws, "start": round(start, 3), "end": round(min(nstart, ws[-1]["end"] + 0.45), 3)})
    return out


def captions(key_words: set, red_words: set, caption_text: dict, no_caption: set) -> str:
    """Bold word captions, 3 words at a time. Numbers and key_words get a yellow box, red_words a red one."""
    key, red = {_norm(w) for w in key_words}, {_norm(w) for w in red_words}

    def emphasis(text: str) -> str:
        n = _norm(text)
        return "red" if n in red else "hl" if (re.search(r"\d", n) or n in key) else ""

    items, js = "", ""
    for i, g in enumerate(caption_groups(caption_text, no_caption)):
        spans = ""
        for j, w in enumerate(g["words"]):
            e = emphasis(w["text"])
            spans += f'<span id="cap{i}-{j}" class="w {e}">{w["text"]}</span> '
            if e:
                js += (f'tl.fromTo("#cap{i}-{j}", {{ scale: 1.5, rotation: -5 }}, {{ scale: 1, rotation: -2, duration: 0.18, ease: "back.out(2.2)" }}, '
                       f'{round(max(g["start"], w["start"] - 0.02), 3)});\n')
        items += (f'<div id="cap{i}" class="cap clip" data-start="{g["start"]}" data-duration="{round(g["end"] - g["start"], 3)}" '
                  f'data-track-index="1"><div id="cap{i}-in" class="in">{spans.strip()}</div></div>\n')
        js += f'tl.fromTo("#cap{i}-in", {{ y: 14, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.12, ease: "power2.out" }}, {g["start"]});\n'
    return f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; }}
    .cap {{ position: absolute; left: 0; width: {W}px; top: {CAPTION_TOP}px; text-align: center; overflow: visible; }}
    .cap .in {{ display: inline-block; }}
    .w {{ display: inline-block; font: 900 56px 'Inter', sans-serif; letter-spacing: .01em; color: #fff;
      -webkit-text-stroke: 11px {INK}; paint-order: stroke fill; text-shadow: 0 5px 0 rgba(0,0,0,.3); margin: 0 3px; }}
    .w.hl, .w.red {{ -webkit-text-stroke: 0; text-shadow: none; padding: 6px 14px 2px; font-size: 64px; box-shadow: 0 5px 0 rgba(0,0,0,.28); }}
    .w.hl {{ background: {YELLOW}; color: {INK}; }}
    .w.red {{ background: {RED}; color: #fff; }}
  </style>
  <div id="root" data-composition-id="captions" data-width="{W}" data-height="{H}">
{items}  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{js}    window.__timelines["captions"] = tl;
  </script>
</template>
"""


def overlay() -> str:
    """Moving film grain and a soft vignette over everything."""
    js = (f'const grain = document.querySelector("#ov-grain"); const clock = {{ t: 0 }};\n'
          f'tl.fromTo(clock, {{ t: 0 }}, {{ t: {TOTAL}, duration: {TOTAL}, ease: "none", onUpdate: () => {{\n'
          f'  const k = Math.floor(clock.t * 12); const h = (n) => ((Math.sin(n * 127.1 + k * 311.7) * 43758.5453) % 1 + 1) % 1;\n'
          f'  grain.style.transform = `translate(${{Math.round(h(1) * 100 - 50)}}px, ${{Math.round(h(2) * 100 - 50)}}px)`; }} }}, 0);\n')
    return f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; }}
    #ov-grain {{ position: absolute; inset: -60px; background: url(assets/tex/grain.png); opacity: .1; mix-blend-mode: overlay; }}
    #ov-vig {{ position: absolute; inset: 0; background: radial-gradient(ellipse at 50% 42%, rgba(0,0,0,0) 58%, rgba(40,28,12,.32) 100%); }}
  </style>
  <div id="root" data-composition-id="overlay" data-width="{W}" data-height="{H}">
    <div id="ov-grain" data-layout-ignore></div>
    <div id="ov-vig" data-layout-ignore></div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{js}    window.__timelines["overlay"] = tl;
  </script>
</template>
"""


# ---------------------------------------------------------------- assembly

_DUR: dict = {}


def sound_length(name: str) -> float:
    if name not in _DUR:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                              str(ROOT / "assets" / "sfx" / f"{name}.mp3")], capture_output=True, text=True)
        _DUR[name] = float(out.stdout.strip() or 0.5)
    return _DUR[name]


def index(cues: list) -> str:
    hosts = ""
    for k, sc in enumerate(TIMING["scenes"]):  # scenes alternate two tracks so a transition can overlap the previous scene
        ov = sc.get("overlap", 0.0)
        hosts += (f'      <div id="{sc["id"]}" data-composition-id="{sc["id"]}" data-composition-src="compositions/{sc["id"]}.html" '
                  f'data-start="{round(sc["start"] - ov, 3)}" data-duration="{round(sc["dur"] + ov, 3)}" data-track-index="{1 + k % 2}" '
                  f'data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:{1 + k}"></div>\n')
    hosts += (f'      <div id="overlay" data-composition-id="overlay" data-composition-src="compositions/overlay.html" data-start="0" '
              f'data-duration="{TOTAL}" data-track-index="3" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:90"></div>\n'
              f'      <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" '
              f'data-duration="{TOTAL}" data-track-index="4" data-track-kind="captions" data-width="{W}" data-height="{H}" style="z-index:95"></div>\n')
    vo_len = TIMING["total"]
    audio = f'      <audio id="vo" class="clip" src="assets/vo/voice.wav" data-start="0" data-duration="{vo_len}" data-track-index="5" data-volume="1"></audio>\n'
    lane_end: list = []
    for k, (f, t, v) in enumerate(sorted(cues, key=lambda c: c[1])):
        d = min(sound_length(f), round(TOTAL - t, 3))
        if d <= 0.05:
            continue
        lane = next((i for i, e in enumerate(lane_end) if e <= t), len(lane_end))
        if lane == len(lane_end):
            lane_end.append(0.0)
        lane_end[lane] = t + d
        audio += (f'      <audio id="sfx{k}" class="clip" src="assets/sfx/{f}.mp3" data-start="{t}" data-duration="{round(d, 3)}" '
                  f'data-track-index="{6 + lane}" data-volume="{v}"></audio>\n')
    return f"""<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="assets/vendor/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: {W}px; height: {H}px; overflow: hidden; background: {PAPER}; }}
      #root {{ position: relative; width: 100%; height: 100%; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="{W}" data-height="{H}">
{hosts}{audio}    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""


def build(builders: list, sfx=None, key_words: set = frozenset(), red_words: set = frozenset(),
          caption_text: dict | None = None, no_caption: set = frozenset()) -> None:
    """Write compositions/*.html and index.html. builders: [(scene_id, fn)] in script order.
    sfx: function returning [(sound, absolute_time, volume)]. no_caption: scene ids without captions (end cards)."""
    ids = [s["id"] for s in TIMING["scenes"]]
    names = [n for n, _ in builders]
    if names != ids:
        raise SystemExit(f"BUILDERS {names} must match the scenes in script.txt, in order: {ids}")
    (ROOT / "compositions").mkdir(exist_ok=True)
    html = ""
    for name, fn in builders:
        out = fn()
        html += out
        (ROOT / "compositions" / f"{name}.html").write_text(out)
    caps = captions(set(key_words), set(red_words), caption_text or {}, set(no_caption))
    (ROOT / "compositions" / "captions.html").write_text(caps)
    (ROOT / "compositions" / "overlay.html").write_text(overlay())
    cues = [(f, round(max(0.0, t), 3), v) for f, t, v in (sfx() if sfx else [])]
    unknown = sorted({f for f, _, _ in cues if not (ROOT / "assets" / "sfx" / f"{f}.mp3").exists()})
    if unknown:
        raise SystemExit(f"unknown sounds {unknown}; available: {sorted(p.stem for p in (ROOT / 'assets' / 'sfx').glob('*.mp3'))}")
    (ROOT / "index.html").write_text(index(cues))
    missing = sorted({m for m in re.findall(r"assets/cut/([\w-]+)\.png", html) if not (ROOT / "assets" / "cut" / f"{m}.png").exists()})
    ids_used = re.findall(r'id="([^"]+)"', html)
    dupes = sorted({i for i in ids_used if i != "root" and ids_used.count(i) > 1})
    groups = caps.count('class="cap clip')
    print(f"built {len(builders)} scenes, {groups} caption groups, {len(cues)} sounds, {TOTAL}s")
    if missing:
        print(f"MISSING images in assets/cut: {missing}")
    if dupes:
        print(f"DUPLICATE element ids (each id must be unique across scenes): {dupes}")
