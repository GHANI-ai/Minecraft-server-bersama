"""Set every chunk's Status to minecraft:surface so the Minecraft server runs carvers + features itself."""
import sys, os, struct, zlib, glob
import amulet_nbt as nbt
src = sys.argv[1]; status = sys.argv[2] if len(sys.argv) > 2 else 'minecraft:surface'
def work(path):
    total = 0
    data = bytearray(open(path, 'rb').read())
    out = bytearray(8192)
    sectors = []  # (index, payload)
    for i in range(1024):
        off = struct.unpack('>I', b'\x00' + data[i*4:i*4+3])[0]; cnt = data[i*4+3]
        if off == 0 or cnt == 0: continue
        pos = off * 4096
        length = struct.unpack('>I', data[pos:pos+4])[0]; comp = data[pos+4]
        raw = bytes(data[pos+5:pos+4+length])
        body = zlib.decompress(raw) if comp == 2 else raw
        tag = nbt.load(body, compressed=False, little_endian=False, string_encoding=nbt.utf8_escape_encoding) if False else nbt.load(body, compressed=False)
        root = tag.compound
        root['Status'] = nbt.StringTag(status)
        # structure starts are decided at an earlier stage that we skip; drop anything stale
        for k in ('isLightOn',):
            if k in root: root[k] = nbt.ByteTag(0)
        newbody = nbt.NamedTag(root).save_to(compressed=False)
        z = zlib.compress(newbody)
        sectors.append((i, struct.pack('>IB', len(z) + 1, 2) + z))
        total += 1
    cur = 2
    ts = data[4096:8192]
    for i, payload in sectors:
        n = (len(payload) + 4095) // 4096
        out[i*4:i*4+4] = struct.pack('>I', (cur << 8) | n)
        out[4096 + i*4:4096 + i*4+4] = ts[i*4:i*4+4]
        out += payload + b'\x00' * (n * 4096 - len(payload))
        cur += n
    open(path, 'wb').write(out)
    return total


if __name__ == '__main__':
    from multiprocessing import Pool
    paths = sorted(glob.glob(os.path.join(src, 'region', 'r.*.mca')))
    with Pool(4) as p: n = sum(p.map(work, paths))
    print('patched chunks', n)
