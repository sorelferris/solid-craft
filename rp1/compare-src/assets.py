"""Bake pinned manufacturer meshes for the comparison viewer. Units: mm, radians."""

import concurrent.futures
import hashlib
import json
import posixpath
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path
from urllib.request import urlopen

import fast_simplification as fs
import numpy as np

base = Path(__file__).resolve().parent.parent
out = base / "compare" / "models"
out.mkdir(exist_ok=True, parents=True)
cache = Path(sys.argv[1])
checksums = json.loads(Path(__file__).with_name("inputs.json").read_text())
unitree = ("unitreerobotics/unitree_ros", "37e8cf528f1e2bded0cd615b63b7b66b6881b3cc")
sources = {
    "g1": (*unitree, "robots/g1_description/g1_29dof_mode_15.urdf"),
    "g1plus": (*unitree, "robots/g1_description/g1_pl.urdf"),
    "t2": (
        "BoosterRobotics/booster_assets",
        "12a97516f57469078707afb587a5f84c1cb110d1",
        "robots/T2/T2_31dof/T2_31dof.urdf",
    ),
    "sprite": (
        "TonyInvent/open_sprite",
        "f474b2660a6a445e8487340025ac05f4f8caf3f1",
        "models/sprite0825_v5_supermimic_run002_20261106/sprite0825_float.urdf",
    ),
    "lite": (
        "berkeley-humanoids/lite_description",
        "adfa06d0a9eedae8fef732f78dcd4a36b15d8f21",
        "lite_description/robots/lite_pro/urdf/lite_pro.urdf",
    ),
}
rp1_url = "https://github.com/Roboparty/RP1_description/blob/93cf6cd84316be6446e8f04e9013b4c0f6c40e45/mjcf/robot_24dof.xml"


def fetch(key, rel, local):
    p = cache / key / local
    if not p.exists():
        repo, rev, _ = sources[key]
        origin = f"https://raw.githubusercontent.com/{repo}/{rev}/{rel}"
        data = urlopen(origin, timeout=60).read()
        if data.startswith(b"version https://git-lfs"):
            data = urlopen(
                origin.replace(
                    "raw.githubusercontent.com", "media.githubusercontent.com/media"
                ),
                timeout=60,
            ).read()
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_bytes(data)
    result = p.read_bytes()
    if hashlib.sha256(result).hexdigest() != checksums[f"{key}/{local}"]:
        raise ValueError(f"Unexpected mesh or model revision: {p}")
    return result


