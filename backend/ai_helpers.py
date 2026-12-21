"""
Fast, zero-guesswork GPU AI helpers for Antigravity CorelDRAW orchestration.
Run with: D:\\programacionprueba\\.venv\\Scripts\\python.exe

Provides:
- make_grid(image_path, out_path, step=100)
- ocr_image(image_path) -> list[{text, box, score}]
- inpaint_lama(image_path, out_path, boxes=..., mask_path=..., dilate_px=12)
- segment_sam2(image_path, out_dir, objects_spec) -> manifest with RGBA cutouts + exact boxes
- list_fonts(query="") -> installed Windows font names
"""

from __future__ import annotations

import os

os.environ.setdefault("HF_HOME", r"D:\programacionprueba\.cache\huggingface")
os.environ.setdefault("HUGGINGFACE_HUB_CACHE", r"D:\programacionprueba\.cache\huggingface\hub")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TORCH_HOME", r"D:\programacionprueba\.cache\torch")

import argparse
import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw


def _fill_mask_holes(mask_u8: np.ndarray) -> np.ndarray:
    """Fill all interior holes of binary foreground mask so held items/logos aren't left floating."""
    binary = (mask_u8 > 127).astype(np.uint8) * 255
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = np.zeros_like(binary)
    if contours:
        cv2.drawContours(filled, contours, -1, 255, thickness=cv2.FILLED)
    return filled


def _analyze_mask_hole(mask_u8: np.ndarray) -> dict[str, Any]:
    """Measure hole area and maximum inscribed diameter to detect when LaMa would blur."""
    h, w = mask_u8.shape[:2]
    binary = (mask_u8 > 127).astype(np.uint8)
    area_pct = round(100.0 * float(binary.sum()) / float(max(1, h * w)), 2)
    dist = cv2.distanceTransform(binary, cv2.DIST_L2, 5)
    max_radius = float(dist.max()) if dist.size else 0.0
    max_diameter = round(max_radius * 2.0, 1)
    min_dim = float(min(h, w))
    # LaMa blurs wide holes (> ~140 px or > 11% of min side) or large coverage (>= 6%)
    needs_gen = (max_diameter >= 140.0) or (max_diameter / max(1.0, min_dim) >= 0.11) or (area_pct >= 6.0)
    return {
        "hole_area_pct": area_pct,
        "max_hole_diameter_px": max_diameter,
        "needs_generative_bg": bool(needs_gen),
    }


def make_grid(image_path: str | Path, out_path: str | Path, *, step: int = 100, max_side: int = 1400) -> dict[str, Any]:
    im = Image.open(image_path).convert("RGB")
    w, h = im.size
    grid = im.copy()
    draw = ImageDraw.Draw(grid)

    for x in range(0, w, step):
        major = x % (step * 2) == 0
        draw.line([(x, 0), (x, h)], fill=(255, 255, 0) if major else (190, 190, 0), width=2 if major else 1)
        if major:
            draw.text((x + 4, 8), str(x), fill=(255, 255, 0))
            draw.text((x + 4, max(8, h - 28)), str(x), fill=(255, 255, 0))
    for y in range(0, h, step):
        major = y % (step * 2) == 0
        draw.line([(0, y), (w, y)], fill=(255, 255, 0) if major else (190, 190, 0), width=2 if major else 1)
        if major:
            draw.text((8, y + 4), str(y), fill=(255, 255, 0))
            draw.text((max(8, w - 65), y + 4), str(y), fill=(255, 255, 0))

    scale = min(1.0, max_side / float(max(w, h)))
    if scale < 1.0:
        grid = grid.resize((max(16, round(w * scale)), max(16, round(h * scale))), Image.Resampling.LANCZOS)

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    grid.save(out, quality=88)
    return {"width": w, "height": h, "grid_path": str(out.resolve())}


def ocr_image(image_path: str | Path, *, min_score: float = 0.45) -> list[dict[str, Any]]:
    from rapidocr_onnxruntime import RapidOCR

    im = Image.open(image_path).convert("RGB")
    arr = np.array(im)
    ocr = RapidOCR()
    res, _ = ocr(arr)
    items: list[dict[str, Any]] = []
    for item in res or []:
        poly, text, score = item[0], str(item[1] or "").strip(), float(item[2])
        if not text or score < min_score:
            continue
        pts = np.array(poly, dtype=np.int32)
        x1, y1 = int(np.min(pts[:, 0])), int(np.min(pts[:, 1]))
        x2, y2 = int(np.max(pts[:, 0])), int(np.max(pts[:, 1]))
        items.append({"text": text, "box": [x1, y1, x2, y2], "score": round(score, 3)})
    return items


