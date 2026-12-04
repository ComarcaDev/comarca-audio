"""Dibuja el icono de Comarca Audio (icon.png e icon.ico)."""
import os
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.abspath(__file__))
S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
grad = Image.new("RGBA", (S, S))
gd = ImageDraw.Draw(grad)
for y in range(S):  # degradado diagonal aproximado (vertical)
    t = y / S
    gd.line([(0, y), (S, y)], fill=(int(255 - 31 * t), int(106 - 56 * t), int(61 - 33 * t), 255))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=224, fill=255)
img.paste(grad, (0, 0), mask)
d = ImageDraw.Draw(img)
for i, h in enumerate([176, 344, 528, 680, 432, 256]):
    x = 192 + i * 112
    d.rounded_rectangle([x, 512 - h // 2, x + 64, 512 + h // 2], radius=32, fill="white")
img.resize((256, 256), Image.LANCZOS).save(os.path.join(BASE, "icon.png"))
img.save(os.path.join(BASE, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("ok")
