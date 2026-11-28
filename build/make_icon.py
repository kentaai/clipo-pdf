"""Draws the Clipo PDF icon (multi-size .ico + PNG) with Pillow."""
import os
import sys

from PIL import Image, ImageDraw

OUT = os.path.dirname(os.path.abspath(__file__))


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw(size=1024):
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    # diagonal gradient on a rounded square
    grad = Image.new("RGB", (s, s))
    c1, c2 = (124, 108, 255), (79, 195, 247)
    gp = grad.load()
    for y in range(s):
        for x in range(s):
            gp[x, y] = lerp(c1, c2, (x + y) / (2 * s))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([s * 0.03, s * 0.03, s * 0.97, s * 0.97], radius=s * 0.23, fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    # white document with a folded corner
    l, t, r, b = s * 0.29, s * 0.2, s * 0.71, s * 0.8
    fold = s * 0.13
    d.polygon([(l, t), (r - fold, t), (r, t + fold), (r, b), (l, b)], fill=(255, 255, 255, 255))
    d.rounded_rectangle([l, t, r, b], radius=s * 0.045, outline=None)
    d.polygon([(r - fold, t), (r - fold, t + fold), (r, t + fold)], fill=(205, 200, 255, 255))
    # "PDF" lines
    lw = int(s * 0.05)
    col = (124, 108, 255, 255)
    for k, (x0, x1) in enumerate([(0.37, 0.63), (0.37, 0.63), (0.37, 0.53)]):
        y = s * (0.47 + k * 0.1)
        d.rounded_rectangle([s * x0, y - lw / 2, s * x1, y + lw / 2], radius=lw / 2, fill=col)
    return img


if __name__ == "__main__":
    big = draw(1024)
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT, "icon.png"))
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT, "icon.ico"), sizes=[(x, x) for x in sizes])
    print("icon written")
