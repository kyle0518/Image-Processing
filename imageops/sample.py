"""Procedural input shared by the public gallery and the CLI."""

import numpy as np


def chart():
    """A color ramp, sharp boundaries, thin lines and a variable-frequency sweep."""
    y, x = np.indices((432, 720))
    ramp = x / 719
    level = 0.5 + 0.5 * np.cos(2 * np.pi * (ramp[..., None] + [0, .34, .67]))
    image = np.rint(60 + 148 * level * (.55 + y[..., None] / 864)).astype(np.uint8)
    radius = np.hypot(x - 205, y - 210)
    disk = radius < 144
    rings = ((radius // 16) % 2 == 0) & disk
    image[disk] = (28, 169, 245)
    image[rings] = (36, 116, 229)
    image[radius < 68] = (231, 244, 252)
    tile = (x >= 398) & (x < 646) & (y >= 85) & (y < 324)
    sweep = np.rint(128 + 65 * np.cos((x - 398) ** 2 / 160))
    image[tile] = sweep[tile, None].astype(np.uint8)
    image[355:394, 74:646] = np.linspace(45, 205, 572, dtype=np.uint8)[None, :, None]
    return image
