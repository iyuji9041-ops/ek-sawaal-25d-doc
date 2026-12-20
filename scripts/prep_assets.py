#!/usr/bin/env python3
"""Prepare transparent cutout PNGs on GitHub Actions cloud runner."""
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets"
OUT = ROOT / "web" / "assets"
OUT.mkdir(parents=True, exist_ok=True)


def prep_bg():
    img = Image.open(SRC / "bg_hall.jpg").convert("RGB")
    img.save(OUT / "bg_hall.jpg", quality=92)
    print("Prepared bg_hall.jpg", img.size)


def prep_doc():
    img = Image.open(SRC / "doc_lifespan.jpg").convert("RGB")
    img.save(OUT / "doc_lifespan.jpg", quality=92)
    print("Prepared doc_lifespan.jpg", img.size)


def prep_observer_cutout():
    """Remove solid white (#FFFFFF) background via border flood-fill + soft edge feathering."""
    img = Image.open(SRC / "hero_observer.jpg").convert("RGBA")
    arr = np.array(img, dtype=np.float32)
    h, w, _ = arr.shape
    rgb = arr[:, :, :3]

    # Distance from pure white + low saturation check so bright warm rim isn't eaten
    lum = rgb.mean(axis=2)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    is_bg_candidate = (lum > 236) & (sat < 26)

    visited = np.zeros((h, w), dtype=bool)
    q = deque()

    # Seed from all 4 borders
    for x in range(w):
        for y in (0, h - 1):
            if is_bg_candidate[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if is_bg_candidate[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_bg_candidate[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(visited, 0, 255).astype(np.uint8)
    alpha_img = Image.fromarray(alpha, mode="L")

    # Slight erode + blur to eliminate 1-2px white halo fringe
    alpha_img = alpha_img.filter(ImageFilter.MinFilter(3))
    alpha_img = alpha_img.filter(ImageFilter.GaussianBlur(radius=1.0))

    # Mildly pull down edge whiteness (color decontamination)
    a_norm = np.array(alpha_img, dtype=np.float32) / 255.0
    out_rgb = rgb.copy()
    edge_mask = (a_norm > 0.02) & (a_norm < 0.96) & (lum > 180)
    out_rgb[edge_mask] *= 0.45

    out = np.dstack([np.clip(out_rgb, 0, 255).astype(np.uint8), (a_norm * 255).astype(np.uint8)])
    result = Image.fromarray(out, mode="RGBA")

    # Trim extra top/side empty transparency while keeping nice padding
    bbox = result.getbbox()
    if bbox:
        pad = 24
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(w, bbox[2] + pad)
        y1 = min(h, bbox[3] + pad)
        result = result.crop((x0, y0, x1, y1))

    result.save(OUT / "hero_observer.png")
    print("Prepared hero_observer.png", result.size)


def prep_bulb():
    """Keep glowing filament & warm halo for additive blending + opaque bulb cutout."""
    img = Image.open(SRC / "hero_bulb.jpg").convert("RGB")
    img.save(OUT / "hero_bulb.jpg", quality=94)

    # Also create a luminance-softened alpha version so the brass socket stays crisp over red text
    arr = np.array(img, dtype=np.float32)
    h, w, _ = arr.shape
    maxc = arr.max(axis=2)
    # Softly remove pure black background while keeping dark glass rim & socket
    alpha = np.clip((maxc - 6.0) / 55.0, 0.0, 1.0)
    # Boost alpha inside central filament/bulb silhouette region using dilated brightness
    alpha_img = Image.fromarray((alpha * 255).astype(np.uint8), mode="L")
    alpha_smooth = alpha_img.filter(ImageFilter.GaussianBlur(radius=0.8))
    rgba = np.dstack([arr.astype(np.uint8), np.array(alpha_smooth, dtype=np.uint8)])
    Image.fromarray(rgba, mode="RGBA").save(OUT / "hero_bulb.png")
    print("Prepared hero_bulb.png", (w, h))


def prep_badge(src_name: str, out_name: str):
    """Create circular sepia vintage badge with warm golden outer glow."""
    img = Image.open(SRC / src_name).convert("RGB")
    w, h = img.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    img = img.crop((left, top, left + side, top + side)).resize((768, 768), Image.Resampling.LANCZOS)

    canvas_size = 960
    pad = (canvas_size - 768) // 2
    canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))

    # Warm golden outer glow
    glow = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((pad - 12, pad - 12, pad + 768 + 12, pad + 768 + 12), fill=(242, 174, 70, 170))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=38))
    canvas = Image.alpha_composite(canvas, glow)

    # Circular mask
    mask = Image.new("L", (768, 768), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((2, 2, 766, 766), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=1.5))

    badge = img.convert("RGBA")
    badge.putalpha(mask)

    # Subtle sepia archival ring border
    ring = Image.new("RGBA", (768, 768), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse((4, 4, 764, 764), outline=(245, 200, 120, 210), width=6)
    badge = Image.alpha_composite(badge, ring)

    canvas.paste(badge, (pad, pad), badge)
    canvas.save(OUT / out_name)
    print(f"Prepared {out_name}", canvas.size)


if __name__ == "__main__":
    prep_bg()
    prep_doc()
    prep_observer_cutout()
    prep_bulb()
    prep_badge("badge_pleasing.jpg", "badge_pleasing.png")
    prep_badge("badge_compare.jpg", "badge_compare.png")
    print("All assets prepared successfully!")
