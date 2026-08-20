from __future__ import annotations

from typing import Literal

import imagehash
import numpy as np
from PIL import Image

Algo = Literal["phash", "dhash", "whash"]


def perceptual_hash_image(
    image: Image.Image | np.ndarray,
    algo: Algo = "phash",
    hash_size: int = 16,
) -> imagehash.ImageHash:
    if isinstance(image, np.ndarray):
        # OpenCV BGR -> RGB
        if image.ndim == 3 and image.shape[2] == 3:
            image = image[:, :, ::-1]
        image = Image.fromarray(image)
    image = image.convert("RGB")
    if algo == "dhash":
        return imagehash.dhash(image, hash_size=hash_size)
    if algo == "whash":
        return imagehash.whash(image, hash_size=hash_size)
    return imagehash.phash(image, hash_size=hash_size)


def hash_to_hex(h: imagehash.ImageHash) -> str:
    return str(h)


def hex_to_hash(value: str) -> imagehash.ImageHash:
    return imagehash.hex_to_hash(value)


def normalized_hamming(a: imagehash.ImageHash, b: imagehash.ImageHash) -> float:
    """Return distance in [0, 1] (0 identical, 1 maximally different)."""
    bits = a.hash.size
    if bits == 0:
        return 1.0
    return float(a - b) / float(bits)
