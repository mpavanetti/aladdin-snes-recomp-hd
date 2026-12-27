"""bake.py plan JOB DUMP... | pack JOB OUT.pak: the dumped art -> pictures to upscale -> the engine's pack (hd.c).

A cell is found by its key alone (made with the first, brightest palette it was seen in), or by its key and the pack's
palette nearest to the one it is drawn in, where another palette's colours are far enough to need art of its own."""
import os, pickle, sys, time
import multiprocessing
Pool = multiprocessing.get_context("fork").Pool
from hdart import *
from PIL import Image, ImageFilter

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "art", "")
S, CELL, SIDE = 8, 66, 4096
ROW = SIDE // CELL
BG = (112, 120, 112)
CH, MARGIN = 16, 2          # a chunk's cells a side, and those round it for the upscaler to see
FAR, MOST = 28, 10          # colours this far apart are art of their own; at most so many of a cell
M64 = (1 << 64) - 1


def mix1(a, b):
    a = ((a ^ (b * 0x9E3779B97F4A7C15 & M64)) * 0xC4CEB9FE1A85EC53) & M64
    return a ^ (a >> 29)


def top(p):
    p = np.asarray(p[1:], np.int64)
    return max(int((p >> 16 & 255).max()), int((p >> 8 & 255).max()), int((p & 255).max()), 1)


def used_of(t):
    """the colours a cell's texels use, a bit each"""
    u = 0
    for c in np.unique(t):
        u |= 1 << int(c)
    return u & ~1


# ---- one play's dump: its pictures, each with the cells it could give
def gather(folder):
    out, seen = [], set()
    ls = layers(folder)
    ls.sort(key=lambda l: (-l.w * l.h, -top(l.pal & 0xFFFFFF)))
    for l in ls:
        own, ctx, one, pal = l.cells()
        pals = [tuple(int(v) for v in p) for p in l.palettes()]
        tops = [top(p) for p in pals]
        hp = np.array([(hash(p) & M64) if t >= 64 else 0 for p, t in zip(pals, tops)], U)[pal]
        both = np.where((own != 0) & (hp != 0), mix(ctx, hp) | U(1), U(0))
        vals = [v for v in np.unique(both).tolist() if v and v not in seen]
        if not vals:
            continue
        seen.update(vals)
        new = np.isin(both, np.array(vals, U))
        # each value once
        flat = np.where(new.ravel())[0]
        _, first = np.unique(both.ravel()[flat], return_index=True)
        new = np.zeros(new.size, bool); new[flat[first]] = True; new = new.reshape(both.shape)
        idx, _ = l.indices()
        rgba = np.pad(l.rgba(), ((MARGIN * 8,) * 2, (MARGIN * 8,) * 2, (0, 0)), "wrap")
        for y0 in range(0, l.h, CH):
            for x0 in range(0, l.w, CH):
                b = new[y0:y0 + CH, x0:x0 + CH]
                if not b.any():
                    continue
                cells = []
                for y, x in zip(*np.nonzero(b)):
                    yy, xx = y0 + int(y), x0 + int(x)
                    cells.append((int(ctx[yy, xx]), int(one[yy, xx]), pals[pal[yy, xx]], used_of(idx[yy * 8:yy * 8 + 8, xx * 8:xx * 8 + 8]), int(x) + MARGIN, int(y) + MARGIN))
                h, w = b.shape
                out.append(("L", rgba[y0 * 8:(y0 + h + 2 * MARGIN) * 8, x0 * 8:(x0 + w + 2 * MARGIN) * 8].copy(), cells))
    fs = figures(folder)
    fs.sort(key=lambda f: (-max(top(b[6]) for b in f.blocks), -len(f.blocks)))
    for f in fs:
        blocks, under, whole = [], [], f.rgba()
        for x, y, w, h, flip, pal, c, px in f.blocks:
            ks = block_keys(w, h, px)
            p = tuple(int(v) & 0xFFFFFF for v in c); p = (0,) + p[1:]
            if not ks or top(p) < 64 or (ks[0], p) in seen:
                continue
            t = px.reshape(h, w, 8, 8).transpose(0, 2, 1, 3).reshape(h * 8, w * 8)
            # another piece in front of it: the picture shows that one's art there, so another figure's is better
            v = c[turned(t, flip, w, h)]; m = turned(t, flip, w, h) != 0
            at = whole[y - f.y0:y - f.y0 + h * 8, x - f.x0:x - f.x0 + w * 8].astype(np.uint32)
            hid = int((m & ((at[..., 0] << 16 | at[..., 1] << 8 | at[..., 2]) != (v & 0xFFFFFF))).sum()) > 3
            if hid and (ks[0], p, 1) in seen:
                continue
            seen.add((ks[0], p, 1) if hid else (ks[0], p))
            (under if hid else blocks).append((ks, p, used_of(t), x - f.x0, y - f.y0, w, h, flip, np.packbits(t != 0).tobytes()))
        if blocks:
            out.append(("S", whole, blocks))
        if under:
            out.append(("U", whole, under))
    return folder, out


