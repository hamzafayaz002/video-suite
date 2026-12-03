"""Photo-collage ("Vox / retro motion-graphic") scenes on top of rig.py's timing, captions and assembly.

The look: hard cuts about every 1-1.5 s; each shot is ONE real photo (depth-layer parallax or a torn-paper cutout)
or a flat colour card with HUGE kinetic type; words land on the spoken word; type can sit behind the subject;
red torn strips with serif text, hand-drawn arrows, colour-flash and blur-to-sharp punches between shots.

    from vedit import rig
    rig.init(__file__, hold=1.0)
    from vedit.rig import *
    from vedit.collage import *

    def hook():
        s = Scene("hook")
        a = s.shot(0.0, 1.2, bg="#0f0f10")                       # a shot = [t0, t1) in scene-local seconds
        a.kin("TWO PEOPLES", y=760, size=150, times=[ph("hook",1,0), ph("hook",1,1)])
        b = s.shot(1.2, 2.6, bg=RED)
        b.photo("assets/photos/x.jpg", grade="duo")              # multiply over the bg colour = red duotone
        return s.html()
"""
from __future__ import annotations

import re

from . import rig
from .rig import chars, fill  # noqa: F401  (re-exported helpers)

W, H = 1080, 1920
TORN = rig.TORN
RED, YELLOW, INK, CREAM = "#d2321f", "#f2c419", "#14110f", "#f3eee0"

CUES: list = []   # (sound, absolute time, volume) collected while scenes are built; return from your sfx()


def L(name: str, folder: str = "assets/photos/layers") -> tuple:
    """Paths of the three parallax layers made by `vs layers split` for photo NAME."""
    return tuple(f"{folder}/{name}_{k}.{e}" for k, e in (("bg", "jpg"), ("mid", "png"), ("fg", "png")))


GRADES = {
    "none": "",
    "warm": "grayscale(.55) sepia(.55) contrast(1.12) brightness(.92) saturate(1.2)",
    "bw": "grayscale(1) contrast(1.2) brightness(.95)",
    "duo": "grayscale(1) contrast(1.25) brightness(1.05)",      # use with bg colour: multiply -> duotone
    "cold": "grayscale(.6) contrast(1.15) brightness(.9) hue-rotate(160deg) saturate(.9)",
}

CSS = f"""
#root {{ position: absolute; inset: 0; overflow: hidden; background: #000; }}
.shot {{ position: absolute; inset: 0; overflow: hidden; visibility: hidden; }}
.shot .tex {{ position: absolute; inset: 0; background: url(assets/tex/paper-light.jpg) center/cover; mix-blend-mode: multiply; opacity: .35; pointer-events: none; z-index: 40; }}
.ph {{ position: absolute; left: -90px; top: -160px; width: {W + 180}px; height: {H + 320}px; object-fit: cover; transform-origin: 50% 50%; }}
.pl {{ position: absolute; left: -140px; top: -200px; width: {W + 280}px; height: {H + 400}px; object-fit: cover; transform-origin: 50% 55%; }}
.cutimg {{ position: absolute; display: block; height: auto; filter: drop-shadow(0 18px 22px rgba(0,0,0,.45)); }}
.abs {{ position: absolute; }}
.kin {{ position: absolute; left: 40px; width: {W - 80}px; display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 0 .22em;
  text-align: center; line-height: .92; text-transform: uppercase; }}
.kin .k {{ display: inline-block; }}
.kin.a {{ font-family: 'Archivo Black', 'Inter', sans-serif; letter-spacing: -.01em; }}
.kin.l {{ font-family: 'League Gothic', 'Oswald', sans-serif; letter-spacing: .01em; line-height: .88; }}
.kin.s {{ font-family: 'Playfair Display', serif; font-weight: 900; text-transform: none; line-height: 1; }}
.rs {{ position: absolute; display: inline-block; font-family: 'Playfair Display', serif; font-style: italic; font-weight: 700; line-height: 1;
  padding: 14px 26px 12px; white-space: nowrap; clip-path: polygon({TORN}); box-shadow: 0 8px 18px rgba(0,0,0,.35); }}
.fl {{ position: absolute; inset: 0; background: #fff; opacity: 0; z-index: 60; pointer-events: none; }}
.vig {{ position: absolute; inset: 0; background: radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,.55) 100%); z-index: 41; pointer-events: none; }}
.arw {{ position: absolute; left: 0; top: 0; z-index: 30; overflow: visible; }}
"""


