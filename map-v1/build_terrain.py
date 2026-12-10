"""Build heightmap + biome/terrain/layer masks for the world from the sketch land mask.
Everything is derived from the sketch coastline plus layered noise; no hand-placed blocks.
usage: build_terrain.py classes.npy outdir [W H]
"""
import sys, os, math
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

cls = np.load(sys.argv[1])
OUT = sys.argv[2]
W = int(sys.argv[3]) if len(sys.argv) > 3 else 5000
H = int(sys.argv[4]) if len(sys.argv) > 4 else 4500
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(20261210)
SC = W / 5000.0  # distance scale so small test runs resemble the full map

SH, SW = cls.shape               # sketch 1024 x 1536
S = W / SW                       # blocks per sketch pixel
SKH = SH * S
PAD = (H - SKH) / 2.0            # ocean padding north/south (blocks)

def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)

def fbm(shape, waves, amps, seed):
    """Sum of smooth value-noise octaves. waves in blocks; returns roughly [-1,1]."""
    r = np.random.default_rng(seed)
    h, w = shape
    out = np.zeros(shape, np.float32)
    tot = 0
    for wl, am in zip(waves, amps):
        gh, gw = int(math.ceil(h / wl)) + 3, int(math.ceil(w / wl)) + 3
        g = r.standard_normal((gh, gw)).astype(np.float32)
        z = ndi.zoom(g, wl, order=3, mode="reflect", grid_mode=True)[: h + 0, : w + 0]
        if z.shape != shape:  # pad if zoom came up short
            z = np.pad(z, ((0, h - z.shape[0]), (0, w - z.shape[1])), mode="edge")
        out += am * z
        tot += am
    out /= tot
    return out / (out.std() * 2.2 + 1e-6)

# ------------------------------------------------------------------ land mask
land_src = (cls != 0).astype(np.float32)
# knock out compass, legend and scale bar that are drawn on the sketch
land_src[:170, :170] = 0
land_src[780:, :380] = 0
land_src[930:, 1220:] = 0
land_src = ndi.binary_opening(land_src > 0, iterations=1).astype(np.float32)

canvas = np.zeros((H, W), np.float32)
big = ndi.zoom(land_src, S, order=1)
oy = int(round(PAD))
hh = min(big.shape[0], H - oy)
canvas[oy:oy + hh, : big.shape[1]] = big[:hh, :W]
del big
canvas = ndi.gaussian_filter(canvas, 4.5)
coast_n = fbm((H, W), [150, 70, 35, 18], [1.0, 0.8, 0.6, 0.4], 11)
land = (canvas + 0.16 * coast_n) > 0.5
# drop specks
lab, n = ndi.label(land)
sizes = ndi.sum(land, lab, range(1, n + 1))
keep = np.zeros(n + 1, bool)
keep[1:] = sizes > 2500
land = keep[lab]
del lab, canvas
# fill small ponds: inland water bodies that are tiny become land
water = ~land
lab, n = ndi.label(water)
bord = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
wsz = ndi.sum(water, lab, range(1, n + 1))
fill = np.zeros(n + 1, bool)
for i in range(1, n + 1):
    if i not in set(bord.tolist()) and wsz[i - 1] < 1500:
        fill[i] = True
land = land | fill[lab]
water = ~land
lab, n = ndi.label(water)
ocean_ids = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
ocean = np.isin(lab, ocean_ids[ocean_ids > 0])
inland_water = water & ~ocean
del lab
print("land share %.3f, inland water share %.4f" % (land.mean(), inland_water.mean()))

d_in = ndi.distance_transform_edt(land).astype(np.float32)           # blocks from coast, inland
d_out = ndi.distance_transform_edt(~land).astype(np.float32)         # blocks from land, in water
d_in_ocean = ndi.distance_transform_edt(~ocean).astype(np.float32)   # not used for rivers
d_shore = ndi.distance_transform_edt(~land)                           # reused for ocean depth
del d_in_ocean