class Plan:
    def __init__(self):
        self.pics, self.keys, self.of, self.pals, self.palid, self.norm = [], {}, {}, [], {}, []
        self.cells, self.group = 0, []      # each cell's group: those of one tile, which may come out the same

    def pal(self, p):
        if p not in self.palid:
            self.palid[p] = len(self.pals)
            self.pals.append(p)
            a = np.array(p, np.int64)
            self.norm.append(np.stack([a >> 16 & 255, a >> 8 & 255, a & 255], 1) * 255 // top(p))
        return self.palid[p]

    def near(self, a, b, used):
        if a == b:
            return True
        m = [i for i in range(1, 16) if used >> i & 1]
        return not m or int(np.abs(self.norm[a][m] - self.norm[b][m]).max()) <= FAR

    def needs(self, k, p, used):
        """whether k drawn in p wants art of its own; an alias is kept where another variant's serves"""
        v = self.of.get(k)
        if v is None:
            return True
        for n, (q, cell) in enumerate(v):
            if self.near(p, q, used):
                if n:
                    self.keys[mix1(k, p + 1) | 1] = (cell, q)
                return False
        if len(v) < MOST:
            return True
        # full: the one with the nearest colours serves
        m = [i for i in range(1, 16) if used >> i & 1]
        n = min(range(len(v)), key=lambda n: int(np.abs(self.norm[p][m] - self.norm[v[n][0]][m]).max()))
        if n:
            self.keys[mix1(k, p + 1) | 1] = (v[n][1], v[n][0])
        return False

    def give(self, k, p, cell):
        v = self.of.setdefault(k, [])
        self.keys[mix1(k, p + 1) | 1 if v else k] = (cell, p)
        v.append((p, cell))

    def flat(self, p, used):
        """a flash: many colours turned one"""
        m = [p[i] for i in range(1, 16) if used >> i & 1]
        return len(m) > 2 and len(set(m)) == 1

    def add(self, kind, img, cells):
        todo = []
        for c in cells:
            if kind == "L":
                k, one, p, used, x, y = c
                p = self.pal(p)
                if self.flat(self.pals[p], used) or not self.needs(k, p, used):
                    continue
                self.give(k, p, self.cells)
                if self.needs(one, p, used):
                    self.give(one, p, self.cells)
                todo.append((self.cells, x, y)); self.group.append((one, p)); self.cells += 1
            else:
                ks, p, used, x, y, w, h, flip, mask = c
                p = self.pal(p)
                if self.flat(self.pals[p], used) or not self.needs(ks[0], p, used):
                    continue
                for n, k in enumerate(ks):
                    self.needs(k, p, used) and self.give(k, p, self.cells + n)
                todo.append((self.cells, x, y, w, h, flip, mask)); self.group += [(self.cells + n, p) for n in range(len(ks))]; self.cells += len(ks)
        if not todo:
            return
        if kind == "L":                 # only what is wanted and what is round it
            x0, x1 = min(t[1] for t in todo) - MARGIN, max(t[1] for t in todo) + MARGIN + 1
            y0, y1 = min(t[2] for t in todo) - MARGIN, max(t[2] for t in todo) + MARGIN + 1
            img = img[y0 * 8:y1 * 8, x0 * 8:x1 * 8]
            todo = [(c, x - x0, y - y0) for c, x, y in todo]
        self.pics.append((kind, img, todo))


def plan(job, dumps):
    p, t = Plan(), time.time()
    with Pool(9) as pool:
        got = dict(pool.imap_unordered(gather, dumps))
    print("read", round(time.time() - t), "s", sum(len(v) for v in got.values()), "pictures")
    for kind in "LSU":          # U: pieces only ever seen partly covered, last
        for d in dumps:
            for k, img, cells in got[d]:
                if k == kind:
                    p.add("L" if k == "L" else "S", img, cells)
        print(kind, len(p.pics), "pictures", p.cells, "cells", len(p.keys), "keys", len(p.pals), "palettes", flush=True)
    d = ROOT + job
    for k in ("/in", "/inm"):
        os.makedirs(d + k, exist_ok=True)
        for f in os.listdir(d + k):
            os.remove(d + k + "/" + f)
    # sheets: shelves of pictures packed together, the tall first
    where, sheets, big = [None] * len(p.pics), [], []
    x, y, h = 8, 8, 0
    for i in sorted(range(len(p.pics)), key=lambda i: (p.pics[i][0], -p.pics[i][1].shape[0], -p.pics[i][1].shape[1])):
        kind, img, _ = p.pics[i]
        ih, iw = img.shape[:2]
        if ih > 496 or iw > 496:
            where[i] = (f"p{i:05d}", 8, 8)
            big.append(np.pad(img, ((8, 8), (8, 8), (0, 0)))); big[-1] = (f"p{i:05d}", big[-1])
            continue
        if x + iw + 8 > 512:
            x, y, h = 8, y + h + 10, 0
        if not sheets or y + ih + 8 > 512:
            sheets.append(np.zeros((512, 512, 4), np.uint8)); x, y, h = 8, 8, 0
        sheets[-1][y:y + ih, x:x + iw] = img
        where[i] = (f"s{len(sheets) - 1:04d}", x, y); x += iw + 10; h = max(h, ih)
    px = 0
    for name, img in big + [(f"s{n:04d}", s) for n, s in enumerate(sheets)]:
        a = img[..., 3] > 0; px += a.size
        Image.fromarray(np.where(a[..., None], img[..., :3], BG).astype(np.uint8)).save(f"{d}/in/c_{name}.png", compress_level=1)
        Image.fromarray(np.dstack([a.astype(np.uint8) * 255] * 3)).save(f"{d}/inm/m_{name}.png", compress_level=1)
    pickle.dump((p.keys, p.pals, where, [(k, im.shape[:2], t) for k, im, t in p.pics], p.cells, p.group), open(d + "/plan.pkl", "wb"))
    print(len(big) + len(sheets), "sheets", round(px / 1e6, 1), "Mpx", round(time.time() - t), "s")


# ---- the upscaled sheets -> cells
def box(a, r):
    """a box mean of 2r + 1 on both axes, small arrays"""
    for ax in (0, 1):
        p = np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(a.ndim)], "edge").cumsum(ax, dtype=np.float64)
        n = p.shape[ax]
        a = ((np.take(p, range(2 * r + 1, n), ax) - np.take(p, range(0, n - 2 * r - 1), ax)) / (2 * r + 1)).astype(np.float32)
    return a


