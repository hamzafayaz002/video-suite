"""Split a photo into depth layers for parallax (the "2.5D photo" look) and make torn-paper cutouts.

  vs layers split PHOTO OUT_DIR [--n 3]     -> OUT_DIR/<stem>_bg.jpg, _mid.png, _fg.png (+ _depth.png)
  vs layers cutout PHOTO OUT.png [--torn]   -> subject cut out by depth/saliency, optional torn white paper edge

Depth comes from Depth-Anything-V2-small (open source, Apache-2.0, via transformers). Layers are cut at depth
quantiles; the background is inpainted behind the nearer layers (OpenCV Telea) so the layers can move apart
without leaving holes. Run with the tts-venv python (has torch + transformers): `vs layers ...` does this itself.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

_PIPE = None


def depth_map(img: Image.Image) -> np.ndarray:
    """0 = far, 1 = near, same size as img."""
    global _PIPE
    if _PIPE is None:
        from transformers import pipeline
        _PIPE = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf")
    d = np.array(_PIPE(img)["depth"].resize(img.size, Image.BICUBIC), dtype=np.float32)
    d -= d.min()
    return d / max(d.max(), 1e-6)


def soft(mask: np.ndarray, r: float = 2.0) -> Image.Image:
    return Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))


def autotrim(img: Image.Image) -> Image.Image:
    """Crop white/black scan margins and caption lines (rows/cols that are mostly paper or mostly black)."""
    g = np.array(img.convert("L"))
    def span(frac):  # frac: per-line fraction of "photo-like" pixels
        idx = np.where(frac > 0.6)[0]
        return (int(idx[0]), int(idx[-1]) + 1) if len(idx) > 10 else (0, len(frac))
    photo = (g < 232) & (g > 12)
    y0, y1 = span(photo.mean(1)); x0, x1 = span(photo[y0:y1].mean(0))
    if (y1 - y0) < 0.4 * g.shape[0] or (x1 - x0) < 0.4 * g.shape[1]:
        return img
    m = 6
    return img.crop((x0 + m, y0 + m, x1 - m, y1 - m))


def split(path: Path, out: Path, n: int = 3, width: int = 1600, crop: tuple | None = None) -> list[Path]:
    """bg = the whole (trimmed) photo, untouched; mid and fg = nearer pixels cut out by depth with soft edges.
    Moving mid/fg more than bg gives parallax, and since bg is complete no hole can show."""
    img = Image.open(path).convert("RGB")
    if crop:                                   # fractions l,t,r,b
        w, h = img.size
        img = img.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
    else:
        img = autotrim(img)
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    d = depth_map(img)
    out.mkdir(parents=True, exist_ok=True)
    stem = path.stem
    Image.fromarray((d * 255).astype(np.uint8)).save(out / f"{stem}_depth.png")
    q_mid, q_fg = np.quantile(d, 0.45), np.quantile(d, 0.78)
    img.save(out / f"{stem}_bg.jpg", quality=92)
    files = [out / f"{stem}_bg.jpg"]
    for name, q in (("mid", q_mid), ("fg", q_fg)):
        m = soft((d >= q).astype(np.float32), 3.0)
        rgba = img.copy(); rgba.putalpha(m)
        rgba.save(out / f"{stem}_{name}.png"); files.append(out / f"{stem}_{name}.png")
    return files


def cutout(path: Path, out: Path, torn: bool = True, width: int = 1400) -> Path:
    """Subject = the near mass of the depth map (largest connected blob), then a torn paper rim."""
    import cv2
    img = Image.open(path).convert("RGB")
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    d = depth_map(img)
    m = (d > max(0.45, float(np.quantile(d, 0.55)))).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA])); m = (lab == k).astype(np.uint8)
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    m = np.zeros_like(m); cv2.drawContours(m, cnts, -1, 1, -1)
    rgba = img.copy().convert("RGBA")
    if torn:
        rng = np.random.default_rng(7)
        pad = 18
        big = cv2.dilate(m, np.ones((pad * 2 + 1, pad * 2 + 1), np.uint8)).astype(np.float32)
        noise = cv2.GaussianBlur(rng.random(m.shape).astype(np.float32), (0, 0), 6)
        noise = (noise - noise.min()) / (noise.max() - noise.min())
        edge = cv2.GaussianBlur(big, (0, 0), pad / 2) + (noise - 0.5) * 0.9
        paper = (edge > 0.5)
        base = np.array(rgba); base[..., :3] = np.where(m[..., None] > 0, base[..., :3], 245)
        base[..., 3] = (paper * 255).astype(np.uint8)
        rgba = Image.fromarray(base)
    else:
        rgba.putalpha(soft(m.astype(np.float32), 1.2))
    bbox = rgba.getchannel("A").getbbox()
    rgba.crop(bbox).save(out)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("split"); s.add_argument("photo", type=Path); s.add_argument("out", type=Path); s.add_argument("--n", type=int, default=3); s.add_argument("--crop", help="l,t,r,b fractions")
    c = sub.add_parser("cutout"); c.add_argument("photo", type=Path); c.add_argument("out", type=Path); c.add_argument("--torn", action="store_true")
    a = ap.parse_args()
    if a.cmd == "split":
        print(*split(a.photo, a.out, a.n, crop=tuple(map(float, a.crop.split(","))) if a.crop else None), sep="\n")
    else:
        print(cutout(a.photo, a.out, a.torn))


if __name__ == "__main__":
    main()