class Shot:
    """One hard-cut shot, visible for [t0, t1) of its scene. Add elements, then Scene.html() writes it all."""

    def __init__(self, scene: "Scene", t0: float, t1: float, bg: str, punch: bool, flash: bool, vig: bool):
        self.sc, self.t0, self.t1, self.bg = scene, round(t0, 3), round(t1, 3), bg
        self.id = f"{scene.p}-s{len(scene.shots)}"
        self.parts: list[str] = []
        self.js: list[str] = []
        self.n = 0
        self.punch, self.flash, self.vig = punch, flash, vig
        self.dur = round(t1 - t0, 3)
        if t0 > 0.05:   # every cut gets a very soft whoosh
            CUES.append(("whoosh-short", round(rig.SCENES[scene.p]["start"] + t0 - 0.04, 3), 0.16))

    # -- plumbing
    def _id(self, kind: str) -> str:
        self.n += 1
        return f"{self.id}-{kind}{self.n}"

    def add(self, html: str, js: str = "") -> None:
        self.parts.append(html)
        self.js.append(js)

    def _t(self, t):  # absolute scene time; never before this shot starts
        return round(max(self.t0, t if t is not None else self.t0), 3)

    # -- photos
    def photo(self, src: str, grade: str = "warm", zoom: tuple = (1.0, 1.2), pan: tuple = (0, 0), focus: str = "50% 50%",
              layers: tuple | None = None, blend: bool = False, opacity: float = 1.0, z: int = 1) -> str:
        """Full-bleed photo with a slow push (Ken Burns). layers=(bg, mid, fg) image paths from `vs layers split`
        gives real parallax: far layer moves least, near layer most. blend=True multiplies it over the bg colour (duotone)."""
        if not src and not layers:      # photo not available: the shot stays a clean colour card
            return ""
        i = self._id("ph")
        flt = GRADES.get(grade, grade)
        mb = "mix-blend-mode:multiply;" if blend else ""
        t0, d = self.t0, self.dur + 0.1
        if layers:
            html = f'<div id="{i}" style="position:absolute;inset:0;z-index:{z};opacity:{opacity};{mb}filter:{flt}">'
            js = ""
            for k, (name, f) in enumerate(zip(("bg", "mid", "fg"), layers)):
                z1 = zoom[0] + (zoom[1] - zoom[0]) * (0.55 + 0.45 * k) * 1.0
                dx = (-26 + k * 30) * (1 if pan[0] >= 0 else -1) + pan[0] * (0.4 + 0.6 * k)
                html += f'<img id="{i}-{k}" class="pl" src="{f}" style="transform-origin:{focus}">'
                js += (f'tl.fromTo("#{i}-{k}", {{ scale: {zoom[0]}, x: 0, y: 0 }}, {{ scale: {round(z1 * (1 + .04 * k), 3)}, x: {round(dx, 1)}, '
                       f'y: {pan[1] * (0.4 + 0.6 * k):.0f}, duration: {d}, ease: "power1.inOut" }}, {t0});\n')
            html += "</div>"
        else:
            html = f'<img id="{i}" class="ph" src="{src}" style="z-index:{z};opacity:{opacity};{mb}filter:{flt};transform-origin:{focus}">'
            js = (f'tl.fromTo("#{i}", {{ scale: {zoom[0]}, x: 0, y: 0 }}, {{ scale: {zoom[1]}, x: {pan[0]}, y: {pan[1]}, duration: {d}, '
                  f'ease: "power1.inOut" }}, {t0});\n')
        self.add(html, js)
        return i

    def cutout(self, src: str, x: int, y: int, w: int, rot: float = 0, t: float | None = None, enter: str = "left",
               z: int = 10, drift: float = 40) -> str:
        """Torn-paper cutout (from `vs layers cutout --torn`) that slides/rises/pops in, then drifts and breathes."""
        i, t = self._id("cut"), self._t(t)
        start = {"left": "x: -700, rotation: -12", "right": "x: 700, rotation: 12", "rise": "y: 900, rotation: 4",
                 "pop": "scale: .2, rotation: -6", "fall": "y: -900, rotation: -8"}[enter]
        self.add(f'<img id="{i}" class="cutimg" src="{src}" style="left:{x}px;top:{y}px;width:{w}px;z-index:{z};transform:rotate({rot}deg)">',
                 f'tl.fromTo("#{i}", {{ opacity: 0, {start} }}, {{ opacity: 1, x: 0, y: 0, scale: 1, rotation: {rot}, duration: .5, ease: "back.out(1.15)" }}, {t});\n'
                 f'tl.to("#{i}", {{ x: {drift}, y: {-drift / 3:.0f}, rotation: {rot + 1.5}, scale: 1.05, duration: {max(0.3, self.t1 - t)}, ease: "sine.inOut" }}, {round(t + .5, 3)});\n')
        return i

    # -- type
    def kin(self, text: str, y: int, size: int = 150, color: str = CREAM, times: list | None = None, font: str = "a",
            style: str = "slam", z: int = 20, stroke: str | None = None, rot: float = 0, x: int = 40, width: int = W - 80,
            shadow: bool = True) -> str:
        """Giant kinetic type. Words land one by one on `times` (scene-local seconds, one per word; missing ones follow
        the last). [word] in brackets is drawn in the accent colour. style: slam | rise | stretch | drop."""
        i = self._id("kin")
        words = text.split()
        longest = max(len(w.strip("[]")) for w in words)          # auto-fit: the longest word must fit the frame width
        size = int(min(size, width * 0.97 / ((0.72 if font == "a" else 0.62 if font == "s" else 0.5) * longest)))
        ts = list(times or [])
        while len(ts) < len(words):
            ts.append((ts[-1] if ts else self.t0) + 0.16)
        spans, js = "", ""
        sh = "text-shadow:0 10px 0 rgba(0,0,0,.28);" if shadow else ""
        st = f"-webkit-text-stroke:{stroke};paint-order:stroke fill;" if stroke else ""
        for k, w in enumerate(words):
            acc = w.startswith("[") and w.endswith("]")
            w = w.strip("[]")
            col = RED if acc and color != RED else (YELLOW if acc else color)
            spans += f'<span id="{i}-{k}" class="k" style="color:{col};opacity:0">{w}</span>'
            t = self._t(ts[k])
            sel = f"#{i}-{k}"
            if style == "slam":
                js += (f'tl.fromTo("{sel}", {{ opacity: 0, scale: 2.6, rotation: {-4 + (k % 3) * 3} }}, {{ opacity: 1, scale: 1, rotation: {-2 + (k % 3) * 2}, duration: .17, ease: "power4.in" }}, {t});\n'
                       f'tl.to("{sel}", {{ keyframes: [{{ x: -9 }}, {{ x: 7 }}, {{ x: -3 }}, {{ x: 0 }}], duration: .14 }}, {round(t + .17, 3)});\n')
            elif style == "rise":
                js += f'tl.fromTo("{sel}", {{ opacity: 0, y: 120 }}, {{ opacity: 1, y: 0, duration: .45, ease: "power3.out" }}, {t});\n'
            elif style == "stretch":
                js += (f'tl.fromTo("{sel}", {{ opacity: 0, scaleY: 2.4, scaleX: .6, filter: "blur(10px)" }}, {{ opacity: 1, scaleY: 1, scaleX: 1, filter: "blur(0px)", '
                       f'duration: .32, ease: "power3.out" }}, {t});\n')
            elif style == "drop":
                js += f'tl.fromTo("{sel}", {{ opacity: 0, y: -400, rotation: -10 }}, {{ opacity: 1, y: 0, rotation: 0, duration: .45, ease: "bounce.out" }}, {t});\n'
        js += f'tl.to("#{i}", {{ scale: 1.06, duration: {max(.3, self.t1 - self._t(ts[0]))}, ease: "sine.inOut" }}, {self._t(ts[0])});\n'
        self.add(f'<div id="{i}" class="kin {font}" style="top:{y}px;left:{x}px;width:{width}px;font-size:{size}px;z-index:{z};transform:rotate({rot}deg);{sh}{st}">{spans}</div>', js)
        return i

    def strip(self, text: str, x: int, y: int, size: int = 60, bg: str = RED, fg: str = CREAM, rot: float = -3, t: float | None = None,
              z: int = 25, per: float = 0.045) -> str:
        """Red torn paper strip with serif text that types in (the signature label)."""
        i, t = self._id("rs"), self._t(t)
        n = len(text)
        grow = round(min(0.55, max(0.2, per * n)), 3)
        CUES.append(("pop", round(rig.SCENES[self.sc.p]["start"] + t, 3), 0.22))
        self.add(f'<div id="{i}" class="rs" style="left:{x}px;top:{y}px;font-size:{size}px;background:{bg};color:{fg};z-index:{z};transform:rotate({rot}deg);opacity:0">{chars(text)}</div>',
                 f'tl.fromTo("#{i}", {{ opacity: 0, x: -60 }}, {{ opacity: 1, x: 0, duration: .01 }}, {t});\n'
                 f'tl.fromTo("#{i}", {{ clipPath: "polygon({rig.TORN_START})" }}, {{ clipPath: "polygon({TORN})", duration: {grow}, ease: "power2.out" }}, {t});\n'
                 f'tl.fromTo("#{i} .ch", {{ opacity: 0 }}, {{ opacity: 1, duration: .01, stagger: {per} }}, {t});\n'
                 f'tl.to("#{i}", {{ rotation: {rot + 1.2}, y: -8, duration: {max(.3, self.t1 - t)}, ease: "sine.inOut" }}, {round(t + grow, 3)});\n')
        return i

    def arrow(self, x1: int, y1: int, x2: int, y2: int, t: float | None = None, bend: float = 0.3, color: str = INK, stroke: int = 8, dur: float = .5) -> str:
        """Thin hand-drawn curved arrow that draws itself toward the subject."""
        i, t = self._id("ar"), self._t(t)
        svg = rig.arrow(i, x1, y1, x2, y2, bend, color, stroke, 30)
        self.add(svg, rig.draw(f"#{i}", t, dur).replace("tl.", "tl."))
        return i

    def circle(self, x: int, y: int, w: int, h: int, t: float | None = None, color: str = RED, stroke: int = 10, dur: float = .55) -> str:
        i, t = self._id("ci"), self._t(t)
        self.add(rig.circle(i, x, y, w, h, color, stroke, 30), rig.draw(f"#{i}", t, dur))
        return i

    def block(self, html: str, js: str = "") -> None:
        """Escape hatch: raw HTML + GSAP (use `tl`, absolute scene times)."""
        self.add(html, js)

    def rays(self, color: str, cx: int = 540, cy: int = 880, n: int = 12, z: int = 1) -> str:
        """Slowly rotating ray burst behind everything (the retro-reel sun). Hidden under any photo drawn later."""
        i = self._id("ry")
        step = 360 / n
        self.add(f'<div id="{i}" style="position:absolute;left:{cx - 1400}px;top:{cy - 1400}px;width:2800px;height:2800px;z-index:{z};'
                 f'background:repeating-conic-gradient({color} 0deg {step / 2:.1f}deg, transparent {step / 2:.1f}deg {step:.1f}deg)"></div>',
                 f'tl.fromTo("#{i}", {{ rotation: -8, scale: .6 }}, {{ rotation: 38, scale: 1, duration: {self.dur + .1}, ease: "none" }}, {self.t0});\n')
        return i

    def blob(self, x: int, y: int, w: int, h: int, color: str, t: float | None = None, z: int = 5, shape: str = "50%") -> str:
        i, t = self._id("bl"), self._t(t)
        self.add(f'<div id="{i}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:{shape};background:{color};z-index:{z}"></div>',
                 f'tl.fromTo("#{i}", {{ scale: 0 }}, {{ scale: 1, duration: .45, ease: "back.out(1.4)" }}, {t});\n'
                 f'tl.to("#{i}", {{ rotation: 25, duration: {max(.3, self.t1 - t)}, ease: "none" }}, {t});\n')
        return i

    # -- output
    def render(self) -> tuple[str, str]:
        i, t0, t1 = self.id, self.t0, self.t1
        html = (f'<div id="{i}" class="shot" style="background:{self.bg}">{"".join(self.parts)}<div class="tex"></div>'
                f'{"<div class=vig></div>" if self.vig else ""}<div id="{i}-fl" class="fl"></div></div>')
        js = (f'tl.set("#{i}", {{ visibility: "visible" }}, {t0});\n'
              f'tl.set("#{i}", {{ visibility: "hidden" }}, {t1});\n')
        if self.punch:   # blur-to-sharp scale punch as the shot lands
            js += (f'tl.fromTo("#{i}", {{ scale: 1.1, filter: "blur(9px)" }}, {{ scale: 1, filter: "blur(0px)", duration: .22, ease: "power3.out" }}, {t0});\n')
        if self.flash:
            js += f'tl.fromTo("#{i}-fl", {{ opacity: .85 }}, {{ opacity: 0, duration: .16, ease: "power2.out" }}, {t0});\n'
        return html, js + "".join(self.js)


