from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

IMG_HEIGHT = 160
IMG_WIDTH = 320


def preprocess_signature(image_path: str) -> np.ndarray:
    """Normalize a signature into a fixed white-on-black canvas."""
    image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise FileNotFoundError(f"Could not read image: {image_path}")

    image = cv2.GaussianBlur(image, (3, 3), 0)
    _, ink = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # Remove very small noise components.
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(ink, 8)
    cleaned = np.zeros_like(ink)
    for label in range(1, num_labels):
        area = stats[label, cv2.CC_STAT_AREA]
        if area >= max(8, int(0.0002 * ink.size)):
            cleaned[labels == label] = 255

    coords = cv2.findNonZero(cleaned)
    if coords is None:
        raise ValueError(f"No signature strokes were detected in: {Path(image_path).name}")

    x, y, w, h = cv2.boundingRect(coords)
    pad = max(6, int(0.08 * max(w, h)))
    x0 = max(0, x - pad)
    y0 = max(0, y - pad)
    x1 = min(cleaned.shape[1], x + w + pad)
    y1 = min(cleaned.shape[0], y + h + pad)
    cropped = cleaned[y0:y1, x0:x1]

    h, w = cropped.shape[:2]
    scale = min((IMG_WIDTH - 20) / w, (IMG_HEIGHT - 20) / h)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    resized = cv2.resize(cropped, (new_w, new_h), interpolation=cv2.INTER_AREA)

    canvas = np.zeros((IMG_HEIGHT, IMG_WIDTH), dtype=np.uint8)
    xoff = (IMG_WIDTH - new_w) // 2
    yoff = (IMG_HEIGHT - new_h) // 2
    canvas[yoff:yoff + new_h, xoff:xoff + new_w] = resized
    return canvas
