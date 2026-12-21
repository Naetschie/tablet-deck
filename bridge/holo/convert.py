"""GLB von StarBreaker -> kleines Modell fürs Tablet (numpy, fast-simplification).

    python -m bridge.holo.convert <quelle.glb> <ziel.bin>

Der Export hat Hunderttausende Dreiecke samt Innenleben. Hier bleibt nur die Außenhaut: Oberfläche in ein Raster
übertragen, alles von außen nicht Erreichbare füllen, Raster glätten, daraus ein neues Netz bauen (Surface Nets)
und auf FACES Dreiecke vereinfachen.
Ausgabe: uint32 Punkte, uint32 Dreiecke, float32 Lage[n*3] (Mitte 0, größte Ausdehnung +-1), uint32 Index[m*3];
Achsen wie im GLB (y oben)."""
import json
import os
import re
import struct
import sys

import numpy as np

CELLS = 400          # Zellen über die längste Achse; gröber verschwimmen die Kanten
FACES = 40_000       # so viele zeichnet das Tablet problemlos
MAX_BYTES = 1_500_000_000
MAX_POINTS = 30_000_000
# nie sichtbar oder nur flache Auflage: Schäden, Aufkleber, Bildschirme, Innenglas
SKIP_MAT = re.compile(r"_mtl_(Damage|Decal|RTT_|Glass_interior|Glass_MFD|Alpha_)", re.I)
# Fahrwerk steht im Export ausgefahren. Meist hängt es an einem eigenen Anschluss (dann ganz weg), bei manchen Schiffen
# steckt es im Rumpf (Gladius, 300i): dort bleiben die Klappen, sie schließen die Außenhaut.
SKIP_NODE = re.compile(r"^hardpoint_(\w*_)?(landing_?gear|lg)(_|\d|$)", re.I)
GEAR = re.compile(r"landing_?gear|(^|_)lg_", re.I)
GEAR_DOOR = re.compile(r"door|cover|panel|hatch|flap", re.I)
COMP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path):
    with open(path, "rb") as f:
        head = f.read(20)
        if len(head) < 20 or head[:4] != b"glTF":
            raise ValueError("keine GLB-Datei")
        doc = json.loads(f.read(struct.unpack_from("<I", head, 12)[0]))
        blob = f.read(struct.unpack("<II", f.read(8))[0])
    return doc, blob


def node_matrix(node):
    if "matrix" in node:
        return np.array(node["matrix"], np.float64).reshape(4, 4).T
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = r * np.array(node.get("scale", [1, 1, 1]), np.float64)
    m[:3, 3] = node.get("translation", [0, 0, 0])
    return m


def triangles(doc, blob):
    """Alle sichtbaren Dreiecke in Weltkoordinaten, float32 [n, 3, 3]."""
    cache = {}

    def accessor(i):
        if i not in cache:
            a = doc["accessors"][i]
            v = doc["bufferViews"][a["bufferView"]]
            dt, n = np.dtype(COMP[a["componentType"]]), NCOMP[a["type"]]
            off, item = v.get("byteOffset", 0) + a.get("byteOffset", 0), dt.itemsize * n
            stride = v.get("byteStride") or item
            raw = np.frombuffer(blob, np.uint8, count=stride * (a["count"] - 1) + item, offset=off)
            if stride != item:
                raw = np.lib.stride_tricks.as_strided(raw, (a["count"], item), (stride, 1)).copy()
            cache[i] = raw.reshape(-1).view(dt).reshape(a["count"], n)
        return cache[i]

    mats = [m.get("name", "") for m in doc.get("materials", [])]
    out, todo = [], [(i, np.eye(4), False) for i in doc["scenes"][doc.get("scene", 0)]["nodes"]]
    while todo:
        i, parent, gear = todo.pop()
        node = doc["nodes"][i]
        name = node.get("name", "")
        if SKIP_NODE.search(name):
            continue
        gear = not GEAR_DOOR.search(name) and (gear or bool(GEAR.search(name)))
        world = parent @ node_matrix(node)
        todo += [(c, world, gear) for c in node.get("children", [])]
        for p in doc["meshes"][node["mesh"]]["primitives"] if "mesh" in node and not gear else ():
            mi = p.get("material", -1)
            if p.get("mode", 4) != 4 or "indices" not in p or mi >= 0 and SKIP_MAT.search(mats[mi]):
                continue
            used, inv = np.unique(accessor(p["indices"]).reshape(-1), return_inverse=True)
            pos = accessor(p["attributes"]["POSITION"])[used].astype(np.float64) @ world[:3, :3].T + world[:3, 3]
            out.append(pos.astype(np.float32)[inv.reshape(-1, 3)])
    if not out:
        raise ValueError("keine sichtbaren Flächen im Modell")
    return np.concatenate(out)


