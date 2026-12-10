import sys, json, struct, zlib, collections, math, numpy as np
import amulet_nbt as nbt
root = '/tmp/claude-0/s/947826750075/scratchpad/mcserver/srv_full/world/dimensions/minecraft/overworld/region/'
cache = {}
def region(rx, rz):
    k = (rx, rz)
    if k not in cache: cache[k] = open(root + f'r.{rx}.{rz}.mca', 'rb').read()
    return cache[k]
def chunk(cx, cz):
    d = region(cx >> 5, cz >> 5); i = (cx & 31) + (cz & 31) * 32
    off = struct.unpack('>I', b'\x00' + d[i*4:i*4+3])[0]
    if not off: return None
    pos = off * 4096; ln = struct.unpack('>I', d[pos:pos+4])[0]; comp = d[pos+4]
    body = zlib.decompress(d[pos+5:pos+4+ln]) if comp == 2 else d[pos+5:pos+4+ln]
    return nbt.load(body, compressed=False).compound
def count(c, want):
    cnt = collections.Counter()
    for s in c.get('sections', []):
        bs = s.get('block_states')
        if bs is None: continue
        pal = [str(p['Name']).replace('minecraft:', '') for p in bs['palette']]
        if not any(p in want for p in pal): continue
        if len(pal) == 1: cnt[pal[0]] += 4096; continue
        bits = max(4, math.ceil(math.log2(len(pal)))); per = 64 // bits
        arr = np.array(bs['data'].py_data if hasattr(bs['data'], 'py_data') else bs['data'], dtype=np.int64).astype(np.uint64)
        idx = np.zeros(4096, np.int64)
        for k in range(per):
            vals = ((arr >> np.uint64(k * bits)) & np.uint64((1 << bits) - 1)).astype(np.int64)
            p_ = np.arange(len(vals)) * per + k; m = p_ < 4096; idx[p_[m]] = vals[m]
        for pi, n in zip(*np.unique(idx, return_counts=True)): cnt[pal[pi]] += int(n)
    return cnt
sites = json.load(open('sites.json'))
checks = {'monument': (['prismarine_bricks', 'prismarine', 'dark_prismarine', 'sea_lantern', 'gold_block', 'wet_sponge'], 5),
          'stronghold': (['stone_bricks', 'mossy_stone_bricks', 'end_portal_frame', 'spawner', 'chest', 'iron_bars'], 9)}
for i in range(1, 8): checks['ship%d' % i] = (['spruce_planks', 'oak_planks', 'dark_oak_planks', 'spruce_log', 'oak_log', 'dark_oak_log', 'chest', 'barrel', 'oak_fence'], 3)
for k, (want, r) in checks.items():
    x, z = sites[k]['x'], sites[k]['z']
    if k == 'stronghold': x, z = 2560, 2400
    cx, cz = x >> 4, z >> 4; tot = collections.Counter()
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            c = chunk(cx + dx, cz + dz)
            if c is not None and str(c.get('Status')) == 'minecraft:full': tot += count(c, want)
    print('%-10s' % k, {a: tot[a] for a in want if tot[a]})