def smooth(v, t):
    # Split creases, sharing normals only across adjacent faces below 38 degrees.
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    fn = np.cross(b - a, c - a)
    mag = np.linalg.norm(fn, axis=1)
    keep = mag > 1e-12
    t = t[keep]
    fn = fn[keep] / mag[keep, None]
    vs = t.ravel().astype("int64")
    ne = t[:, [1, 2, 0]].ravel()
    h = np.minimum(vs, ne) * len(v) + np.maximum(vs, ne)
    perm = np.argsort(h)
    same = np.diff(h[perm]) == 0
    i = perm[:-1][same]
    j = perm[1:][same]
    ok = (np.sum(fn[i // 3] * fn[j // 3], axis=1) > 0.788) & (vs[i] != vs[j])
    i = i[ok]
    j = j[ok]
    after = lambda k: k - k % 3 + (k + 1) % 3
    p = np.r_[i, after(i)]
    q = np.r_[after(j), j]
    assert np.array_equal(vs[p], vs[q])
    root = np.arange(len(vs))
    for k in range(32):
        x, y = root[p], root[q]
        if np.array_equal(x, y):
            break
        np.minimum.at(root, np.maximum(x, y), np.minimum(x, y))
        root = root[root]
    _, aix, ind = np.unique(root, return_index=True, return_inverse=True)
    pts = v[vs[aix]]
    weights = np.sqrt(mag[keep]).astype(float)
    n = np.stack(
        [
            np.bincount(ind, weights=np.repeat(weights * l, 3), minlength=len(pts))
            for l in fn.T
        ],
        axis=1,
    )
    n /= np.maximum(1.0e-12, np.linalg.norm(n, axis=1, keepdims=True))
    return pts, n, ind.astype("u4")


def pack(v, t):
    v, n, idx = smooth(v, t)
    lo = v.min(0)
    hi = v.max(0)
    d = hi - lo
    q = np.round((v - lo) / np.maximum(d, 1e-16) * 65535).astype("<u2")
    nn = np.rint(n * 127).astype("i1")
    diff = np.diff(idx.astype("i4"), prepend=0).astype("i4")
    zz = ((diff << 1) ^ (diff >> 31)).astype("u4")
    idxZ = zz.astype("u2" if zz.max() < 65536 else "u4")
    raw = (
        struct.pack("<3I6f", len(q), len(idx), idxZ.itemsize, *lo, *d)
        + q.T.copy().tobytes()
        + nn.T.copy().tobytes()
        + idxZ.view("u1").reshape(-1, idxZ.itemsize).T.copy().tobytes()
    )
    return raw


def xyz(s="0 0 0"):
    return [float(x) for x in s.split()]


def frame(tag):
    a = tag.find("origin")
    if a is None:
        return {}
    return {
        "p": [x * 1000 for x in xyz(a.get("xyz", "0 0 0"))],
        "r": xyz(a.get("rpy", "0 0 0")),
    }


def mesh(key, m):
    name = m.get("filename")
    path = posixpath.normpath(posixpath.join(posixpath.dirname(sources[key][2]), name))
    if name.startswith("package://"):
        path = name[10:]
    raw = fetch(key, path, "meshes/" + Path(name).name)
    count = struct.unpack_from("<I", raw, 80)[0]
    assert 84 + count * 50 == len(raw)
    pts = np.frombuffer(
        raw, offset=84, dtype=[("n", "<f4", 3), ("p", "<f4", (3, 3)), ("a", "u2")]
    )["p"].reshape(-1, 3)
    assert np.isfinite(pts).all()
    v, t = np.unique(pts, axis=0, return_inverse=True)
    v = v.astype(float) * xyz(m.get("scale", "1 1 1")) * 1000
    t = t.reshape(-1, 3).astype("i4")
    fraction = {"g1": 0.31, "g1plus": 0.31, "t2": 0.14, "sprite": 0.85, "lite": 0.46}[
        key
    ]
    if count > 2000:
        v, t = fs.simplify(v, t, target_count=max(int(count * fraction), 1700), agg=7)
    return pack(v, t)


def other(key, blobs):
    repo, rev, rel = sources[key]
    root = ET.fromstring(fetch(key, rel, "robot.urdf"))
    (out / (key + ".txt")).write_bytes(fetch(key, "LICENSE", "LICENSE"))
    links = {x.get("name"): x for x in root.findall("link")}
    joints = {x.find("child").get("link"): x for x in root.findall("joint")}
    assert len(links) - len(joints) == 1
    all_meshes = root.findall(".//visual/geometry/mesh")

    def download(m):
        name = m.get("filename")
        path = posixpath.normpath(posixpath.join(posixpath.dirname(rel), name))
        fetch(
            key,
            name[10:] if name.startswith("package://") else path,
            "meshes/" + Path(name).name,
        )

    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        list(pool.map(download, all_meshes))
    nodes = []
    for name, link in links.items():
        node = {"name": name, "parts": []}
        if name in joints:
            j = joints[name]
            node.update(frame(j), parent=j.find("parent").get("link"))
            if j.get("type") == "revolute":
                node.update(
                    id=j.get("name"),
                    axis=xyz(j.find("axis").get("xyz")),
                    lim=[float(j.find("limit").get(k)) for k in ["lower", "upper"]],
                )
            else:
                assert j.get("type") == "fixed"
        for vis in link.findall("visual"):
            m = vis.find("geometry/mesh")
            if m is None:
                assert vis.find("material").get("name") == "transparent_contact_proxy"
                continue
            material = vis.find("material")
            shade = "white"
            if material is not None:
                rgba = material.find("color")
                if material.get("name") == "dark" or (
                    rgba is not None and xyz(rgba.get("rgba"))[0] < 0.42
                ):
                    shade = "dark"
            node["parts"].append(dict(**frame(vis), c=shade))
            blobs.append(mesh(key, m))
        nodes.append(node)
    return {"nodes": nodes, "source": f"https://github.com/{repo}/blob/{rev}/{rel}"}


def rp1(blobs):
    z = zipfile.ZipFile(base / "RP1-Explorer-source.zip")
    data = json.loads(z.read("rp1-explorer/body.json"))
    nodes = []
    for x in data:
        node = {"name": x["id"] + "_link", "parts": []}
        if x["i"]:
            node.update(
                parent=data[x["par"]]["id"] + "_link",
                id=x["id"] + "_joint",
                p=x["pos"],
                axis=x["axes"],
                lim=x["lim"],
            )
        for a in x["items"]:
            f = "rp1-explorer/blobs/"
            k = a["k"]
            raw = zlib.decompress(z.read(f + k))
            # Keep small solids and rod ends intact. Weld split normals before reducing large shells.
            n, m, width, *bbox = struct.unpack_from("<3I6f", raw)
            if m > 7200:
                xyzq = (
                    np.frombuffer(raw, "<u2", count=3 * n, offset=36).reshape(3, -1).T
                )
                zz = (
                    np.frombuffer(raw, "u1", offset=36 + 9 * n)
                    .reshape(width, -1)
                    .T.copy()
                    .view("<u" + str(width))
                    .ravel()
                    .astype("i8")
                )
                tri = np.cumsum((zz >> 1) ^ (-(zz & 1))).reshape(-1, 3)
                q, remap = np.unique(xyzq, axis=0, return_inverse=True)
                vertices = q.astype(float) * np.array(bbox[3:]) / 65535 + np.array(
                    bbox[:3]
                )
                v, t = fs.simplify(
                    vertices,
                    remap[tri].astype("i4"),
                    target_count=max(1600, int(len(tri) * 0.35)),
                    agg=7,
                )
                raw = pack(v, t)
            blobs.append(raw)
            node["parts"].append({"c": a["c"], "key": k})
        nodes.append(node)
    return {"nodes": nodes, "source": rp1_url}


def generate(key):
    blobs = []
    model = rp1(blobs) if key == "rp1" else other(key, blobs)
    binary = zlib.compress(b"".join(blobs), 9)
    (out / (key + ".bin")).write_bytes(binary)
    print(
        key,
        "triangles",
        sum(struct.unpack_from("<I", b, 4)[0] // 3 for b in blobs),
        "bytes",
        len(binary),
        flush=True,
    )
    return model


if __name__ == "__main__":
    keys = ["rp1", *sources]
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        result = dict(zip(keys, pool.map(generate, keys)))
    (out / "spec.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
