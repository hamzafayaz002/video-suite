# Vox craft: how the studio's explainers should move

The look is a paper collage that a camera explores. This file turns the motion-design skill (LottieFiles) and the
GSAP skills into rules for our rig. When a scene needs a decision these rules do not cover, read the
`motion-design` skill (choreography, Disney principles) and `gsap-timeline` / `gsap-core`.

## Motion personality (one per video, applied everywhere)

"Editorial paper": premium pacing with paper physics.
- Signature easing: `power3.out` for entrances (EASE_IN), `power2.in` for exits (EASE_OUT), `power2.inOut` for
  moves and camera (EASE_MOVE), `back.out(1.3)` for paper pops (~4 % overshoot), `sine.inOut` for ambient drift.
  Never linear for anything that travels (rig defaults already follow this).
- Duration palette: quick 0.25-0.35 s (exits, small labels), standard 0.45-0.6 s (cutouts, headlines),
  slow 0.8-1.2 s (camera moves, big reveals). Entrances 30-50 % longer than exits.
- Entrance pattern: things are placed onto the paper (pop from their base, slide in along the ground, rise from
  below the frame). Text types, swipes or rises out of a mask; it never just fades.

## Every beat has three layers

| Layer | What | Rig |
|---|---|---|
| Primary | the one thing the narrator is talking about right now | pop, rise, slide, words_in, highlight, count, slam |
| Secondary | something that points at it or adds a fact | circle + draw, arrow + draw, marker, stamp, label |
| Ambient | the world is alive | float_ on the hero, layer drift + camera dolly (automatic), grain overlay (automatic) |

A beat without a secondary element looks like a slideshow; a scene with no ambient motion looks frozen.

## Choreography

- One hero per beat. With three or more elements on screen, at most a third of them move at once.
- Lead with the hero, then the secondary 0.15-0.3 s later, then the label.
- Stagger cascades with `stagger_for(n)`: never more than 0.5 s for the whole group.
- The noun appears on its word (`ph` minus 0.1-0.3 s); the stamp lands on the punchline word; numbers count
  while they are being said.
- Hold: after a reveal, leave 0.6 s before the next hero moves. Let the viewer read.
- Spatial consistency inside a scene: everything enters from the same side unless the story says otherwise
  (good news from the right, bad news falls from above).
- Clear the stage: when a scene moves to its next beat, `exit_` the previous beat's pieces (shorter, accelerating)
  or travel away from them with `cam`, instead of piling new things on top.

## Camera and depth

- Layers sit at real depths under a perspective camera (back -520 px, mid -220 px, front 0). The automatic
  dolly (`push`) and drift make nearer things move more: real parallax. Put sky and far scenery in `back`,
  buildings and ground in `mid`, characters and props in `front`. `dof=True` softens the back layer.
- Inside a scene, travel instead of cutting: `cam(p, t, x, y, zoom)` pans or zooms to the next detail (1.0-1.2
  zoom, 0.8-1.1 s). One camera move per beat at most.
- Between scenes choose a transition with intent (`scene(..., enter=...)`):
  - `paper` (default): a new sheet slides over the old one. New chapter, same story.
  - `whip`: fast lateral whip with motion blur. Continuation, "meanwhile", lists of examples.
  - `zoom`: push through a blur into detail. "Look closer", going inside something.
  - `cut`: hard cut for shock or a punchline.
  Put a `whoosh-short` on `transition_time(scene)`.

## The Vox devices

| Device | When | Rig |
|---|---|---|
| Highlighter swipe | the key phrase of a sentence; a quote | `marker` + `highlight` |
| Hand-drawn circle | "this one", a number, a suspect | `circle` + `draw` |
| Hand-drawn arrow | cause and effect, "goes to", flows | `arrow` + `draw` |
| Masked headline | chapter titles, the question the video answers | `headline` + `words_in` |
| Stamp | verdicts, labels that judge ("RESIGNED", "UNANIMOUS") | `stamp` + `slam` |
| Newspaper / document | real-world events, quotes from sources | raw HTML panel (see the Jensen Huang project) + highlight on the quoted words |
| Counter | any number that matters | big number + `count` |
| Chart line drawn on | trends | SVG polyline with pathLength=1 + dashoffset tween |
| Silhouette | people who should not be shown or named | drawn silhouette cutout |

Use two or three devices per scene, not all of them.

## Type and colour

- Headlines: Playfair Display 84-110 px, ink on paper. Labels: 40-60 px. Never under 36 px on screen
  except source lines.
- Contrast at least 3:1 against what is behind it (`vs check` flags failures). Red text on sky blue fails.
- Palette: paper, ink, one accent (yellow highlighter) and one alarm colour (red). Add a brand colour only as an
  accent (for example Nvidia green on a stamp).

## Review checklist before rendering (look at the snapshots)

1. Can you tell in each frame what the hero is?
2. Is something moving in every second of the video (including slow ambient motion)?
3. Does every beat have a secondary element pointing at or adding to the hero?
4. Do transitions match the story (paper for chapters, whip for continuations, cut for shocks)?
5. Is every word readable (size, contrast, not covered, inside x 40-1040 and y 200-1300)?
6. Are entrances on their words, with a hold after each reveal?