def inpaint_lama(
    image_path: str | Path,
    out_path: str | Path,
    *,
    boxes: list[list[int]] | None = None,
    mask_path: str | Path | None = None,
    dilate_px: int = 12,
    device: str | None = None,
) -> dict[str, Any]:
    """Erase text/objects using local GPU LaMa (`layerd.models.inpaint.build_inpaint('lama')`)."""
    import torch
    from layerd.models.inpaint import build_inpaint

    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    im = Image.open(image_path).convert("RGB")
    arr = np.array(im, dtype=np.uint8)
    h, w = arr.shape[:2]

    mask = np.zeros((h, w), dtype=np.uint8)
    if mask_path:
        m_im = Image.open(mask_path).convert("L").resize((w, h), Image.Resampling.NEAREST)
        mask = np.maximum(mask, (np.array(m_im) > 127).astype(np.uint8) * 255)
    for b in boxes or []:
        x1, y1, x2, y2 = [int(round(v)) for v in b]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 > x1 and y2 > y1:
            mask[y1:y2, x1:x2] = 255

    if dilate_px > 0 and np.any(mask > 0):
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dilate_px * 2 + 1, dilate_px * 2 + 1))
        mask = cv2.dilate(mask, k, iterations=1)

    if np.any(mask > 0):
        lama = build_inpaint("lama", device=dev)
        out_arr = lama.infer(arr, mask > 0)
    else:
        out_arr = arr

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out_arr, mode="RGB").save(out, format="PNG")
    return {"ok": True, "output": str(out.resolve()), "width": w, "height": h, "device": dev}