def grown(a, w, h):
    return np.dstack([np.asarray(Image.fromarray(a[..., k].astype(np.float32)).resize((w, h), Image.BILINEAR)) for k in range(a.shape[2])])


def art(src, hd, flat, m):
    """a picture upscaled: straight colour with the original's tones, and its cover"""
    H, W = src.shape[:2]
    src, hd = src.astype(np.float32), hd.astype(np.float32)
    whole = flat.min() == 255
    a = np.ones((H * S, W * S), np.float32) if whole else np.clip((m.astype(np.float32) / 255 - .5) * 1.6 + .5, 0, 1)
    flat = flat.astype(np.float32) / 255
    # the tones: the mean colour round each game pixel is the original's again, where there is art
    low = hd.reshape(H, S, W, S, 3).mean((1, 3))
    diff = box((src - low) * flat[..., None], 1) / (box(flat, 1)[..., None] + 1e-3)
    hd = np.clip(hd + .75 * grown(diff, W * S, H * S), 0, 255)
    if not whole:       # the edge's colours from two texels and more inside, not the backdrop's
        inside = (np.asarray(Image.fromarray((a > .97).astype(np.uint8) * 255).filter(ImageFilter.MinFilter(5))) > 0).astype(np.float32)
        n = inside.reshape(H * 4, 2, W * 4, 2).mean((1, 3))
        near = (hd * inside[..., None]).reshape(H * 4, 2, W * 4, 2, 3).mean((1, 3))
        near = near / np.maximum(n, 1e-4)[..., None]; n = (n > 0).astype(np.float32)
        for r in (1, 2, 4):
            k = box(n, r); c = box(near * n[..., None], r) / np.maximum(k, 1e-4)[..., None]
            fill = (n < .5) & (k > 1e-3)
            near = np.where(fill[..., None], c, near); n = np.where(fill, 1, n)
        t = box(inside, 1)[..., None]
        ok = grown(n[..., None], W * S, H * S) > .99
        hd = np.where(ok, hd * t + grown(near, W * S, H * S) * (1 - t), hd)
    return np.dstack([hd, a * 255]).round().astype(np.uint8)


