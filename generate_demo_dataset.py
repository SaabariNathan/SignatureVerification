"""Generate clearly labeled demo signatures for UI testing only.
These are not real signatures and must not be used to claim model accuracy.
"""
from __future__ import annotations

from pathlib import Path
import cv2
import numpy as np

BASE = Path(__file__).resolve().parent
OUT = BASE / "demo_images"
OUT.mkdir(exist_ok=True)


def make(name: str, seed: int):
    rng = np.random.default_rng(seed)
    image = np.full((220, 520), 255, dtype=np.uint8)
    x = 30
    y = 120 + int(rng.integers(-8, 8))
    pts = []
    for i in range(14):
        xx = x + i * 34
        yy = y + int(45 * np.sin(i / 1.8)) + int(rng.integers(-5, 6))
        pts.append((xx, yy))
    pts = np.array(pts, dtype=np.int32)
    cv2.polylines(image, [pts], False, 0, 5)
    cv2.imwrite(str(OUT / name), image)

for person, seed in (("person1", 1), ("person2", 7), ("person3", 19)):
    for n in range(1, 4):
        make(f"{person}_{n}.png", seed + n)
print(f"Demo images written to {OUT}")