def segment_sam2(
    image_path: str | Path,
    out_dir: str | Path,
    objects_spec: list[dict[str, Any]],
    *,
    device: str | None = None,
) -> dict[str, Any]:
    """
    Segment multiple objects cleanly in a single SAM 2.1 load (float32 on CUDA).
    Each entry in `objects_spec`:
      {
        "id": "oso_miel",
        "points": [[x, y], ...],      # optional positive/negative points in original image px
        "labels": [1, 1, 0, ...],     # 1=foreground, 0=background
        "box": [x1, y1, x2, y2],      # optional bounding box in original image px
        "feather_px": 1               # optional alpha edge smoothing (default 1)
      }
    Saves tight RGBA PNG cutouts + union mask + manifest.json in `out_dir`.
    """
    import torch
    from transformers import Sam2Model, Sam2Processor

    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    im = Image.open(image_path).convert("RGB")
    arr = np.array(im, dtype=np.uint8)
    h, w = arr.shape[:2]

    processor = Sam2Processor.from_pretrained("facebook/sam2.1-hiera-small", local_files_only=True)
    model = Sam2Model.from_pretrained("facebook/sam2.1-hiera-small", local_files_only=True).to(dev, dtype=torch.float32)
    model.eval()

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    # Pre-compute image embeddings once if supported, else run processor per object cleanly
    union_mask = np.zeros((h, w), dtype=np.uint8)
    cutouts: list[dict[str, Any]] = []

    with torch.no_grad():
        for idx, spec in enumerate(objects_spec):
            oid = str(spec.get("id") or f"obj_{idx + 1:02d}")
            pts = spec.get("points")
            lbls = spec.get("labels")
            box = spec.get("box")
            feather = int(spec.get("feather_px", 1))

            proc_kwargs: dict[str, Any] = {"images": im, "return_tensors": "pt"}
            if pts:
                if not lbls:
                    lbls = [1] * len(pts)
                proc_kwargs["input_points"] = [[[[float(p[0]), float(p[1])] for p in pts]]]
                proc_kwargs["input_labels"] = [[[int(v) for v in lbls]]]
            if box:
                proc_kwargs["input_boxes"] = [[[float(box[0]), float(box[1]), float(box[2]), float(box[3])]]]

            inputs = processor(**proc_kwargs).to(dev)
            outputs = model(**inputs, multimask_output=True)
            logits_post = processor.post_process_masks(
                outputs.pred_masks.cpu(),
                inputs["original_sizes"].cpu(),
                binarize=False,
            )[0][0]  # shape: (num_masks, H, W)
            scores = outputs.iou_scores.cpu().numpy()[0, 0]
            best_idx = int(np.argmax(scores))
            logits = logits_post[best_idx].numpy()
            mask_bin = (logits > 0.0).astype(np.uint8) * 255

            if not np.any(mask_bin > 0):
                cutouts.append({"id": oid, "empty": True})
                continue

            mask_filled = _fill_mask_holes(mask_bin) if spec.get("fill_holes", True) else mask_bin
            union_mask = np.maximum(union_mask, mask_filled)
            # Smooth anti-aliased alpha directly from continuous logits + filled interior holes
            alpha = np.clip((logits + 0.6) / 2.2, 0.0, 1.0)
            alpha = (alpha * 255.0).astype(np.uint8)
            alpha[logits < -1.5] = 0
            if spec.get("fill_holes", True):
                alpha = np.maximum(alpha, mask_filled)
            if feather > 0:
                k = feather * 2 + 1
                alpha = cv2.GaussianBlur(alpha, (k, k), 0.5)

            ys, xs = np.where(alpha > 10)
            x1, x2 = int(xs.min()), int(xs.max()) + 1
            y1, y2 = int(ys.min()), int(ys.max()) + 1

            crop_rgb = arr[y1:y2, x1:x2]
            crop_a = alpha[y1:y2, x1:x2]
            rgba = np.dstack([crop_rgb, crop_a])

            png_file = out_path / f"{oid}.png"
            Image.fromarray(rgba, mode="RGBA").save(png_file, format="PNG")
            cutouts.append(
                {
                    "id": oid,
                    "path": str(png_file.resolve()),
                    "x": x1,
                    "y": y1,
                    "w": x2 - x1,
                    "h": y2 - y1,
                    "iou": round(float(scores[best_idx]), 3),
                }
            )

    union_path = out_path / "_union_mask.png"
    Image.fromarray(union_mask, mode="L").save(union_path, format="PNG")

    manifest = {
        "image_width": w,
        "image_height": h,
        "union_mask": str(union_path.resolve()),
        "cutouts": cutouts,
    }
    (out_path / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def run_pipeline(
    image_path: str | Path,
    out_dir: str | Path,
    plan: dict[str, Any],
    *,
    device: str | None = None,
) -> dict[str, Any]:
    """
    All-in-one single-process GPU pipeline (1 single PyTorch/CUDA startup):
      1. Optional LaMa text removal (`text_boxes`) -> `clean_notext.png`
      2. Optional SAM 2.1 multi-object segmentation (`objects`) -> `<id>.png` RGBA + `_union_mask.png`
      3. Optional LaMa clean background (`clean_bg_after_objects`) -> `01_fondo_limpio.png`
      4. Saves `manifest.json` with exact (x, y, w, h) coordinates ready for CorelDesigner.
    """
    import torch
    from layerd.models.inpaint import build_inpaint
    from transformers import Sam2Model, Sam2Processor

    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    im = Image.open(image_path).convert("RGB")
    arr = np.array(im, dtype=np.uint8)
    h, w = arr.shape[:2]

    text_boxes = plan.get("text_boxes") or []
    objects_spec = plan.get("objects") or []
    clean_bg = bool(plan.get("clean_bg_after_objects", True))
    text_dilate = int(plan.get("text_dilate", 12))
    obj_dilate = int(plan.get("obj_dilate", 16))

    lama_model = None

    def _get_lama():
        nonlocal lama_model
        if lama_model is None:
            lama_model = build_inpaint("lama", device=dev)
        return lama_model

    # Step 1: Erase text boxes with LaMa
    work_arr = arr.copy()
    text_mask_full = np.zeros((h, w), dtype=np.uint8)
    if text_boxes:
        tmask = np.zeros((h, w), dtype=np.uint8)
        for b in text_boxes:
            x1, y1, x2, y2 = [int(round(v)) for v in b]
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(w, x2), min(h, y2)
            if x2 > x1 and y2 > y1:
                tmask[y1:y2, x1:x2] = 255
        if text_dilate > 0 and np.any(tmask > 0):
            k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (text_dilate * 2 + 1, text_dilate * 2 + 1))
            tmask = cv2.dilate(tmask, k, iterations=1)
        text_mask_full = tmask
        if np.any(tmask > 0):
            work_arr = _get_lama().infer(work_arr, tmask > 0)

    clean_notext_im = Image.fromarray(work_arr, mode="RGB")
    clean_notext_path = out_path / "_clean_notext.png"
    clean_notext_im.save(clean_notext_path, format="PNG")

    # Step 2: Segment all objects in ONE SAM 2.1 load
    union_mask = np.zeros((h, w), dtype=np.uint8)
    cutouts: list[dict[str, Any]] = []

    if objects_spec:
        processor = Sam2Processor.from_pretrained("facebook/sam2.1-hiera-small", local_files_only=True)
        sam = Sam2Model.from_pretrained("facebook/sam2.1-hiera-small", local_files_only=True).to(dev, dtype=torch.float32)
        sam.eval()
        with torch.no_grad():
            for idx, spec in enumerate(objects_spec):
                oid = str(spec.get("id") or f"obj_{idx + 1:02d}")
                pts = spec.get("points")
                lbls = spec.get("labels")
                box = spec.get("box")
                feather = int(spec.get("feather_px", 1))

                proc_kwargs: dict[str, Any] = {"images": clean_notext_im, "return_tensors": "pt"}
                if pts:
                    if not lbls:
                        lbls = [1] * len(pts)
                    proc_kwargs["input_points"] = [[[[float(p[0]), float(p[1])] for p in pts]]]
                    proc_kwargs["input_labels"] = [[[int(v) for v in lbls]]]
                if box:
                    proc_kwargs["input_boxes"] = [[[float(box[0]), float(box[1]), float(box[2]), float(box[3])]]]

                inputs = processor(**proc_kwargs).to(dev)
                outputs = sam(**inputs, multimask_output=True)
                logits_post = processor.post_process_masks(
                    outputs.pred_masks.cpu(),
                    inputs["original_sizes"].cpu(),
                    binarize=False,
                )[0][0]
                scores = outputs.iou_scores.cpu().numpy()[0, 0]
                best_idx = int(np.argmax(scores))
                logits = logits_post[best_idx].numpy()
                mask_bin = (logits > 0.0).astype(np.uint8) * 255

                if not np.any(mask_bin > 0):
                    cutouts.append({"id": oid, "empty": True})
                    continue

                mask_filled = _fill_mask_holes(mask_bin) if spec.get("fill_holes", True) else mask_bin
                union_mask = np.maximum(union_mask, mask_filled)
                alpha = np.clip((logits + 0.6) / 2.2, 0.0, 1.0)
                alpha = (alpha * 255.0).astype(np.uint8)
                alpha[logits < -1.5] = 0
                if spec.get("fill_holes", True):
                    alpha = np.maximum(alpha, mask_filled)
                if feather > 0:
                    k = feather * 2 + 1
                    alpha = cv2.GaussianBlur(alpha, (k, k), 0.5)

                ys, xs = np.where(alpha > 10)
                x1, x2 = int(xs.min()), int(xs.max()) + 1
                y1, y2 = int(ys.min()), int(ys.max()) + 1

                rgba = np.dstack([work_arr[y1:y2, x1:x2], alpha[y1:y2, x1:x2]])
                png_file = out_path / f"{oid}.png"
                Image.fromarray(rgba, mode="RGBA").save(png_file, format="PNG")
                cutouts.append(
                    {
                        "id": oid,
                        "path": str(png_file.resolve()),
                        "x": x1,
                        "y": y1,
                        "w": x2 - x1,
                        "h": y2 - y1,
                        "iou": round(float(scores[best_idx]), 3),
                    }
                )

    # Always fill interior holes in union_mask AND combine text_mask_full so blend-bg also fixes
    # any LaMa blur over large title text areas!
    union_mask = _fill_mask_holes(union_mask)
    full_erase_mask = np.maximum(union_mask, text_mask_full)
    union_path = out_path / "_union_mask.png"
    Image.fromarray(full_erase_mask, mode="L").save(union_path, format="PNG")
    hole_stats = _analyze_mask_hole(full_erase_mask)

    # Step 3: Clean background behind cut objects using same LaMa instance.
    # If needs_generative_bg is True, save LaMa result ONLY as hidden `_lama_draft_bg.png` so the
    # web UI never exposes or caches a blurry temporary LaMa background before image-generator finishes!
    bg_arr = work_arr
    if clean_bg and np.any(union_mask > 0):
        omask = union_mask
        if obj_dilate > 0:
            k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (obj_dilate * 2 + 1, obj_dilate * 2 + 1))
            omask = cv2.dilate(omask, k, iterations=1)
        bg_arr = _get_lama().infer(work_arr, omask > 0)

    if hole_stats["needs_generative_bg"]:
        bg_path = out_path / "_lama_draft_bg.png"
    else:
        bg_path = out_path / "01_fondo_limpio.png"
    Image.fromarray(bg_arr, mode="RGB").save(bg_path, format="PNG")

    manifest = {
        "image_width": w,
        "image_height": h,
        "background_path": str(bg_path.resolve()),
        "final_background_target": str((out_path / "01_fondo_limpio.png").resolve()),
        "clean_notext_path": str(clean_notext_path.resolve()),
        "union_mask_path": str(union_path.resolve()),
        **hole_stats,
        "cutouts": cutouts,
    }
    (out_path / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def blend_clean_bg(
    base_notext_path: str | Path,
    generated_bg_path: str | Path,
    union_mask_path: str | Path,
    out_path: str | Path,
    *,
    dilate_px: int = 20,
    feather_px: int = 30,
    color_match: bool = True,
) -> dict[str, Any]:
    """
    Seamlessly fuse a generative clean background (`image-generator` / Nano Banana) into the
    exact object holes (`union_mask_path`) of `base_notext_path`:
      - Outside the mask: 100% pixel-exact original background (zero alignment shift with cutouts).
      - Inside the mask: photorealistic generative reconstruction (zero LaMa grey blur, zero ghosts).
      - Boundary ring Lab color/luminance matching ensures invisible transitions.
    """
    base_im = Image.open(base_notext_path).convert("RGB")
    w, h = base_im.size
    gen_im = Image.open(generated_bg_path).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    mask_im = Image.open(union_mask_path).convert("L").resize((w, h), Image.Resampling.NEAREST)

    base_arr = np.array(base_im, dtype=np.uint8)
    gen_arr = np.array(gen_im, dtype=np.uint8)
    mask_bin = _fill_mask_holes(np.array(mask_im, dtype=np.uint8))

    if not np.any(mask_bin > 0):
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        base_im.save(out, format="PNG")
        return {"ok": True, "output": str(out.resolve()), "blended": False}

    # Dilate mask to swallow any dark halo / edge shadow from the removed subject
    if dilate_px > 0:
        kd = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dilate_px * 2 + 1, dilate_px * 2 + 1))
        mask_dil = cv2.dilate(mask_bin, kd, iterations=1)
    else:
        mask_dil = mask_bin.copy()

    # Optional Lab color/exposure matching on a ring just outside the hole
    gen_matched = gen_arr.astype(np.float32)
    if color_match:
        ring_outer = cv2.dilate(
            mask_dil, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (91, 91)), iterations=1
        )
        ring = (ring_outer > 127) & (mask_dil <= 127)
        if int(ring.sum()) > 200:
            base_lab = cv2.cvtColor(base_arr, cv2.COLOR_RGB2LAB).astype(np.float32)
            gen_lab = cv2.cvtColor(gen_arr, cv2.COLOR_RGB2LAB).astype(np.float32)
            for ch in range(3):
                b_vals = base_lab[:, :, ch][ring]
                g_vals = gen_lab[:, :, ch][ring]
                b_mean, b_std = float(b_vals.mean()), float(b_vals.std()) + 1e-4
                g_mean, g_std = float(g_vals.mean()), float(g_vals.std()) + 1e-4
                scale = float(np.clip(b_std / g_std, 0.72, 1.35))
                gen_lab[:, :, ch] = np.clip((gen_lab[:, :, ch] - g_mean) * scale + b_mean, 0.0, 255.0)
            gen_matched = cv2.cvtColor(gen_lab.astype(np.uint8), cv2.COLOR_LAB2RGB).astype(np.float32)

    # Smooth feathered transition mask (1.0 inside hole, smooth ramp outward)
    if feather_px > 0:
        kf = feather_px * 2 + 1
        alpha_f = cv2.GaussianBlur(mask_dil.astype(np.float32) / 255.0, (kf, kf), 0)
        # Keep core of the original mask strictly 1.0 so zero ghost pixels ever bleed through
        core = (mask_bin > 127).astype(np.float32)
        alpha_f = np.maximum(alpha_f, core)
        alpha_f = np.clip(alpha_f, 0.0, 1.0)[:, :, None]
    else:
        alpha_f = (mask_dil > 127).astype(np.float32)[:, :, None]

    blended = base_arr.astype(np.float32) * (1.0 - alpha_f) + gen_matched * alpha_f
    out_arr = np.clip(blended, 0, 255).astype(np.uint8)

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out_arr, mode="RGB").save(out, format="PNG")
    return {
        "ok": True,
        "output": str(out.resolve()),
        "width": w,
        "height": h,
        "blended": True,
        **_analyze_mask_hole(mask_bin),
    }