# ------------------------------------------------------------------ biome zones
# (id, cx, cy, rx, ry, priority) in SKETCH pixel coordinates
Z = [
    # main island
    (249, 610, 145, 100, 62, 6),   # frozen peaks
    (251, 590, 125, 38, 28, 7),    # jagged peaks core
    (253, 625, 205, 130, 38, 5),   # snowy slopes
    (250, 560, 238, 85, 32, 4),    # grove
    (30,  720, 215, 70, 45, 4),    # snowy taiga
    (29,  500, 280, 95, 62, 5),    # dark forest (mansion)
    (245, 660, 305, 90, 52, 5),    # pale garden
    (246, 505, 372, 55, 32, 6),    # cherry grove
    (1,   400, 435, 105, 45, 3),   # plains (villages)
    (129, 470, 435, 38, 22, 4),    # sunflower plains
    (1,   365, 335, 42, 30, 4),    # plains around 2nd village
    (247, 335, 535, 105, 48, 4),   # mangrove swamp
    (6,   300, 470, 75, 35, 3),    # swamp
    (6,   560, 565, 70, 28, 4),    # swamp
    (21,  320, 612, 62, 36, 5),    # jungle patch
    (168, 312, 604, 22, 16, 6),    # bamboo jungle
    (27,  700, 385, 70, 42, 3),    # birch forest
    (5,   790, 255, 60, 38, 3),    # taiga
    (252, 700, 455, 48, 28, 4),    # meadow
    (131, 880, 470, 72, 42, 6),    # gravelly mountains
    (3,   870, 648, 68, 55, 6),    # windswept hills
    (38,  1060, 305, 175, 80, 4),  # wooded badlands ring
    (37,  1040, 322, 125, 55, 5),  # badlands core
    (2,   1065, 445, 125, 52, 5),  # desert
    (35,  1155, 505, 58, 36, 5),   # savanna
    # islands
    (21,  170, 650, 120, 108, 4),  # SW jungle island
    (168, 128, 640, 30, 30, 5),
    (140, 150, 235, 42, 23, 6),    # ice spikes
    (12,  140, 235, 112, 66, 4),   # snowy plains (NW island)
    (14,  1290, 110, 98, 52, 7),   # mushroom island
    (38,  1395, 615, 125, 75, 4),  # SE mesa island ring
    (37,  1392, 605, 72, 48, 6),   # SE mesa core
    (2,   1330, 590, 70, 40, 3),
    (29,  1390, 715, 110, 42, 4),
    (38,  990, 860, 150, 78, 4),   # south mesa island
    (37,  990, 850, 85, 48, 6),
    (2,   880, 860, 70, 30, 3),
    (131, 680, 840, 95, 72, 5),    # rocky island
    (3,   660, 800, 40, 30, 6),
]
default_pool = [1, 4, 27, 132, 4, 4]  # chosen by low-freq noise for unassigned land

hs, ws = H // 2, W // 2
yy, xx = np.mgrid[0:hs, 0:ws].astype(np.float32)
bx, by = xx * 2, yy * 2  # blocks
wx = fbm((hs, ws), [900, 420, 180, 80], [1, .8, .5, .3], 21) * 240
wy = fbm((hs, ws), [900, 420, 180, 80], [1, .8, .5, .3], 22) * 240
edge = fbm((hs, ws), [160, 70, 30], [1, .7, .4], 23)
bx2, by2 = bx + wx, by + wy
best = np.zeros((hs, ws), np.float32)
bid = np.zeros((hs, ws), np.uint8)
for (bio, cx, cy, rx, ry, pr) in Z:
    X0 = cx * S
    Y0 = cy * S + PAD
    ang = rng.uniform(0, math.pi)
    ca, sa = math.cos(ang), math.sin(ang)
    ddx, ddy = bx2 - X0, by2 - Y0
    ux, uy = ddx * ca + ddy * sa, -ddx * sa + ddy * ca
    e = np.sqrt((ux / (rx * S)) ** 2 + (uy / (ry * S)) ** 2) + 0.22 * edge
    m = np.clip((1.18 - e) / 0.40, 0, 1) * (1 + 0.05 * pr)
    upd = m > best
    best[upd] = m[upd]
    bid[upd] = bio
    del e, m, upd
# fallback by noise
sel = fbm((hs, ws), [700, 300], [1, .6], 31)
q = np.clip(((sel + 1.2) / 2.4 * len(default_pool)).astype(int), 0, len(default_pool) - 1)
pool = np.array(default_pool, np.uint8)[q]
bid = np.where(best < 0.35, pool, bid).astype(np.uint8)
del best, sel, q, pool, wx, wy, bx2, by2, xx, yy, bx, by, edge
biome_land = np.repeat(np.repeat(bid, 2, 0), 2, 1)[:H, :W]
biome_land = np.pad(biome_land, ((0, H - biome_land.shape[0]), (0, W - biome_land.shape[1])), mode='edge')
del bid