class Scene:
    def __init__(self, p: str):
        self.p = p
        self.shots: list[Shot] = []
        self.dur = rig.SCENES[p]["dur"]
        rig.SCENES[p]["overlap"] = 0.0

    def shot(self, t0: float, t1: float | None = None, bg: str = "#111", punch: bool = True, flash: bool = False, vig: bool = True) -> Shot:
        t1 = self.dur + 0.05 if t1 is None else t1
        s = Shot(self, t0, t1, bg, punch, flash, vig)
        self.shots.append(s)
        return s

    def html(self) -> str:
        body, js = "", ""
        for s in sorted(self.shots, key=lambda s: s.t0):
            h, j = s.render()
            body += h
            js += j
        return fill(f"""<template>
  <style>
{CSS}
  </style>
  <div id="root" data-composition-id="<<p>>" data-width="{W}" data-height="{H}">
    <div style="position:absolute;left:0;right:0;top:{rig.SHIFT - 130}px;bottom:-{rig.SHIFT - 130}px" data-layout-allow-overflow data-layout-allow-overlap>{body}</div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{js}    window.__timelines["<<p>>"] = tl;
  </script>
</template>
""", p=self.p)


def build(builders, sfx=None, key_words=frozenset(), red_words=frozenset(), caption_text=None, no_caption=frozenset(),
          caption_size: int = 46) -> None:
    """rig.build + reference-style captions (smaller, lighter stroke) + automatic cut/strip sound cues."""
    def all_sfx():
        return list(CUES) + (sfx() if sfx else [])
    rig.build(builders, all_sfx, key_words, red_words, caption_text, no_caption)
    f = rig.ROOT / "compositions" / "captions.html"
    t = f.read_text()
    t = t.replace("font: 900 56px", f"font: 800 {caption_size}px").replace("-webkit-text-stroke: 11px", "-webkit-text-stroke: 9px")
    t = t.replace("font-size: 64px", f"font-size: {caption_size + 6}px")
    f.write_text(t)