def cut_sheet(item):
    d, name, pics, n = item
    out = np.memmap(d + "/cells.raw", np.uint8, "r+", shape=(n, CELL, CELL, 4))
    src = np.asarray(Image.open(f"{d}/in/c_{name}.png").convert("RGB"))
    hd = np.asarray(Image.open(f"{d}/out/c_{name}.png").convert("RGB"))
    flat = np.asarray(Image.open(f"{d}/inm/m_{name}.png").convert("L"))
    m = np.asarray(Image.open(f"{d}/out/m_{name}.png").convert("L"))
    for x, y, (kind, (h, w), todo) in pics:
        a = (slice(y - 4, y + h + 4), slice(x - 4, x + w + 4))
        b = (slice((y - 4) * S, (y + h + 4) * S), slice((x - 4) * S, (x + w + 4) * S))
        q = art(src[a], hd[b], flat[a], m[b])
        for t in todo:
            if kind == "L":
                cell, cx, cy = t
                yy, xx = cy * 64 + 32, cx * 64 + 32
                out[cell] = q[yy - 1:yy + 65, xx - 1:xx + 65][..., (2, 1, 0, 3)]
                continue
            cell, bx, by, w_, h_, flip, mask = t
            yy, xx = by * S + 32, bx * S + 32
            c = turned(q[yy:yy + h_ * 64, xx:xx + w_ * 64], flip, w_, h_, 64).copy()
            own = np.pad(np.unpackbits(np.frombuffer(mask, np.uint8))[:h_ * w_ * 64].reshape(h_ * 8, w_ * 8), 1).astype(np.float32)
            own = np.maximum.reduce([np.roll(own, s, (0, 1)) for s in ((0, 0), (0, 1), (0, -1), (1, 0), (-1, 0))])[1:-1, 1:-1]
            own = np.asarray(Image.fromarray(own).resize((w_ * 64, h_ * 64), Image.BILINEAR))
            c[..., 3] = (c[..., 3] * np.clip(own * 2, 0, 1)).astype(np.uint8)
            c = np.pad(c, ((1, 1), (1, 1), (0, 0)), "edge")
            for k in range(w_ * h_):
                xx, yy = k % w_ * 64, k // w_ * 64
                out[cell + k] = c[yy:yy + 66, xx:xx + 66][..., (2, 1, 0, 3)]
    return len(pics)


