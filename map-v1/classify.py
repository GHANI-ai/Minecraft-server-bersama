"""Turn the sketch into a class map (one integer per pixel). Only reads the picture."""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

SRC = sys.argv[1]
OUT = sys.argv[2]

im = Image.open(SRC).convert("RGB")
a = np.asarray(im).astype(np.float32)
r, g, b = a[..., 0], a[..., 1], a[..., 2]
mx = a.max(-1)
mn = a.min(-1)
sat = (mx - mn) / np.maximum(mx, 1)
bright = a.mean(-1)

# class ids
WATER, SAND, GRASS, FOREST, DARKFOREST, SNOW, PALE, MESA, MOUNT, MUSH, SWAMP, DESERT = range(12)
cls = np.full(r.shape, GRASS, np.uint8)

water = (b > r + 25) & (b > g + 5)
snow = (bright > 195) & (sat < 0.18)
pale = (bright > 140) & (bright <= 195) & (sat < 0.14)
gray = (bright > 70) & (bright <= 140) & (sat < 0.14)
sand = (r > 170) & (g > 150) & (b < 160) & (r - b > 35) & (g > 0.8 * r)
mesa = (r > g + 28) & (g > b + 5) & (r > 120)
red = (r > g + 60) & (r > b + 40)  # mushroom caps
green = (g >= r) & (g >= b) & ~water
dark = green & (bright < 80)

cls[green] = FOREST
cls[dark] = DARKFOREST
cls[gray] = MOUNT
cls[pale] = PALE
cls[snow] = SNOW
cls[sand] = SAND
cls[mesa] = MESA
cls[red] = MUSH
cls[water] = WATER

# clean up speckle: majority filter inside land, keep water mask crisp
def majority(c, size=5):
    n = 12
    counts = np.stack([ndi.uniform_filter((c == k).astype(np.float32), size) for k in range(n)])
    return counts.argmax(0).astype(np.uint8)

land_cls = majority(cls, 7)
water_m = ndi.binary_closing(cls == WATER, iterations=1)
water_m = ndi.binary_opening(water_m, iterations=1)
out = land_cls.copy()
out[water_m] = WATER
# water that survived majority but tiny specks inside land -> keep as water only if component is big enough
lab, n = ndi.label(out == WATER)
sizes = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
for i, s in enumerate(sizes, 1):
    if s < 25:
        out[lab == i] = GRASS
np.save(OUT, out)

pal = np.array([
    [20, 60, 140],    # water
    [230, 210, 150],  # sand
    [120, 190, 80],   # grass
    [40, 120, 40],    # forest
    [20, 70, 30],     # dark forest
    [250, 250, 250],  # snow
    [200, 200, 205],  # pale
    [190, 100, 50],   # mesa
    [130, 130, 130],  # mount
    [200, 40, 60],    # mushroom
    [60, 90, 50],     # swamp
    [235, 215, 140],  # desert
], np.uint8)
Image.fromarray(pal[out]).save(OUT.replace(".npy", "_classes.png"))
vals, cnt = np.unique(out, return_counts=True)
print(dict(zip(vals.tolist(), (cnt / out.size).round(3).tolist())))