# ------------------------------------------------------------------ height targets per biome
# id: (target height, roughness, kind) kind: 0 normal, 1 ridged mountain, 2 terraced, 3 dunes
HT = {
    1: (66, 3, 0), 129: (66, 3, 0), 4: (72, 7, 0), 27: (72, 7, 0), 132: (70, 5, 0), 29: (74, 8, 0),
    5: (76, 10, 0), 30: (80, 11, 0), 12: (67, 3, 0), 140: (70, 5, 0), 6: (62.8, 1.2, 0), 247: (62.6, 1.0, 0),
    21: (76, 12, 0), 168: (78, 12, 0), 2: (69, 4, 3), 37: (86, 12, 2), 38: (92, 13, 2), 35: (69, 5, 0),
    14: (68, 6, 0), 3: (108, 35, 1), 131: (114, 40, 1), 254: (150, 45, 1), 253: (125, 38, 1), 250: (96, 16, 0),
    249: (178, 52, 1), 251: (208, 40, 1), 252: (80, 7, 0), 246: (92, 10, 0), 245: (75, 7, 0),
}
ids = sorted(HT)
# blurred one-hot at 1/5 res
f = 5
h5, w5 = H // f, W // f
bio5 = biome_land[::f, ::f][:h5, :w5]
land5 = land[::f, ::f][:h5, :w5].astype(np.float32)
num_T = np.zeros((h5, w5), np.float32)
num_R = np.zeros((h5, w5), np.float32)
num_K = np.zeros((h5, w5), np.float32)
den = np.zeros((h5, w5), np.float32)
for k in ids:
    wgt = ndi.gaussian_filter(((bio5 == k) & (land5 > 0)).astype(np.float32), 7)
    T, R, kind = HT[k]
    num_T += wgt * T
    num_R += wgt * R
    num_K += wgt * (1.0 if kind == 1 else 0.0)
    den += wgt
den = np.maximum(den, 1e-4)
def up(a):
    z = ndi.zoom(a, f, order=3)[:H, :W]
    if z.shape != (H, W):
        z = np.pad(z, ((0, H - z.shape[0]), (0, W - z.shape[1])), mode="edge")
    return z.astype(np.float32)
Tt = up(num_T / den)
Rr = up(num_R / den)
Kk = np.clip(up(num_K / den), 0, 1)
terr_k = np.zeros((h5, w5), np.float32)
for k in ids:
    if HT[k][2] == 2:
        terr_k += ndi.gaussian_filter(((bio5 == k) & (land5 > 0)).astype(np.float32), 5)
Tk = np.clip(up(terr_k), 0, 1)
dun_k = np.zeros((h5, w5), np.float32)
for k in ids:
    if HT[k][2] == 3:
        dun_k += ndi.gaussian_filter(((bio5 == k) & (land5 > 0)).astype(np.float32), 5)
Dk = np.clip(up(dun_k), 0, 1)

n1 = fbm((H, W), [800, 400, 200, 100, 50, 25, 12], [1, .95, .8, .5, .22, .08, .03], 41)
ridged = 1 - np.abs(fbm((H, W), [700, 350, 180, 90, 45], [1, .8, .6, .4, .25], 42))
ridged = (ridged ** 2 * 2 - 0.7)
ramp = smooth(d_in / ((90 + 160 * Kk) * SC))
ramp2 = smooth(d_in / (35 * SC))
hl = 62.8 + ramp * (Tt - 62.8)
prof = (1 - Kk) * n1 + Kk * (0.6 * ridged + 0.5 * n1)
hl += ramp2 * Rr * prof
# terraced mesa
st = np.floor((hl - 62) / 5.0)
frac = (hl - 62) / 5.0 - st
terraced = 62 + 5.0 * (st + smooth((frac - 0.55) / 0.35))
hl = hl * (1 - Tk) + terraced * Tk
# dunes
dn = np.abs(fbm((H, W), [70, 35], [1, .5], 43))
hl += Dk * ramp2 * 4.0 * (dn - 0.5)
# natural lower bound on land: keep above water except in swamps / lakes
hl = np.maximum(hl, 62.9 - (Tt < 64) * 1.2 * np.abs(n1))
hl = np.minimum(hl, 250)

