"""Generate DEYsing pro multi-resolution Windows .ico using the user's custom white logo + DEY PRO badge."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC_LOGO = Path(
    r"C:\Users\PC\.gemini\antigravity\brain\050add38-143f-4ef5-a357-0ba55a0857ee\.user_uploaded\media_1797953658475_1eea2e73.jpg"
)
OUT_ICO = Path(r"D:\programacionprueba\edicionprueba\launcher\deysing_pro.ico")
OUT_PNG = Path(r"D:\programacionprueba\edicionprueba\launcher\deysing_pro_icon.png")
OUT_LOGO_CLEAN = Path(r"D:\programacionprueba\edicionprueba\launcher\deysing_logo_blanco.png")
OUT_ICO.parent.mkdir(parents=True, exist_ok=True)


def extract_white_logo(src_path: Path) -> Image.Image:
    """
    Extract the mirrored/transparent logo silhouette from the deep royal-blue vinyl sign photo
    and turn every non-blue logo pixel (outer rounded frame, 'd' body, and 5-finger handprint)
    into crisp pure white (#FFFFFF) with smooth anti-aliased edges.
    """
    im = Image.open(src_path).convert("RGB")
    arr = np.array(im, dtype=np.uint8)
    h, w = arr.shape[:2]

    # Crop central logo region (ignoring the small edge artifact on the far right border x > 0.85*w)
    x_left = int(w * 0.20)
    x_right = int(w * 0.80)
    y_top = int(h * 0.06)
    y_bot = int(h * 0.94)
    crop = arr[y_top:y_bot, x_left:x_right]

    # Sample the uniform deep royal blue vinyl color from top/bottom borders of the crop
    bgr = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)

    border_samples = np.concatenate(
        [
            lab[:25, :, :].reshape(-1, 3),
            lab[-25:, :, :].reshape(-1, 3),
            lab[:, :25, :].reshape(-1, 3),
            lab[:, -25:, :].reshape(-1, 3),
        ],
        axis=0,
    )
    bg_lab = np.median(border_samples, axis=0)

    # Perceptual Lab distance from deep blue background
    dist = np.linalg.norm(lab - bg_lab[None, None, :], axis=2)

    # Smooth soft alpha mask separating logo (dist > ~26) from deep blue vinyl (dist < ~18)
    alpha_f = np.clip((dist - 19.0) / 14.0, 0.0, 1.0)
    alpha = (alpha_f * 255.0).astype(np.uint8)

    # Remove tiny dust specks while preserving the 5 little fingers of the handprint
    num, lbl, stats, _ = cv2.connectedComponentsWithStats((alpha > 110).astype(np.uint8), connectivity=8)
    keep = np.zeros_like(alpha)
    for i in range(1, num):
        if stats[i, cv2.CC_STAT_AREA] >= 45:
            keep[lbl == i] = 255

    # Close microscopic pinholes inside the mirror reflection (e.g. tiny dark reflection dots)
    # without merging the small fingers or closing the inner circle/gaps
    k_tiny = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    keep_clean = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, k_tiny, iterations=1)
    # Smooth the large outer 'd' frame cleanly so photo glare looks vector-crisp,
    # while keeping the delicate 5-finger handprint sharp!
    num2, lbl2, stats2, _ = cv2.connectedComponentsWithStats((keep_clean > 127).astype(np.uint8), connectivity=8)
    largest_id = 1 + int(np.argmax(stats2[1:, cv2.CC_STAT_AREA])) if num2 > 1 else 0
    main_frame = np.where(lbl2 == largest_id, 255, 0).astype(np.uint8)
    hand_parts = np.where((keep_clean > 127) & (lbl2 != largest_id), 255, 0).astype(np.uint8)

    # Vector-smooth the main 'd' frame edges
    main_smooth = cv2.GaussianBlur(main_frame, (11, 11), 3.0)
    main_smooth = np.clip((main_smooth.astype(np.float32) - 118.0) * 6.0 + 127.0, 0, 255).astype(np.uint8)
    # Gentle smooth on the handprint
    hand_smooth = cv2.GaussianBlur(hand_parts, (5, 5), 1.1)
    hand_smooth = np.clip((hand_smooth.astype(np.float32) - 115.0) * 5.0 + 127.0, 0, 255).astype(np.uint8)

    alpha_final = np.maximum(main_smooth, hand_smooth)

    # Tight bounding box around the white logo
    ys, xs = np.where(alpha_final > 16)
    x1, x2 = int(xs.min()), int(xs.max()) + 1
    y1, y2 = int(ys.min()), int(ys.max()) + 1
    a_tight = alpha_final[y1:y2, x1:x2]

    # Pure crisp WHITE RGB + clean alpha
    rgba = np.zeros((a_tight.shape[0], a_tight.shape[1], 4), dtype=np.uint8)
    rgba[:, :, :3] = 255
    rgba[:, :, 3] = a_tight
    logo_im = Image.fromarray(rgba, mode="RGBA")
    logo_im.save(OUT_LOGO_CLEAN, format="PNG")
    return logo_im


def build_icon() -> None:
    logo_white = extract_white_logo(SRC_LOGO)

    S = 512
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. Rounded deep royal-blue gradient background matching the user's brand & initial icon
    grad = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / float(S - 1)
        r = int(12 * (1 - t) + 24 * t)
        g = int(28 * (1 - t) + 66 * t)
        b = int(96 * (1 - t) + 196 * t)
        gd.line([(0, y), (S, y)], fill=(r, g, b, 255))

    # Subtle cyan glow top-right
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gld = ImageDraw.Draw(glow)
    for rad in range(250, 0, -4):
        alpha = int(46 * (1.0 - rad / 250.0) ** 2)
        gld.ellipse((S - 115 - rad, 95 - rad, S - 115 + rad, 95 + rad), fill=(56, 189, 248, alpha))
    grad = Image.alpha_composite(grad, glow)

    mask = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((18, 18, S - 18, S - 18), radius=110, fill=255)
    img.paste(grad, (0, 0), mask)

    # Crisp light-cyan outer rim
    draw.rounded_rectangle((22, 22, S - 22, S - 22), radius=106, outline=(125, 211, 252, 175), width=8)

    # 2. Place user's pure-white extracted logo centered in the top section (with subtle drop shadow)
    logo_max = 228
    lw, lh = logo_white.size
    scale = min(logo_max / float(lw), logo_max / float(lh))
    nw, nh = max(16, int(round(lw * scale))), max(16, int(round(lh * scale)))
    logo_rs = logo_white.resize((nw, nh), Image.Resampling.LANCZOS)

    lx = (S - nw) // 2
    ly = 44 + (logo_max - nh) // 2

    # Soft dark shadow behind white logo for extra pop
    shadow_alpha = logo_rs.split()[3].point(lambda p: int(p * 0.45))
    shadow = Image.new("RGBA", (nw, nh), (5, 12, 40, 0))
    shadow.putalpha(shadow_alpha)
    img.alpha_composite(shadow, (lx + 4, ly + 5))
    img.alpha_composite(logo_rs, (lx, ly))

    # 3. Bold "DEY" + gold "PRO" pill below the logo (same style as initial icon)
    try:
        font_big = ImageFont.truetype(r"C:\Windows\Fonts\ariblk.ttf", 112)
        font_sub = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 44)
    except Exception:
        font_big = ImageFont.load_default()
        font_sub = ImageFont.load_default()

    txt = "DEY"
    bb = draw.textbbox((0, 0), txt, font=font_big)
    tw = bb[2] - bb[0]
    draw.text(((S - tw) // 2 + 4, 286), txt, font=font_big, fill=(7, 15, 42, 185))
    draw.text(((S - tw) // 2, 280), txt, font=font_big, fill=(255, 255, 255, 255))

    # Gold PRO pill
    draw.rounded_rectangle((146, 412, 366, 466), radius=24, fill=(250, 204, 21, 255))
    sub = "PRO"
    sbb = draw.textbbox((0, 0), sub, font=font_sub)
    sw = sbb[2] - sbb[0]
    sh = sbb[3] - sbb[1]
    draw.text(((S - sw) // 2, 439 - sh // 2 - 4), sub, font=font_sub, fill=(15, 23, 42, 255))

    img.save(OUT_PNG, format="PNG")
    img.save(OUT_ICO, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print("CUSTOM_ICON_CREATED:", OUT_ICO)


if __name__ == "__main__":
    build_icon()
