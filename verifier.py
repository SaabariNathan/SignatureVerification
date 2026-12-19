from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from database import list_user_signatures, list_users


@dataclass
class VerificationResult:
    matched: bool
    user_name: str | None
    score: float
    references_checked: int
    best_reference: str | None = None
    best_candidate_name: str | None = None


# This threshold is intentionally conservative for a college demo. It can be tuned
# using a validation set containing genuine and forged examples.
MATCH_THRESHOLD = 0.68


def _load_shape(path: str) -> np.ndarray:
    from preprocessing import preprocess_signature
    return preprocess_signature(path)


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    a = a.astype(np.float32)
    b = b.astype(np.float32)
    a = (a - a.mean()) / (a.std() + 1e-6)
    b = (b - b.mean()) / (b.std() + 1e-6)
    return float(np.mean(a * b))


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    aa = a > 80
    bb = b > 80
    inter = np.logical_and(aa, bb).sum()
    union = np.logical_or(aa, bb).sum()
    return float(inter / union) if union else 0.0


def _chamfer_similarity(a: np.ndarray, b: np.ndarray) -> float:
    aa = (a > 40).astype(np.uint8)
    bb = (b > 40).astype(np.uint8)
    if aa.sum() == 0 or bb.sum() == 0:
        return 0.0
    da = cv2.distanceTransform((1 - aa), cv2.DIST_L2, 3)
    db = cv2.distanceTransform((1 - bb), cv2.DIST_L2, 3)
    d1 = float(da[bb.astype(bool)].mean())
    d2 = float(db[aa.astype(bool)].mean())
    # 0 distance is perfect; decay smoothly toward 0.
    return float(np.exp(-(d1 + d2) / 7.0))


def _projection_similarity(a: np.ndarray, b: np.ndarray) -> float:
    ar = (a > 40).astype(np.float32)
    br = (b > 40).astype(np.float32)
    pa = np.concatenate([ar.mean(axis=1), ar.mean(axis=0)])
    pb = np.concatenate([br.mean(axis=1), br.mean(axis=0)])
    return max(0.0, min(1.0, (_corr(pa, pb) + 1.0) / 2.0))


def signature_similarity(path_a: str, path_b: str) -> float:
    """Return a 0..1 shape similarity using multiple image features."""
    a = _load_shape(path_a)
    b = _load_shape(path_b)
    corr = max(0.0, min(1.0, (_corr(a, b) + 1.0) / 2.0))
    iou = _iou(a, b)
    chamfer = _chamfer_similarity(a, b)
    proj = _projection_similarity(a, b)

    # Shape-heavy fusion. Pixel correlation alone is not sufficient for signatures.
    score = 0.30 * corr + 0.25 * iou + 0.30 * chamfer + 0.15 * proj
    return float(max(0.0, min(1.0, score)))


def verify_against_database(image_path: str, threshold: float = MATCH_THRESHOLD) -> VerificationResult:
    users = list_users()
    best_score = 0.0
    best_user = None
    best_reference = None
    checked = 0

    for user in users:
        for reference in list_user_signatures(int(user["id"])):
            if not Path(reference).exists():
                continue
            checked += 1
            try:
                score = signature_similarity(image_path, reference)
            except Exception:
                continue
            if score > best_score:
                best_score = score
                best_user = str(user["username"])
                best_reference = reference

    matched = best_user is not None and best_score >= threshold
    return VerificationResult(
        matched=matched,
        user_name=best_user if matched else None,
        score=best_score,
        references_checked=checked,
        best_reference=best_reference,
        # Keep the strongest candidate even when it is below the verification threshold.
        best_candidate_name=best_user,
    )
