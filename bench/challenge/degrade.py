"""Deterministic OpenCV/Pillow realistic capture degradation effects."""
from __future__ import annotations

import math
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


BoxXYWH = tuple[float, float, float, float]


def _load_stamp_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _smooth_noise(h: int, w: int, scale: int, rng: np.random.Generator) -> np.ndarray:
    gh = max(2, h // scale)
    gw = max(2, w // scale)
    grid = rng.uniform(-1.0, 1.0, size=(gh, gw)).astype(np.float32)
    return cv2.resize(grid, (w, h), interpolation=cv2.INTER_CUBIC)


def _xywh_to_corners(b: BoxXYWH) -> np.ndarray:
    x, y, bw, bh = b
    return np.array([[x, y], [x + bw, y], [x + bw, y + bh], [x, y + bh]], dtype=np.float32)


def _corners_to_xywh(pts: np.ndarray, w: int, h: int) -> BoxXYWH:
    xs = np.clip(pts[:, 0], 0, w - 1)
    ys = np.clip(pts[:, 1], 0, h - 1)
    x0, x1 = float(xs.min()), float(xs.max())
    y0, y1 = float(ys.min()), float(ys.max())
    return (x0, y0, max(1.0, x1 - x0), max(1.0, y1 - y0))


def apply_fold_creases(
    img: np.ndarray,
    horiz: list[float],
    vert: list[float],
    panel_shade: float,
    mild_bend: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Realistic straight/gently curved paper fold creases with subtle planar panel tilt."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    out = img.astype(np.float32)

    # Mild smooth sheet warp across fold lines (never ripples individual text lines)
    if mild_bend > 0.0 and (horiz or vert):
        dx = np.zeros((h, w), dtype=np.float32)
        dy = np.zeros((h, w), dtype=np.float32)
        for frac in horiz:
            cy = frac * h
            # Gentle tent-like vertical compression near the fold line
            dist = (yy - cy) / float(h)
            dy += mild_bend * 1.4 * np.exp(-((dist / 0.055) ** 2)) * np.sign(dist)
        for frac in vert:
            cx = frac * w
            dist = (xx - cx) / float(w)
            dx += mild_bend * 1.2 * np.exp(-((dist / 0.055) ** 2)) * np.sign(dist)
        map_x = np.clip(xx + dx, 0, w - 1)
        map_y = np.clip(yy + dy, 0, h - 1)
        out = cv2.remap(out, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    # Subtle planar illumination difference between folded paper facets
    shade = np.ones((h, w), dtype=np.float32)
    for idx, frac in enumerate(horiz):
        cy = frac * h + rng.uniform(-4.0, 4.0)
        # Very slight natural slant on the fold line
        slant = rng.uniform(-0.006, 0.006)
        line_y = cy + (xx - w * 0.5) * slant
        dist = yy - line_y
        # Soft facet angle shift on either side of the fold
        facet = np.tanh(dist / 36.0) * (panel_shade * (1.0 if idx % 2 == 0 else -0.85))
        # Narrow crease highlight + adjacent narrow shadow right along the fold ridge
        ridge = np.exp(-((dist + 2.5) ** 2) / 16.0) * 0.055 - np.exp(-((dist - 4.0) ** 2) / 34.0) * 0.115
        shade += facet + ridge

    for idx, frac in enumerate(vert):
        cx = frac * w + rng.uniform(-4.0, 4.0)
        slant = rng.uniform(-0.006, 0.006)
        line_x = cx + (yy - h * 0.5) * slant
        dist = xx - line_x
        facet = np.tanh(dist / 42.0) * (panel_shade * 0.75 * (1.0 if idx % 2 == 0 else -1.0))
        ridge = np.exp(-((dist + 2.5) ** 2) / 16.0) * 0.050 - np.exp(-((dist - 4.0) ** 2) / 34.0) * 0.105
        shade += facet + ridge

    shade = np.clip(shade, 0.78, 1.07)
    return np.clip(out * shade[..., None], 0, 255).astype(np.uint8)


def apply_phone_shadow(
    img: np.ndarray,
    kind: str,
    darkness: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """One large, soft, realistic shadow as cast by a phone, hand, or window frame."""
    h, w = img.shape[:2]
    mask = np.zeros((h, w), dtype=np.float32)

    if kind == "phone_hand_bottom_right":
        # Rounded smartphone + hand silhouette entering from bottom-right edge
        cv2.ellipse(
            mask,
            center=(int(w * 0.86), int(h * 0.88)),
            axes=(int(w * 0.40), int(h * 0.30)),
            angle=-26.0,
            startAngle=0,
            endAngle=360,
            color=1.0,
            thickness=-1,
        )
        # Arm/wrist extension toward bottom-right corner
        pts = np.array([
            [int(w * 0.58), int(h * 1.05)],
            [int(w * 0.78), int(h * 0.72)],
            [int(w * 1.12), int(h * 0.85)],
            [int(w * 1.05), int(h * 1.15)],
        ], dtype=np.int32)
        cv2.fillConvexPoly(mask, pts, 1.0)
        blur_k = int(min(h, w) * 0.16) | 1
        mask = cv2.GaussianBlur(mask, (blur_k, blur_k), blur_k * 0.28)

    elif kind == "phone_hand_left_edge":
        # Broad soft hand/phone shadow entering from the left side across lower-left to mid-page
        cv2.ellipse(
            mask,
            center=(int(w * 0.06), int(h * 0.62)),
            axes=(int(w * 0.36), int(h * 0.26)),
            angle=18.0,
            startAngle=0,
            endAngle=360,
            color=1.0,
            thickness=-1,
        )
        pts = np.array([
            [int(-w * 0.08), int(h * 0.42)],
            [int(w * 0.30), int(h * 0.55)],
            [int(w * 0.22), int(h * 0.92)],
            [int(-w * 0.08), int(h * 0.98)],
        ], dtype=np.int32)
        cv2.fillConvexPoly(mask, pts, 1.0)
        blur_k = int(min(h, w) * 0.18) | 1
        mask = cv2.GaussianBlur(mask, (blur_k, blur_k), blur_k * 0.30)

    elif kind == "window_edge_top_left":
        # Single clean soft angled window-frame / shelf shadow across upper-left third
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        yn = yy / float(h)
        xn = xx / float(w)
        val = 0.62 - (xn * 0.92 + yn * 0.78)
        mask = 1.0 / (1.0 + np.exp(-val * 10.0))

    else:
        # Soft overhead room illumination falloff (gently darker at one side)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        yn = yy / float(h)
        xn = xx / float(w)
        val = (xn * 0.7 + yn * 0.85) - 0.85
        mask = 1.0 / (1.0 + np.exp(-val * 8.0))

    mask = np.clip(mask, 0.0, 1.0)
    # Slightly cooler color temperature inside the shadow, matching real ambient light
    factor = np.ones((h, w, 3), dtype=np.float32)
    factor[..., 0] = 1.0 - darkness * mask * 1.04
    factor[..., 1] = 1.0 - darkness * mask * 1.01
    factor[..., 2] = 1.0 - darkness * mask * 0.94
    return np.clip(img.astype(np.float32) * factor, 0, 255).astype(np.uint8)


def apply_diagonal_shadow(
    img: np.ndarray, darkness: float, angle: str, rng: np.random.Generator
) -> np.ndarray:
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    yn = yy / float(h)
    xn = xx / float(w)
    if angle == "bottom_right":
        val = (xn * 0.85 + yn * 0.95) - 1.02
    else:
        val = 0.72 - (xn * 0.9 + yn * 0.8)
    mask = 1.0 / (1.0 + np.exp(-val * 14.0))
    wobble = _smooth_noise(h, w, 180, rng) * 0.06
    mask = np.clip(mask + wobble * mask * (1.0 - mask) * 4.0, 0.0, 1.0)

    factor = np.ones((h, w, 3), dtype=np.float32)
    factor[..., 0] = 1.0 - darkness * mask * 1.04
    factor[..., 1] = 1.0 - darkness * mask * 1.01
    factor[..., 2] = 1.0 - darkness * mask * 0.94
    out = np.clip(img.astype(np.float32) * factor, 0, 255).astype(np.uint8)
    return out


def apply_warm_photo_cast(img: np.ndarray, strength: float) -> np.ndarray:
    arr = img.astype(np.float32)
    arr[..., 0] *= (1.0 + 0.04 * strength)
    arr[..., 1] *= (1.0 + 0.01 * strength)
    arr[..., 2] *= (1.0 - 0.07 * strength)
    return np.clip(arr, 0, 255).astype(np.uint8)


def apply_slight_tilt(
    img: np.ndarray, angle_deg: float, boxes: dict[str, BoxXYWH]
) -> tuple[np.ndarray, dict[str, BoxXYWH]]:
    h, w = img.shape[:2]
    pad = int(max(h, w) * 0.035)
    canvas = np.full((h + 2 * pad, w + 2 * pad, 3), 232, dtype=np.uint8)
    canvas[pad:pad + h, pad:pad + w] = img
    ch, cw = canvas.shape[:2]
    M = cv2.getRotationMatrix2D((cw / 2.0, ch / 2.0), angle_deg, 1.0)
    rotated = cv2.warpAffine(canvas, M, (cw, ch), flags=cv2.INTER_LINEAR, borderValue=(218, 214, 206))

    new_boxes: dict[str, BoxXYWH] = {}
    for k, b in boxes.items():
        pts = _xywh_to_corners(b)
        pts[:, 0] += pad
        pts[:, 1] += pad
        ones = np.ones((4, 1), dtype=np.float32)
        pts_h = np.hstack([pts, ones])
        warped_pts = pts_h @ M.T
        new_boxes[k] = _corners_to_xywh(warped_pts, cw, ch)
    return rotated, new_boxes


def apply_perspective_desk(
    img: np.ndarray,
    tilt_deg: float,
    keystone: float,
    rng: np.random.Generator,
    boxes: dict[str, BoxXYWH],
) -> tuple[np.ndarray, dict[str, BoxXYWH]]:
    h, w = img.shape[:2]
    margin = int(min(h, w) * 0.065)
    out_w = w + 2 * margin
    out_h = h + 2 * margin

    # Synthetic matte wooden/slate desk surface
    base = np.array([128.0, 106.0, 88.0], dtype=np.float32)
    grain = _smooth_noise(out_h, out_w, 12, rng) * 7.0 + _smooth_noise(out_h, out_w, 90, rng) * 10.0
    streak = cv2.resize(rng.uniform(-6.0, 6.0, size=(out_h // 20 + 2, 4)).astype(np.float32), (out_w, out_h))
    desk = np.clip(base[None, None, :] + (grain + streak)[..., None], 40, 210)

    src = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
    kx = w * keystone
    ky = h * keystone * 0.5
    rad = math.radians(tilt_deg)
    cx, cy = out_w / 2.0, out_h / 2.0

    dst_raw = np.float32([
        [margin + kx, margin + ky * 0.4],
        [out_w - margin - kx * 0.4, margin + ky],
        [out_w - margin - kx * 0.15, out_h - margin - ky * 0.2],
        [margin + kx * 0.25, out_h - margin - ky * 0.6],
    ])
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    dst = np.zeros_like(dst_raw)
    for i in range(4):
        dx = dst_raw[i, 0] - cx
        dy = dst_raw[i, 1] - cy
        dst[i, 0] = np.clip(cx + dx * cos_a - dy * sin_a, 8, out_w - 8)
        dst[i, 1] = np.clip(cy + dx * sin_a + dy * cos_a, 8, out_h - 8)

    H = cv2.getPerspectiveTransform(src, dst)
    mask = np.full((h, w), 255, dtype=np.uint8)
    warped_doc = cv2.warpPerspective(img, H, (out_w, out_h), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255))
    warped_mask = cv2.warpPerspective(mask, H, (out_w, out_h), flags=cv2.INTER_LINEAR, borderValue=0)

    shadow_mask = cv2.GaussianBlur(warped_mask, (31, 31), 10)
    shadow_shift = np.roll(np.roll(shadow_mask, 8, axis=0), 8, axis=1).astype(np.float32) / 255.0
    desk *= (1.0 - 0.38 * shadow_shift[..., None])

    alpha = (warped_mask.astype(np.float32) / 255.0)[..., None]
    out = warped_doc.astype(np.float32) * alpha + desk * (1.0 - alpha)

    new_boxes: dict[str, BoxXYWH] = {}
    for k, b in boxes.items():
        pts = _xywh_to_corners(b).reshape(1, 4, 2)
        warped_pts = cv2.perspectiveTransform(pts, H).reshape(4, 2)
        new_boxes[k] = _corners_to_xywh(warped_pts, out_w, out_h)
    return np.clip(out, 0, 255).astype(np.uint8), new_boxes


def apply_defocus_blur(img: np.ndarray, radius: float) -> np.ndarray:
    pil = Image.fromarray(img)
    pil = pil.filter(ImageFilter.GaussianBlur(radius=radius))
    return np.array(pil)


def apply_uneven_vignette(img: np.ndarray, strength: float) -> np.ndarray:
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    yn = (yy - h * 0.45) / (h * 0.65)
    xn = (xx - w * 0.48) / (w * 0.65)
    r2 = xn * xn + yn * yn
    vig = np.clip(1.0 - strength * 0.42 * r2, 0.55, 1.04)
    return np.clip(img.astype(np.float32) * vig[..., None], 0, 255).astype(np.uint8)


def apply_sensor_noise(img: np.ndarray, sigma: float, rng: np.random.Generator) -> np.ndarray:
    noise = rng.normal(0.0, sigma, size=img.shape).astype(np.float32)
    return np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)


def apply_thermal_fade(
    img: np.ndarray,
    boxes: dict[str, BoxXYWH],
    general_fade: float,
    dropout_cols: list[float],
    rng: np.random.Generator,
) -> np.ndarray:
    h, w = img.shape[:2]
    paper_color = np.array([244.0, 241.0, 234.0], dtype=np.float32)
    arr = img.astype(np.float32)

    patch = np.clip(general_fade + _smooth_noise(h, w, 90, rng) * 0.14, 0.15, 0.62)
    arr = arr * (1.0 - patch[..., None]) + paper_color[None, None, :] * patch[..., None]

    for frac in dropout_cols:
        cx = int(frac * w)
        bw = max(1, int(w * 0.0025))
        arr[:, max(0, cx - bw):min(w, cx + bw)] = (
            arr[:, max(0, cx - bw):min(w, cx + bw)] * 0.42 + paper_color * 0.58
        )

    # Severe localized thermal fade across supplier_gstin box so it is genuinely unreadable
    box = boxes.get("#f-supplier_gstin")
    if box is not None:
        x, y, bw, bh = box
        pad_x, pad_y = 26, 6
        x0 = max(0, int(x - pad_x))
        y0 = max(0, int(y - pad_y))
        x1 = min(w, int(x + bw + pad_x))
        y1 = min(h, int(y + bh + pad_y))
        region_h, region_w = y1 - y0, x1 - x0
        if region_h > 0 and region_w > 0:
            ry, rx = np.mgrid[0:region_h, 0:region_w].astype(np.float32)
            ry = (ry - region_h / 2.0) / max(1.0, region_h * 0.55)
            rx = (rx - region_w / 2.0) / max(1.0, region_w * 0.52)
            dist = np.sqrt(rx * rx * 0.65 + ry * ry)
            bleach = np.clip(1.18 - dist * 0.42, 0.0, 0.965)
            scuff = rng.uniform(-0.025, 0.025, size=(region_h, region_w)).astype(np.float32)
            bleach = np.clip(bleach + scuff, 0.0, 0.985)
            sub = arr[y0:y1, x0:x1]
            arr[y0:y1, x0:x1] = sub * (1.0 - bleach[..., None]) + paper_color[None, None, :] * bleach[..., None]

    arr += rng.normal(0.0, 3.0, size=arr.shape).astype(np.float32)
    return np.clip(arr, 0, 255).astype(np.uint8)


def _draw_rubber_stamp(
    label: str,
    sub: str,
    color: tuple[int, int, int],
    w: int,
    h: int,
    heavy: bool,
    rng: np.random.Generator,
) -> Image.Image:
    stamp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(stamp)
    r, g, b = color
    alpha_main = 248 if heavy else 128

    if heavy:
        draw.rectangle([4, 4, w - 5, h - 5], fill=(r, g, b, 232), outline=(r, g, b, 255), width=5)
        draw.rectangle([12, 12, w - 13, h - 13], outline=(255, 240, 240, 220), width=2)
        f1 = _load_stamp_font(max(18, int(h * 0.28)))
        f2 = _load_stamp_font(max(12, int(h * 0.18)))
        draw.text((w // 2, int(h * 0.36)), label, fill=(255, 245, 245, 235), font=f1, anchor="mm")
        draw.text((w // 2, int(h * 0.68)), sub, fill=(255, 235, 235, 220), font=f2, anchor="mm")
    else:
        draw.rectangle([4, 4, w - 5, h - 5], outline=(r, g, b, alpha_main), width=4)
        draw.rectangle([11, 11, w - 12, h - 12], outline=(r, g, b, alpha_main - 20), width=2)
        f1 = _load_stamp_font(max(18, int(h * 0.26)))
        f2 = _load_stamp_font(max(12, int(h * 0.17)))
        draw.text((w // 2, int(h * 0.38)), label, fill=(r, g, b, alpha_main), font=f1, anchor="mm")
        draw.text((w // 2, int(h * 0.68)), sub, fill=(r, g, b, alpha_main - 15), font=f2, anchor="mm")

    arr = np.array(stamp)
    tex = _smooth_noise(h, w, 6, rng)
    gap_thresh = -0.58 if heavy else -0.25
    gaps = tex < gap_thresh
    if heavy:
        arr[gaps, 3] = (arr[gaps, 3].astype(np.float32) * 0.85).astype(np.uint8)
    else:
        arr[gaps, 3] = (arr[gaps, 3].astype(np.float32) * 0.35).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def apply_stamp(
    img: np.ndarray,
    boxes: dict[str, BoxXYWH],
    target_selector: str,
    label: str,
    sub: str,
    color: tuple[int, int, int],
    heavy: bool,
    rng: np.random.Generator,
) -> np.ndarray:
    h, w = img.shape[:2]
    box = boxes.get(target_selector)
    if box is None:
        cx, cy = int(w * 0.78), int(h * 0.78)
        sw, sh = 240, 88
    else:
        bx, by, bw, bh = box
        cx = int(bx + bw * (0.50 if heavy else 0.45))
        cy = int(by + bh * 0.5 + (8 if heavy else 0))
        sw = max(200, int(bw * 1.55)) if heavy else max(225, int(bw * 0.84))
        sh = min(84, max(66, int(bh * 2.2))) if heavy else max(86, int(bh * 0.72))

    stamp = _draw_rubber_stamp(label, sub, color, sw, sh, heavy, rng)
    angle = float(rng.uniform(-11.0, -5.0) if heavy else rng.uniform(-14.0, -7.0))
    stamp = stamp.rotate(angle, expand=True, resample=Image.BICUBIC)

    base = Image.fromarray(img).convert("RGBA")
    px = max(0, min(w - stamp.width, cx - stamp.width // 2))
    py = max(0, min(h - stamp.height, cy - stamp.height // 2))
    base.alpha_composite(stamp, (px, py))
    return np.array(base.convert("RGB"))


def apply_worn_ribbon(img: np.ndarray, fade: float, rng: np.random.Generator) -> np.ndarray:
    h, w = img.shape[:2]
    arr = img.astype(np.float32)
    bands = cv2.resize(rng.uniform(0.0, 0.22, size=(h // 10 + 2, 2)).astype(np.float32), (w, h))
    lift = np.clip(fade + bands, 0.12, 0.52)
    paper = np.array([242.0, 245.0, 240.0], dtype=np.float32)
    arr = arr * (1.0 - lift[..., None]) + paper[None, None, :] * lift[..., None]
    return np.clip(arr, 0, 255).astype(np.uint8)


def apply_grease_blotch(
    img: np.ndarray,
    boxes: dict[str, BoxXYWH],
    target_selector: str,
    rng: np.random.Generator,
) -> np.ndarray:
    h, w = img.shape[:2]
    box = boxes.get(target_selector)
    if box is None:
        return img
    bx, by, bw, bh = box
    cx = bx + bw * 0.5
    cy = by + bh * 0.5 - 4.0
    rx = max(bw * 0.68, 62.0)
    ry = max(bh * 1.05, 19.0)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n1 = _smooth_noise(h, w, 26, rng) * 0.22
    dist = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2) + n1

    inner = np.clip(1.35 - dist * 1.15, 0.0, 0.97)
    ring = np.exp(-((dist - 0.92) ** 2) / 0.015) * 0.55
    alpha = np.clip(inner + ring, 0.0, 0.985)

    stain_color = np.zeros((h, w, 3), dtype=np.float32)
    tex = _smooth_noise(h, w, 14, rng) * 14.0
    stain_color[..., 0] = np.clip(62.0 + tex, 35, 95)
    stain_color[..., 1] = np.clip(44.0 + tex * 0.7, 22, 70)
    stain_color[..., 2] = np.clip(28.0 + tex * 0.5, 14, 50)

    arr = img.astype(np.float32)
    out = arr * (1.0 - alpha[..., None]) + stain_color * alpha[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


def apply_photocopy_scan(
    img: np.ndarray, contrast: float, speckle: float, rng: np.random.Generator
) -> np.ndarray:
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    gray_rgb = np.stack([gray, gray, gray], axis=-1).astype(np.float32)
    arr = img.astype(np.float32) * 0.28 + gray_rgb * 0.72
    arr = (arr - 128.0) * contrast + 128.0
    arr = np.clip(arr, 0, 255)
    h, w = img.shape[:2]
    sp = rng.random((h, w))
    arr[sp < speckle] = rng.uniform(20, 75)
    yy, xx = np.mgrid[0:h, 0:w]
    corner = (xx + (h - yy)) > (w + h - 90)
    arr[corner] = arr[corner] * 0.42
    return np.clip(arr, 0, 255).astype(np.uint8)


def apply_effects(
    img_rgb: np.ndarray,
    effects: list[dict[str, Any]],
    boxes: dict[str, BoxXYWH],
    seed: int,
) -> tuple[np.ndarray, dict[str, list[int]]]:
    """Apply a deterministic sequence of capture effects and return final image + xyxy boxes."""
    rng = np.random.default_rng(seed)
    out = img_rgb.copy()
    cur_boxes = dict(boxes)

    if effects:
        # Apply target-box effects BEFORE geometric warps so stamps/fades align pixel-exact
        box_types = {"thermal_fade", "heavy_stamp_obliterate", "translucent_stamp", "grease_blotch", "worn_ribbon"}
        ordered = [e for e in effects if e["type"] in box_types] + [e for e in effects if e["type"] not in box_types]

        for eff in ordered:
            t = eff["type"]
            if t == "thermal_fade":
                out = apply_thermal_fade(out, cur_boxes, eff.get("general_fade", 0.3), eff.get("dropout_cols", []), rng)
            elif t == "heavy_stamp_obliterate":
                out = apply_stamp(
                    out, cur_boxes, eff["target_selector"], eff["label"], eff["sub"],
                    tuple(eff["color"]), heavy=True, rng=rng,
                )
            elif t == "translucent_stamp":
                out = apply_stamp(
                    out, cur_boxes, eff["target_selector"], eff["label"], eff["sub"],
                    tuple(eff["color"]), heavy=False, rng=rng,
                )
            elif t == "worn_ribbon":
                out = apply_worn_ribbon(out, eff.get("fade", 0.25), rng)
            elif t == "grease_blotch":
                out = apply_grease_blotch(out, cur_boxes, eff["target_selector"], rng)
            elif t == "fold_creases":
                out = apply_fold_creases(
                    out,
                    eff.get("horiz", []),
                    eff.get("vert", []),
                    panel_shade=eff.get("panel_shade", 0.04),
                    mild_bend=eff.get("mild_bend", 0.8),
                    rng=rng,
                )
            elif t == "phone_shadow":
                out = apply_phone_shadow(out, eff.get("kind", "phone_hand_bottom_right"), eff.get("darkness", 0.25), rng)
            elif t == "diagonal_shadow":
                out = apply_diagonal_shadow(out, eff.get("darkness", 0.4), eff.get("angle", "bottom_right"), rng)
            elif t == "warm_photo_cast":
                out = apply_warm_photo_cast(out, eff.get("strength", 0.5))
            elif t == "photocopy_scan":
                out = apply_photocopy_scan(out, eff.get("contrast", 1.15), eff.get("speckle", 0.003), rng)
            elif t == "slight_tilt":
                out, cur_boxes = apply_slight_tilt(out, eff.get("angle", 1.5), cur_boxes)
            elif t == "perspective_desk":
                out, cur_boxes = apply_perspective_desk(
                    out, eff.get("tilt_deg", 5.0), eff.get("keystone", 0.07), rng, cur_boxes
                )
            elif t == "defocus_blur":
                out = apply_defocus_blur(out, eff.get("radius", 0.8))
            elif t == "uneven_vignette":
                out = apply_uneven_vignette(out, eff.get("strength", 0.25))
            elif t == "sensor_noise":
                out = apply_sensor_noise(out, eff.get("sigma", 4.0), rng)

    h, w = out.shape[:2]
    xyxy: dict[str, list[int]] = {}
    for k, (x, y, bw, bh) in cur_boxes.items():
        x0 = max(0, min(w - 1, int(round(x))))
        y0 = max(0, min(h - 1, int(round(y))))
        x1 = max(x0 + 1, min(w, int(round(x + bw))))
        y1 = max(y0 + 1, min(h, int(round(y + bh))))
        xyxy[k] = [x0, y0, x1, y1]
    return out, xyxy
