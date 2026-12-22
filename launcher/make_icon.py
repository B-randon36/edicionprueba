"""Generate a crisp multi-resolution Windows .ico for DEYsing pro."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT_ICO = Path(r"D:\programacionprueba\edicionprueba\launcher\deysing_pro.ico")
OUT_PNG = Path(r"D:\programacionprueba\edicionprueba\launcher\deysing_pro_icon.png")
OUT_ICO.parent.mkdir(parents=True, exist_ok=True)

S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

# 1. Rounded gradient background (deep navy -> vibrant electric blue)
grad = Image.new("RGBA", (S, S), (0, 0, 0, 0))
gd = ImageDraw.Draw(grad)
for y in range(S):
    t = y / float(S - 1)
    r = int(10 * (1 - t) + 29 * t)
    g = int(28 * (1 - t) + 78 * t)
    b = int(84 * (1 - t) + 216 * t)
    gd.line([(0, y), (S, y)], fill=(r, g, b, 255))

# Subtle cyan glow top-right
glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
gld = ImageDraw.Draw(glow)
for rad in range(260, 0, -4):
    alpha = int(55 * (1.0 - rad / 260.0) ** 2)
    gld.ellipse((S - 120 - rad, 95 - rad, S - 120 + rad, 95 + rad), fill=(56, 189, 248, alpha))
grad = Image.alpha_composite(grad, glow)

mask = Image.new("L", (S, S), 0)
md = ImageDraw.Draw(mask)
md.rounded_rectangle((20, 20, S - 20, S - 20), radius=112, fill=255)
img.paste(grad, (0, 0), mask)

# Crisp inner border highlight
draw.rounded_rectangle((24, 24, S - 24, S - 24), radius=108, outline=(125, 211, 252, 165), width=8)

# 2. Stacked 3D design layers emblem (top half)
# Bottom layer (cyan)
draw.polygon([(256, 260), (416, 198), (256, 136), (96, 198)], fill=(14, 165, 233, 215))
# Middle layer (white)
draw.polygon([(256, 224), (416, 162), (256, 100), (96, 162)], fill=(241, 245, 249, 235))
# Top layer (vivid gold/amber)
draw.polygon([(256, 188), (416, 126), (256, 64), (96, 126)], fill=(250, 204, 21, 255))
draw.polygon([(256, 188), (416, 126), (256, 64), (96, 126)], outline=(255, 251, 235, 220), width=5)

# 3. Bold "DP" / "PRO" badge at bottom
try:
    font_big = ImageFont.truetype(r"C:\Windows\Fonts\ariblk.ttf", 122)
    font_sub = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 44)
except Exception:
    font_big = ImageFont.load_default()
    font_sub = ImageFont.load_default()

txt = "DEY"
bb = draw.textbbox((0, 0), txt, font=font_big)
tw = bb[2] - bb[0]
draw.text(((S - tw) // 2 + 4, 280), txt, font=font_big, fill=(7, 15, 42, 180))
draw.text(((S - tw) // 2, 274), txt, font=font_big, fill=(255, 255, 255, 255))

# Gold PRO pill
draw.rounded_rectangle((146, 412, 366, 466), radius=24, fill=(250, 204, 21, 255))
sub = "PRO"
sbb = draw.textbbox((0, 0), sub, font=font_sub)
sw = sbb[2] - sbb[0]
sh = sbb[3] - sbb[1]
draw.text(((S - sw) // 2, 439 - sh // 2 - 4), sub, font=font_sub, fill=(15, 23, 42, 255))

img.save(OUT_PNG, format="PNG")
img.save(OUT_ICO, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
print("ICON_CREATED:", OUT_ICO)
