"""Scenes for this video. Run `vs build .` after `vs voice .`; then `vs snapshot . --at 1,3,5` and `vs render . -o out.mp4`.

Replace the demo scenes below with the story's scenes; they show the house style (see the make-video skill's
references/vox-craft.md). Rules that keep it working:
- BUILDERS must list one function per scene id of script.txt, in the same order.
- Give every element a unique id with a scene prefix (hk-, id-, ct-...). hide() everything that should enter
  later, then animate it in at a word time from ph(scene, line, word).
- One hero per beat: the thing the narrator is saying right now moves; everything else holds or floats.
- Labels, stamps, markers and headlines (class "abs ui") hold ONE inner div; nest only <span>s inside it.
- Keep important things between y=200 and y=1300; captions sit at y=1420 and the app UI covers the bottom.
"""

from vedit import rig

rig.init(__file__, hold=1.0)  # palette={"RED": "#d2232a", ...} to use brand colours
from vedit.rig import *  # noqa: E402,F403  (after init, so TOTAL and the colours are current)


def hook() -> str:
    p = "hook"
    t_sun, t_zero, t_end = ph(p, 1, 3), ph(p, 2, 2), SCENES[p]["dur"]
    back = sky("hk-sky") + cut("hk-cl1", "cloud", 40, 300, 380) + cut("hk-cl2", "cloud_blue", 640, 430, 340)
    mid = lawn("hk-lawn", 1010)
    front = (cut("hk-sun", "sun", 290, 500, 500, 3) + circle("hk-ring", 250, 470, 580, 560)
             + headline("hk-h", "This is a paper sun.", 80, 250, 92)
             + stamp("hk-s", "0 ARTISTS", 520, 1010, 70, RED, -8))
    js = (slide("#hk-cl1", 0, -500, 1.0) + slide("#hk-cl2", 0, 600, 1.0)
          + hide("#hk-h") + words_in("#hk-h", 0.1, 5)
          + hide("#hk-sun") + pop("#hk-sun", t_sun - 0.3, 0.6, "50% 50%")
          + float_("#hk-sun", t_sun + 0.4, t_end, 10, 2)                      # ambient layer
          + draw("#hk-ring", t_zero - 0.5, 0.55)                               # secondary: annotate the hero
          + hide("#hk-s") + slam("#hk-s", t_zero))
    return scene(p, back, mid, front, js)


def idea() -> str:
    p = "idea"
    t_code, t_word = ph(p, 3, 5), ph(p, 4, 3)
    front = (sky("id-sky", "#e8dcc4")
             + torn_strip("id-g", "grass", 40, 1000, 1000, 960, 3, 2)
             + "".join(cut(f"id-c{i}", "cloud", 80 + i * 330, 520 + (i % 2) * 120, 280, 4) for i in range(3))
             + marker("id-m", "built from code", 90, 260, 76)
             + arrow("id-ar", 300, 470, 520, 700, 0.3)
             + f'<div id="id-num" class="abs ui" style="left:560px;top:760px;z-index:22"><div class="big" style="font-size:180px;'
               f'background:{YELLOW};padding:16px 30px 2px"><span id="id-n">0</span> MS</div></div>')
    js = ("".join(hide(f"#id-c{i}") + pop(f"#id-c{i}", round(0.2 + i * stagger_for(3), 3), 0.45, "50% 50%") for i in range(3))
          + hide("#id-m") + highlight("#id-m", t_code - 0.4)
          + draw("#id-ar", t_word - 0.9, 0.45)
          + hide("#id-num") + pop("#id-num", t_word - 0.4, 0.4, "50% 50%") + count("#id-n", t_word - 0.3, 900, 0, 0.8, "idc")
          + cam(p, t_word - 0.6, 120, 140, 1.12, 1.0))                        # travel to the detail instead of cutting
    return scene(p, "", "", front, js, enter="whip")


def cta() -> str:
    p = "cta"
    t_own, t_topic = ph(p, 5, 3), ph(p, 6, 3)
    front = (sky("ct-sky", "#9fd0e3") + cut("ct-sun", "sun", 720, 120, 280, 2) + lawn("ct-lawn", 1000)
             + headline("ct-h", "Now make your own.", 70, 380, 100, 940)
             + marker("ct-m", "just type a topic", 180, 760, 64))
    js = (rise("#ct-sun", 0.1, 600, 0.6) + float_("#ct-sun", 0.8, SCENES[p]["dur"], 10, 3)
          + hide("#ct-h") + words_in("#ct-h", t_own - 0.5, 4)
          + hide("#ct-m") + highlight("#ct-m", t_topic - 0.3))
    return scene(p, "", "", front, js, push=1.04, enter="paper")


BUILDERS = [("hook", hook), ("idea", idea), ("cta", cta)]


def sfx() -> list:
    """(sound, absolute time, volume). Sounds: whoosh, whoosh-short, pop, click-soft, typing, sizzle, beep,
    boing, shutter, riser, chime, ding. No bass booms. Whooshes sit on transitions (transition_time)."""
    cues = [("whoosh-short", transition_time(s["id"]), 0.3) for s in TIMING["scenes"][1:]]
    cues += [("pop", at("hook", 1, 3, -0.3), 0.35), ("pop", at("hook", 2, 2), 0.35),
             ("click-soft", at("idea", 3, 5, -0.3), 0.4), ("pop", at("idea", 4, 3, -0.4), 0.35), ("chime", at("cta", 5, 3, -0.2), 0.3)]
    return cues


if __name__ == "__main__":
    build(BUILDERS, sfx, key_words={"SUN", "CODE", "TOPIC"}, red_words={"ZERO"},
          caption_text={"zero": "0"})
