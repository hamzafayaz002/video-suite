# Photo-collage style (the "Vox / retro motion graphic" reels)

Use this when the user wants real-photo explainers like the reference reels: flat colour cards with HUGE type,
duotone archive photos with parallax, torn-paper cutouts, red torn strips with serif text. It replaces the
drawn-paper rig (`rig.scene`) with `vedit.collage.Scene`; captions, timing, voice, mix and QA are unchanged.

## What the references do (measured from two reels, 30-37 s each)
- 1.1-1.6 s average shot, hard cuts (36-53 cuts/min). Something moves in every frame.
- One idea per shot: one photo or one colour card, 2-5 words of giant type landing on the spoken word.
- Backgrounds change per beat (teal, sand, red, ink, cream, navy). B&W photos are tinted by multiplying them over
  the colour (duotone); on ink backgrounds show the photo normally with `opacity`.
- Type: Archivo Black / League Gothic, 110-420 px, cream or ink, accent word in red/yellow; years are 400 px.
  Red torn strips with italic serif text type in; thin hand-drawn arrows point at the subject.
- Photos get a slow push; with depth layers the near layer moves more (parallax). Each cut has a blur-to-sharp punch.

## Workflow
1. Script + `vs voice` as usual (timing.json gives word times).
2. Photos: `vs photos search "query"` lists only public-domain / CC0 / US-government images on Wikimedia Commons;
   `vs photos get "File:Name.jpg" assets/photos --name x.jpg` downloads one and records the credit in
   `assets/photos/credits.json`. Go slowly: Commons rate-limits shared IPs (429). Never fake a browser User-Agent.
   Needs `commons.wikimedia.org` and `upload.wikimedia.org` in the environment's allowed domains.
3. `vs layers split assets/photos/x.jpg assets/photos/layers [--crop l,t,r,b]` makes `_bg/_mid/_fg` depth layers
   (Depth-Anything-V2-small; scanned book pages are auto-trimmed, crop captions off with --crop).
   `vs layers cutout x.jpg out.png --torn` makes a torn-paper cutout.
4. In build.py: `s = Scene("id")`, `shot = s.shot(t0, t1, bg=COLOUR)`, then `shot.photo(...)`, `shot.kin(...)`,
   `shot.strip(...)`, `shot.arrow(...)`, `shot.cutout(...)`. See `studio/israel-palestine-v2/build.py` in the
   video-editing-suite repo for a full 38-shot example. End with `collage.build(BUILDERS, sfx, ...)`.
5. Review snapshots at mid-shot times; check every word is inside the frame (kin auto-fits) and legible
   (cream + outline on photos, ink on light cards).

## Rules
- Photos of real events: public domain only, credit them, and never use or imply images of casualties.
- Do not claim a photo shows something it does not (use captions like "1917" or "Jaffa Gate", not invented scenes).