def same_cells(item):
    """of the cells of one tile, those alike: each one's stand-in"""
    d, n, groups = item
    raw = np.memmap(d + "/cells.raw", np.uint8, "r", shape=(n, CELL, CELL, 4))
    out = []
    for g in groups:
        kept = []
        for c in g:
            t = raw[c].astype(np.int16)
            t[..., :3] = t[..., :3] * (t[..., 3:] > 0)
            small = t[1:65, 1:65].reshape(8, 8, 8, 8, 4).mean((1, 3))
            for k, u, usmall in kept:
                if np.abs(small - usmall).max() <= 6 and np.abs(t - u).mean() <= 2.2:
                    out.append((c, k))
                    break
            else:
                if len(kept) < 40:
                    kept.append((c, t, small))
    return out


def blanks(item):
    d, n, a, b = item
    raw = np.memmap(d + "/cells.raw", np.uint8, "r", shape=(n, CELL, CELL, 4))
    return [a + int(i) for i in np.nonzero(raw[a:b, :, :, 3].reshape(b - a, -1).max(1) == 0)[0]]


def pack(job, path):
    d, t = ROOT + job, time.time()
    keys, pals, where, pics, n, group = pickle.load(open(d + "/plan.pkl", "rb"))
    by = {}
    for w, p in zip(where, pics):
        by.setdefault(w[0], []).append((w[1], w[2], p))
    with open(d + "/cells.raw", "wb") as f:
        f.truncate(n * CELL * CELL * 4)
    with Pool(10, maxtasksperchild=10) as pool:
        for k, _ in enumerate(pool.imap_unordered(cut_sheet, [(d, a, b, n) for a, b in by.items()])):
            if k % 200 == 0:
                print("sheet", k, "of", len(by), round(time.time() - t), "s", flush=True)
        g = {}
        for c, o in enumerate(group):
            g.setdefault(o, []).append(c)
        g = [v for v in g.values() if len(v) > 1]
        alike = dict(x for r in pool.imap_unordered(same_cells, [(d, n, g[k::60]) for k in range(60)]) for x in r)
        bare = [c for r in pool.imap_unordered(blanks, [(d, n, k, min(k + 2000, n)) for k in range(0, n, 2000)]) for c in r]
        alike.update((c, bare[0]) for c in bare)
    use = sorted({alike.get(c, c) for c, _ in keys.values()})
    at = {c: i for i, c in enumerate(use)}
    nl = (len(use) + ROW * ROW - 1) // (ROW * ROW)
    print(n, "cells,", len(alike), "alike,", len(use), "kept,", nl, "layers", round(time.time() - t), "s")
    tab = np.zeros((len(keys), 4), "<u4")
    k = np.fromiter(keys.keys(), np.uint64, len(keys))
    tab[:, 0], tab[:, 1] = k & U(0xFFFFFFFF), k >> U(32)
    tab[:, 2] = [at[alike.get(c, c)] | p << 20 for c, p in keys.values()]
    raw = np.memmap(d + "/cells.raw", np.uint8, "r", shape=(n, CELL, CELL, 4))
    with open(path, "wb") as f:
        f.write(b"NHD1" + struct.pack("<5I", ROW, len(use), len(pals), len(tab), nl))
        f.write(np.array(pals, "<u4").tobytes())
        f.write(tab.tobytes())
        for l in range(nl):
            a = np.zeros((SIDE, SIDE, 4), np.uint8)
            for i, c in enumerate(use[l * ROW * ROW:(l + 1) * ROW * ROW]):
                y, x = i // ROW * CELL, i % ROW * CELL
                a[y:y + CELL, x:x + CELL] = raw[c]
            f.write(a.tobytes())
    del raw
    os.remove(d + "/cells.raw")
    print(len(pals), "palettes", len(tab), "keys", os.path.getsize(path) >> 20, "MB", round(time.time() - t), "s")


if __name__ != "__main__":
    pass
elif sys.argv[1] == "plan":
    plan(sys.argv[2], sys.argv[3:])
else:
    pack(sys.argv[2], sys.argv[3])
