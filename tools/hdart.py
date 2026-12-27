"""What the engine's hd.c dumps and how it names art: the same keys, in numpy."""
import glob, struct
import numpy as np

U = np.uint64
SEED, M1, M2 = U(0x9E3779B97F4A7C15), U(0xFF51AFD7ED558CCD), U(0xC4CEB9FE1A85EC53)
np.seterr(over="ignore")


def mix(a, b):
    a = (np.asarray(a, U) ^ (np.asarray(b, U) * SEED)) * M2
    return a ^ (a >> U(29))


def tile_hashes(px):
    """px: n x 8 x 8 texels -> n x 4 (as drawn: hflip | vflip << 1); 0 for a blank tile"""
    out = np.zeros((len(px), 4), U)
    blank = ~px.reshape(len(px), -1).any(1)
    for how in range(4):
        t = px[:, ::-1] if how & 2 else px
        t = t[:, :, ::-1] if how & 1 else t
        rows = np.ascontiguousarray(t).reshape(-1, 8).view("<u8").reshape(-1, 8)
        h = np.full(len(px), SEED, U)
        for y in range(8):
            h = (h ^ rows[:, y]) * M1
            h ^= h >> U(32)
        out[:, how] = h | U(1)
    out[blank] = 0
    return out


class Layer:
    """a whole tile map as dumped: its picture, and each cell's keys"""

    def __init__(self, path):
        d = open(path, "rb").read()
        magic, w, h, count, bpp, wrap = struct.unpack_from("<6I", d)
        assert magic == 0x314C4448
        at = 24
        self.words = np.frombuffer(d, "<u4", w * h, at).reshape(h, w); at += w * h * 4
        self.px = np.frombuffer(d, np.uint8, count * 64, at).reshape(-1, 8, 8); at += count * 64
        self.pal = np.frombuffer(d, "<u4", 256, at)
        self.w, self.h, self.bpp = w, h, bpp

    def cells(self):
        e = self.words
        tile, pal, flip = e & 0xFFFF, (e >> 16) & 7, (e >> 20) & 3
        ok = tile < len(self.px)
        h = tile_hashes(self.px)[np.where(ok, tile, 0), flip]
        h = np.where(ok, h, U(0))
        own = np.where(h != 0, mix(h, pal.astype(U) + U(1 + self.bpp * 16)), U(0))
        ctx = np.full(own.shape, SEED, U)
        for j in (-1, 0, 1):
            for i in (-1, 0, 1):
                ctx = mix(ctx, np.roll(own, (-j, -i), (0, 1)))
        return own, np.where(own != 0, ctx | U(1), U(0)), np.where(own != 0, mix(own, U(0x51)) | U(1), U(0)), pal

    def indices(self):
        """the whole map's texels (0 see-through) and each one's palette"""
        e = self.words
        tile, flip = np.minimum(e & 0xFFFF, len(self.px) - 1), (e >> 20) & 3
        t = self.px[tile].copy()
        hf, vf = (flip & 1) != 0, (flip & 2) != 0
        t[hf] = t[hf][:, :, ::-1]
        t[vf] = t[vf][:, ::-1]
        return t.transpose(0, 2, 1, 3).reshape(self.h * 8, self.w * 8), np.repeat(np.repeat((e >> 16) & 7, 8, 0), 8, 1)

    def palettes(self):
        """8 x 16 colours, 0xRRGGBB"""
        n = 4 if self.bpp == 2 else 16
        p = np.zeros((8, 16), np.uint32)
        p[:, :n] = (self.pal[: 8 * n] & 0xFFFFFF).reshape(8, n)
        return p

    def rgba(self):
        c, p = self.indices()
        v = self.palettes()[p, c]
        return np.dstack([(v >> 16) & 255, (v >> 8) & 255, v & 255, np.where(c, 255, 0)]).astype(np.uint8)


class Figure:
    """one figure's sprites as dumped"""

    def __init__(self, path):
        d = open(path, "rb").read()
        magic, n, self.owner = struct.unpack_from("<3I", d)
        assert magic == 0x31534448
        at, self.blocks = 12, []
        for _ in range(n):
            x, y, w, h, flip, pal = struct.unpack_from("<6i", d, at); at += 24
            c = np.frombuffer(d, "<u4", 16, at); at += 64
            px = np.frombuffer(d, np.uint8, w * h * 64, at).reshape(h * w, 8, 8); at += w * h * 64
            self.blocks.append((x, y, w, h, flip, pal, c, px))
        self.x0 = min(b[0] for b in self.blocks); self.y0 = min(b[1] for b in self.blocks)
        self.x1 = max(b[0] + b[2] * 8 for b in self.blocks); self.y1 = max(b[1] + b[3] * 8 for b in self.blocks)

    def rgba(self):
        out = np.zeros((self.y1 - self.y0, self.x1 - self.x0, 4), np.uint8)
        for x, y, w, h, flip, pal, c, px in reversed(self.blocks):      # the first of the list is in front
            t = px.reshape(h, w, 8, 8).transpose(0, 2, 1, 3).reshape(h * 8, w * 8)
            t = turned(t, flip, w, h)
            v = c[t]
            a = np.dstack([(v >> 16) & 255, (v >> 8) & 255, v & 255, np.where(t, 255, 0)]).astype(np.uint8)
            at = out[y - self.y0 : y - self.y0 + h * 8, x - self.x0 : x - self.x0 + w * 8]
            at[t != 0] = a[t != 0]
        return out


def turned(t, flip, w, h, s=8):
    """a block's texels flipped as the console does (one twice as high as wide keeps its halves' places)"""
    if flip & 1:
        t = t[:, ::-1]
    if flip & 2:
        t = np.concatenate([t[: w * s][::-1], t[w * s :][::-1]]) if h == 2 * w else t[::-1]
    return t


def block_keys(w, h, px):
    k = mix(SEED ^ U(0x5B71), U(w << 8 | h))
    hs = tile_hashes(px)[:, 0]
    if not hs.any():
        return None
    for v in hs:
        k = mix(k, v)
    return [int(mix(k, U(i + 1)) | U(1)) for i in range(w * h)]


def layers(folder):
    return [Layer(p) for p in sorted(glob.glob(folder + "/L*.bin"))]


def figures(folder):
    return [Figure(p) for p in sorted(glob.glob(folder + "/S*.bin"))]