def voxels(tris, cells=CELLS):
    """Raster (3 Zellen Rand) der Oberfläche: Zufallspunkte nach Fläche, dazu alle Ecken."""
    lo, hi = tris.reshape(-1, 3).min(0), tris.reshape(-1, 3).max(0)
    size = float((hi - lo).max()) / cells
    if not size > 0:
        raise ValueError("Modell ohne Ausdehnung")
    grid = np.zeros(np.ceil((hi - lo) / size).astype(int) + 7, bool)

    def put(p):
        q = ((p - lo) / size).astype(np.int32) + 3
        grid[q[:, 0], q[:, 1], q[:, 2]] = True
    put(tris.reshape(-1, 3))
    a, u, v = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    area = np.linalg.norm(np.cross(u, v), axis=1).astype(np.float64) / 2
    n = min(int(area.sum() / (size / 2.5) ** 2), MAX_POINTS)
    rng, cum = np.random.default_rng(1), np.cumsum(area)
    for start in range(0, n, 2_000_000):
        k = min(2_000_000, n - start)
        t = np.minimum(np.searchsorted(cum, rng.random(k) * cum[-1]), len(tris) - 1)
        r1, r2 = np.sqrt(rng.random((k, 1), np.float32)), rng.random((k, 1), np.float32)
        put(a[t] + u[t] * (r1 * (1 - r2)) + v[t] * (r1 * r2))
    return grid, lo - 3 * size, size


def grow(g):
    """Eine Zelle in alle sechs Richtungen erweitern."""
    o = g.copy()
    for ax in range(3):
        s = [slice(None)] * 3
        t = [slice(None)] * 3
        s[ax], t[ax] = slice(1, None), slice(None, -1)
        o[tuple(s)] |= g[tuple(t)]
        o[tuple(t)] |= g[tuple(s)]
    return o


def fill(grid):
    """Spalten schließen und alles füllen, was von außen nicht erreichbar ist."""
    wall = grow(grid)
    free = ~wall
    out = np.zeros_like(wall)
    out[0], out[-1], out[:, 0], out[:, -1], out[:, :, 0], out[:, :, -1] = (True,) * 6
    out &= free
    count = -1
    while count != (count := int(out.sum())):   # je Runde einige Schritte: Zählen ist teurer als Wachsen
        for _ in range(8):
            out = grow(out) & free
    return ~grow(out) | grid                    # die Verdickung von oben wieder abtragen


def smooth(grid):
    f = grid.astype(np.float32)
    for ax in range(3):
        f = (np.roll(f, 1, ax) + 2 * f + np.roll(f, -1, ax)) / 4
    return f


def surface(f, level):
    """Surface Nets: ein Punkt je Zelle mit Vorzeichenwechsel, ein Viereck je Kante mit Wechsel."""
    inside = f > level
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    n = np.array(f.shape) - 1

    def corner(a, c):
        return a[c[0]:c[0] + n[0], c[1]:c[1] + n[1], c[2]:c[2] + n[2]]
    hits = sum(corner(inside, c).astype(np.uint8) for c in corners)
    cell = np.argwhere((hits > 0) & (hits < 8))
    ids = np.full(n, -1, np.int64)
    ids[tuple(cell.T)] = np.arange(len(cell))
    val = np.stack([f[tuple((cell + c).T)] for c in corners], 1) - level
    acc, cnt = np.zeros((len(cell), 3)), np.zeros(len(cell))
    for i, a in enumerate(corners):
        for j, b in enumerate(corners):
            if j <= i or sum(x != y for x, y in zip(a, b)) != 1:
                continue
            cross = (val[:, i] > 0) != (val[:, j] > 0)
            t = val[cross, i] / (val[cross, i] - val[cross, j])
            acc[cross] += np.array(a) + t[:, None] * (np.array(b) - a)
            cnt[cross] += 1
    pts, faces = cell + acc / cnt[:, None], []
    for ax in range(3):
        u, v = np.eye(3, dtype=int)[(ax + 1) % 3], np.eye(3, dtype=int)[(ax + 2) % 3]
        s, t = [slice(None)] * 3, [slice(None)] * 3
        s[ax], t[ax] = slice(None, -1), slice(1, None)
        e = np.argwhere(inside[tuple(s)] != inside[tuple(t)])
        quad = np.stack([ids[tuple((e - d).T)] for d in (0 * u, u, u + v, v)], 1)   # Rand ist leer: nie negativ
        flip = ~inside[tuple(e.T)]
        quad[flip] = quad[flip][:, ::-1]
        faces += [quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]]
    return pts, np.concatenate(faces)


def convert(src, dst, cells=CELLS, faces=FACES):
    import fast_simplification
    if os.path.getsize(src) > MAX_BYTES:
        raise ValueError("Export zu groß")
    grid, lo, size = voxels(triangles(*read_glb(src)), cells)
    v, f = surface(smooth(fill(grid)), .3)
    if len(f) > faces:
        v, f = fast_simplification.simplify(v.astype(np.float32), f, target_reduction=1 - faces / len(f))
    v = v * size + lo
    mid = (v.min(0) + v.max(0)) / 2
    v = (v - mid) / np.abs(v - mid).max()
    with open(dst, "wb") as o:
        o.write(struct.pack("<II", len(v), len(f)) + v.astype("<f4").tobytes() + f.astype("<u4").tobytes())
    return len(v), len(f)


if __name__ == "__main__":
    print("%d Punkte, %d Dreiecke" % convert(sys.argv[1], sys.argv[2]))