def list_fonts(query: str = "") -> list[str]:
    import winreg

    found: set[str] = set()
    q = query.strip().lower()
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts") as key:
                i = 0
                while True:
                    try:
                        name, _, _ = winreg.EnumValue(key, i)
                        clean = name.split(" (")[0].strip()
                        if not q or q in clean.lower():
                            found.add(clean)
                        i += 1
                    except OSError:
                        break
        except OSError:
            pass
    return sorted(found)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fast GPU AI helpers for Antigravity CorelDRAW Studio.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_g = sub.add_parser("grid")
    p_g.add_argument("image")
    p_g.add_argument("output")
    p_g.add_argument("--step", type=int, default=100)

    p_o = sub.add_parser("ocr")
    p_o.add_argument("image")

    p_l = sub.add_parser("lama")
    p_l.add_argument("image")
    p_l.add_argument("output")
    p_l.add_argument("--boxes-json", default="")
    p_l.add_argument("--mask", default="")
    p_l.add_argument("--dilate", type=int, default=12)

    p_s = sub.add_parser("sam2")
    p_s.add_argument("image")
    p_s.add_argument("out_dir")
    p_s.add_argument("--spec-json", required=True)

    p_p = sub.add_parser("pipeline")
    p_p.add_argument("image")
    p_p.add_argument("out_dir")
    p_p.add_argument("--plan-json", required=True)

    p_b = sub.add_parser("blend-bg")
    p_b.add_argument("base_notext")
    p_b.add_argument("generated_bg")
    p_b.add_argument("union_mask")
    p_b.add_argument("output")
    p_b.add_argument("--dilate", type=int, default=20)
    p_b.add_argument("--feather", type=int, default=30)
    p_b.add_argument("--no-color-match", action="store_true")

    p_f = sub.add_parser("fonts")
    p_f.add_argument("--query", default="")

    args = parser.parse_args()
    if args.cmd == "grid":
        print(json.dumps(make_grid(args.image, args.output, step=args.step), ensure_ascii=False))
    elif args.cmd == "ocr":
        print(json.dumps(ocr_image(args.image), ensure_ascii=False))
    elif args.cmd == "lama":
        boxes = json.loads(Path(args.boxes_json).read_text(encoding="utf-8-sig")) if args.boxes_json else None
        print(
            json.dumps(
                inpaint_lama(args.image, args.output, boxes=boxes, mask_path=args.mask or None, dilate_px=args.dilate),
                ensure_ascii=False,
            )
        )
    elif args.cmd == "sam2":
        spec = json.loads(Path(args.spec_json).read_text(encoding="utf-8-sig"))
        print(json.dumps(segment_sam2(args.image, args.out_dir, spec), ensure_ascii=False))
    elif args.cmd == "pipeline":
        plan = json.loads(Path(args.plan_json).read_text(encoding="utf-8-sig"))
        print(json.dumps(run_pipeline(args.image, args.out_dir, plan), ensure_ascii=False))
    elif args.cmd == "blend-bg":
        print(
            json.dumps(
                blend_clean_bg(
                    args.base_notext,
                    args.generated_bg,
                    args.union_mask,
                    args.output,
                    dilate_px=args.dilate,
                    feather_px=args.feather,
                    color_match=not args.no_color_match,
                ),
                ensure_ascii=False,
            )
        )
    elif args.cmd == "fonts":
        print(json.dumps(list_fonts(args.query), ensure_ascii=False))


if __name__ == "__main__":
    main()