# ocean + rivers
depth = smooth(d_shore.astype(np.float32) / (300 * SC))
floor_o = 60.0 - 4.0 - 26.0 * depth + 2.6 * fbm((H, W), [300, 120, 50], [1, .6, .3], 51) * (0.4 + depth)
floor_o = np.maximum(floor_o, 28)
# rivers/lakes: shallow channel
dw = ndi.distance_transform_edt(inland_water).astype(np.float32)
floor_r = 60.5 - np.minimum(dw, 6) * 0.6
floor_r = np.where(ocean, floor_o, floor_r)
height = np.where(land, hl, floor_r)
# smooth the shoreline slightly so land does not cliff into water
height = np.where(~land, np.minimum(height, 61.0), height)
height = ndi.gaussian_filter(height, 0.8)
del n1, ridged, dn, depth
np.save(os.path.join(OUT, "height.npy"), height.astype(np.float32))
h16 = np.clip(height / 255.0 * 65535, 0, 65535).astype(np.uint16)
Image.fromarray(h16).save(os.path.join(OUT, "height16.png"))

# ------------------------------------------------------------------ biome map (ocean, beach, river)
biome = biome_land.copy()
halo_n = fbm((H, W), [500, 220, 90], [1, .7, .4], 81)
ocean_b = np.where(d_shore < (260 + 90 * halo_n) * SC, 0, 24).astype(np.uint8)
# frozen ocean near ice biome
ice_d = ndi.distance_transform_edt(~(np.isin(biome_land, [12, 140]) & land))
ocean_b = np.where(ice_d < (200 + 120 * halo_n) * SC, np.where(d_shore < (260 + 90 * halo_n) * SC, 10, 50), ocean_b).astype(np.uint8)
# warm ocean near SE/S desert-mesa islands
warm_d = ndi.distance_transform_edt(~(np.isin(biome_land, [37, 38, 2, 35, 21, 168]) & land))
ocean_b = np.where((warm_d < (220 + 160 * halo_n) * SC) & (ice_d >= (200 + 120 * halo_n) * SC), np.where(d_shore < (260 + 90 * halo_n) * SC, 44, 48), ocean_b).astype(np.uint8)
biome = np.where(ocean, ocean_b, np.where(inland_water, 7, biome))
beach = land & (d_in < 11 * SC) & (height < 66.5) & ~np.isin(biome_land, [6, 247, 14, 3, 131, 12, 140, 21, 168])
biome = np.where(beach, 16, biome).astype(np.uint8)
Image.fromarray(biome).save(os.path.join(OUT, "biome.png"))

# ------------------------------------------------------------------ terrain map (WorldPainter terrain indices)
GRASS, SAND, REDSAND, DESERT, MESA, STONE, ROCK, GRAVEL, CLAY, BEACH, SNOWT, PODZOL, COARSE, MYC, STONEMIX = 0, 5, 6, 7, 9, 28, 29, 34, 35, 36, 40, 4, 3, 44, 75
terr = np.full((H, W), GRASS, np.uint8)
def setb(ids_, t):
    terr[np.isin(biome_land, ids_) & land] = t
setb([2], DESERT)
setb([37, 38], MESA)
setb([3, 131], STONEMIX)
setb([254, 249, 251], STONEMIX)
setb([253, 12, 30, 140], GRASS)
setb([14], MYC)
setb([5], PODZOL)
setb([30], PODZOL)
setb([29], PODZOL)
patch = fbm((H, W), [60, 30], [1, .6], 61)
terr[(np.isin(biome_land, [5, 29, 21, 168])) & land & (patch > 0.45)] = COARSE
terr[(np.isin(biome_land, [21, 168])) & land & (patch < -0.55)] = PODZOL
# high altitude rock / snow regardless of biome
terr[land & (height > 115) & (terr == GRASS)] = ROCK
terr[land & (height > 150)] = STONEMIX
terr[land & (height > 175) & np.isin(biome_land, [249, 251, 253])] = SNOWT
# rock on steep slopes
gy, gx = np.gradient(height)
slope = np.hypot(gx, gy)
terr[land & (slope > 1.1) & (height > 80)] = np.where(biome_land[land & (slope > 1.1) & (height > 80)] == 37, MESA, ROCK)
# beaches near coast on land
terr[land & (d_in < 11 * SC) & (height < 66.5) & ~np.isin(biome_land, [37, 38])] = BEACH
terr[beach & np.isin(biome_land, [37, 38, 2, 35])] = SAND
# swamp mud / clay patches near water
terr[land & np.isin(biome_land, [6, 247]) & (patch > 0.2)] = CLAY
# underwater: sand shallow, gravel + clay patches deeper
shallow = ~land & (height > 52)
terr[~land] = GRAVEL
terr[shallow] = BEACH
terr[~land & (patch > 0.55) & (height < 58)] = CLAY
terr[~land & (patch < -0.6)] = SAND
Image.fromarray(terr).save(os.path.join(OUT, "terrain.png"))

