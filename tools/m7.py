"""m7.py plan JOB DUMP... | pack JOB OLD.pak NEW.pak: the Mode 7 planes' art, added to a pack bake.py made.
A cell's key is its tile's and its eight neighbours'; its base palette is a picture's 256 colours, as 16 rows of the
pack's palettes in a row, each marked in its first word's top byte."""
import glob
from bake import *

DARK = (26, 20, 34)         # behind the wide one, the title: on a light ground its thin letters come out smudged


def planes(folders):
    """each plane once, with its brightest colours"""
    best = {}
    for d in folders:
        for f in sorted(glob.glob(d + "/M*.bin")):
            b = open(f, "rb").read()
            _, w, h, count, _, _ = struct.unpack_from("<6I", b)
            words = np.frombuffer(b, "<u4", w * h, 24); px = np.frombuffer(b, np.uint8, count * 64, 24 + w * h * 4)
            pal = np.frombuffer(b, "<u4", 256, 24 + w * h * 4 + count * 64) & 0xFFFFFF
            p = (pal >> 16 & 255).astype(int) + (pal >> 8 & 255) + (pal & 255)
            k = words.tobytes() + px.tobytes(); v = int(p[np.unique(px)].sum())
            if k not in best or v > best[k][0]:
                best[k] = (v, w, h, words.reshape(h, w), px.reshape(-1, 8, 8), pal, f)
    return list(best.values())


def keyed(words, px):
    e = words & 0xFFFF
    h = tile_hashes(px)[np.where(e < len(px), e, 0), 0]
    pal = (words >> 16) & 7
    own = np.where((h != 0) & (e < len(px)), mix(h, pal.astype(U) + U(1 + 128)), U(0))
    ctx = np.full(own.shape, SEED, U)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            ctx = mix(ctx, np.roll(own, (-j, -i), (0, 1)))
    return np.where(own != 0, mix(ctx, U(0x4D37)) | U(1), U(0))


def plan7(job, folders):
    d = ROOT + job
    for k in ("/in", "/inm", "/look"):
        os.makedirs(d + k, exist_ok=True)
        for f in os.listdir(d + k):
            os.remove(d + k + "/" + f)
    keys, pals, pics = {}, [], []
    for _, w, h, words, px, pal, name in sorted(planes(folders), key=lambda v: -v[0]):
        k = keyed(words, px)
        t = px[np.minimum(words & 0xFFFF, len(px) - 1)].transpose(0, 2, 1, 3).reshape(h * 8, w * 8)
        c = pal[t]; img = np.dstack([c >> 16 & 255, c >> 8 & 255, c & 255, np.where(t, 255, 0)]).astype(np.uint8)
        todo = []
        for y, x in zip(*np.nonzero(k)):
            v = int(k[y, x])
            if v not in keys:
                keys[v] = (len(keys), len(pals)); todo.append((keys[v][0], int(x), int(y)))
        print(name, "cells", len(todo), "of", int((k != 0).sum()), "extent", [int(v) for v in (np.nonzero(k)[1].min(), np.nonzero(k)[0].min(), np.nonzero(k)[1].max(), np.nonzero(k)[0].max())])
        if not todo:
            continue
        pals.append(pal)
        x0, x1 = max(min(t[1] for t in todo) - 2, 0), min(max(t[1] for t in todo) + 3, w); y0, y1 = max(min(t[2] for t in todo) - 2, 0), min(max(t[2] for t in todo) + 3, h)
        img = np.pad(img[y0 * 8:y1 * 8, x0 * 8:x1 * 8], ((8, 8), (8, 8), (0, 0)))
        a = img[..., 3] > 0; n = f"m{len(pics):02d}"
        back = DARK if img.shape[1] > 1.6 * img.shape[0] else BG
        Image.fromarray(np.where(a[..., None], img[..., :3], back).astype(np.uint8)).save(f"{d}/in/c_{n}.png")
        Image.fromarray(np.dstack([a.astype(np.uint8) * 255] * 3)).save(f"{d}/inm/m_{n}.png")
        pics.append((n, img.shape[:2], [(c, x - x0, y - y0) for c, x, y in todo]))
    pickle.dump((keys, pals, pics), open(d + "/plan.pkl", "wb"))
    print(len(pics), "pictures", len(keys), "cells")


def pack7(job, old, new):
    d = ROOT + job
    keys, pals, pics = pickle.load(open(d + "/plan.pkl", "rb"))
    cells = np.zeros((len(keys), CELL, CELL, 4), np.uint8)
    for n, (h, w), todo in pics:
        img = lambda p, m: np.asarray(Image.open(f"{d}/{p}_{n}.png").convert(m))
        src, hd, flat, m = img("in/c", "RGB"), img("out/c", "RGB"), img("inm/m", "L"), img("out/m", "L")
        q = art(src, hd, flat, m)
        Image.fromarray(q).save(f"{d}/look/{n}.png")
        for c, x, y in todo:
            xx, yy = (x * 8 + 8) * S, (y * 8 + 8) * S
            cells[c] = q[yy - 1:yy + 65, xx - 1:xx + 65][..., (2, 1, 0, 3)]
    f = open(old, "rb")
    assert f.read(4) == b"NHD1"
    row, ncell, npal, nkey, nl = struct.unpack("<5I", f.read(20))
    assert row == ROW and npal + 16 * len(pals) <= 2048
    oldpal, tab = f.read(npal * 64), np.frombuffer(f.read(nkey * 16), "<u4").reshape(-1, 4)
    more = np.zeros((len(keys), 4), "<u4"); k = np.fromiter(keys, np.uint64, len(keys))
    more[:, 0], more[:, 1] = k & U(0xFFFFFFFF), k >> U(32)
    more[:, 2] = [(ncell + c) | (npal + 16 * p) << 20 for c, p in keys.values()]
    assert not set(k.tolist()) & set((tab[:, 0].astype(U) | tab[:, 1].astype(U) << U(32)).tolist())
    p = np.array(pals, "<u4").reshape(-1, 16).copy(); p[:, 0] |= 1 << 24
    total = ncell + len(keys); layers_ = (total + ROW * ROW - 1) // (ROW * ROW)
    with open(new, "wb") as o:
        o.write(b"NHD1" + struct.pack("<5I", ROW, total, npal + len(p), nkey + len(more), layers_) + oldpal + p.tobytes() + tab.tobytes() + more.tobytes())
        for l in range(layers_):
            if (l + 1) * ROW * ROW <= ncell:
                o.write(f.read(SIDE * SIDE * 4)); continue
            a = np.frombuffer(f.read(SIDE * SIDE * 4), np.uint8).reshape(SIDE, SIDE, 4).copy() if l < nl else np.zeros((SIDE, SIDE, 4), np.uint8)
            for i in range(max(l * ROW * ROW, ncell), min((l + 1) * ROW * ROW, total)):
                j = i - l * ROW * ROW; y, x = j // ROW * CELL, j % ROW * CELL
                a[y:y + CELL, x:x + CELL] = cells[i - ncell]
            o.write(a.tobytes())
    print(total, "cells", npal + len(p), "palettes", layers_, "layers", os.path.getsize(new) >> 20, "MB")


if sys.argv[1] == "plan":
    plan7(sys.argv[2], sys.argv[3:])
else:
    pack7(*sys.argv[2:])