# ------------------------------------------------------------------ layer masks (values = intensity 0..15)
tree = np.zeros((H, W), np.uint8)
pines = np.zeros((H, W), np.uint8)
jung = np.zeros((H, W), np.uint8)
swamp = np.zeros((H, W), np.uint8)
frost = np.zeros((H, W), np.uint8)
tn = fbm((H, W), [90, 40], [1, .7], 71)  # patchy density
def dens(base, var):
    return np.clip(base + var * tn, 0, 15).astype(np.uint8)
L = land & (d_in > 3)
for ids_, base, var, arr in [
    ([4, 27, 132], 8, 5, tree), ([29], 13, 3, tree), ([1, 129], 1, 3, tree), ([250, 246, 252, 245], 4, 4, tree),
    ([35], 2, 3, tree), ([5], 9, 4, pines), ([30], 9, 4, pines), ([21, 168], 12, 3, jung),
    ([6], 7, 3, swamp), ([247], 9, 3, swamp), ([3, 131, 254], 2, 3, pines),
]:
    m = np.isin(biome_land, ids_) & L
    arr[m] = dens(base, var)[m]
tree[(biome_land == 12) & L] = 0
frost[(np.isin(biome_land, [12, 140, 30, 253, 249, 251]) & land)] = 1
frost[(height > 180) & land] = 1
frost[(height > 150) & land & np.isin(biome_land, [3, 131, 254])] = 1
for name, arr in [("tree", tree), ("pines", pines), ("jungle", jung), ("swamp", swamp), ("frost", frost)]:
    Image.fromarray(arr).save(os.path.join(OUT, name + ".png"))
land_mask = (land.astype(np.uint8) * 255)
Image.fromarray(land_mask).save(os.path.join(OUT, "land.png"))

# ------------------------------------------------------------------ preview (hillshade + biome colours)
COL = {
    0: (30, 70, 140), 24: (18, 45, 100), 10: (150, 190, 215), 50: (110, 150, 190), 44: (40, 140, 175), 48: (25, 100, 145), 7: (45, 100, 170), 16: (225, 210, 150),
    1: (125, 190, 85), 129: (130, 195, 70), 4: (60, 135, 55), 27: (95, 150, 70), 132: (110, 170, 80), 29: (35, 85, 40), 5: (50, 105, 75), 30: (120, 165, 150),
    12: (225, 235, 240), 140: (170, 210, 235), 6: (75, 100, 60), 247: (70, 105, 50), 21: (30, 120, 40), 168: (60, 150, 40), 2: (230, 210, 140), 37: (185, 95, 50),
    38: (160, 105, 60), 35: (180, 170, 80), 14: (150, 120, 130), 3: (120, 125, 120), 131: (140, 140, 135), 254: (165, 165, 165), 253: (235, 240, 245), 250: (150, 175, 150),
    249: (245, 248, 252), 251: (230, 235, 240), 252: (150, 190, 100), 246: (230, 150, 190), 245: (195, 200, 200),
}
lut = np.zeros((256, 3), np.float32)
for k, v in COL.items():
    lut[k] = v
ps = 3
img = lut[biome[::ps, ::ps]]
hsm = ndi.gaussian_filter(height, 1.2)[::ps, ::ps]
gy, gx = np.gradient(hsm * 1.0)
shade = np.clip(0.75 + (gx * -0.6 + gy * -0.8) * 0.9, 0.35, 1.35)
shade = np.where(hsm < 62, 0.9 + (hsm - 40) * 0.004, shade)
img = np.clip(img * shade[..., None], 0, 255).astype(np.uint8)
Image.fromarray(img).save(os.path.join(OUT, "preview.png"))
print("done", img.shape, "height range", float(height.min()), float(height.max()))
