"""Tiny independent reader for the generated plugin (does not use Mutagen)."""
import struct


def fields(data):
    p, out = 0, []
    while p < len(data):
        t, n = struct.unpack_from("<4sH", data, p)
        out.append((t.decode(), data[p + 6:p + 6 + n]))
        p += 6 + n
    return out


def read(path):
    b = open(path, "rb").read()
    recs, p = [], 0
    while p < len(b):
        t, n, a, fid, vc, fv, u = struct.unpack_from("<4sIIIIHH", b, p)
        if t == b"GRUP":
            p += 24
            continue
        recs.append(dict(type=t.decode(), flags=a, id=fid, ver=fv, fields=fields(b[p + 24:p + 24 + n])))
        p += 24 + n
    assert p == len(b)
    return recs


def vmad(d):
    """Returns (version, objectFormat, {script: {property: value}})."""
    p = 0

    def u(f):
        nonlocal p
        v = struct.unpack_from("<" + f, d, p)
        p += struct.calcsize("<" + f)
        return v[0] if len(v) == 1 else v

    def s():
        nonlocal p
        n = u("H")
        p += n
        return d[p - n:p].decode()

    def obj():
        _, alias, fid = u("HhI")
        assert alias == -1
        return fid

    ver, fmt, n = u("hhH")
    scripts = {}
    for _ in range(n):
        name = s()
        u("B")
        props = scripts[name] = {}
        for _ in range(u("H")):
            pn, t, _st = s(), u("B"), u("B")
            props[pn] = obj() if t == 1 else [obj() for _ in range(u("I"))] if t == 11 else 1 / 0
    return ver, fmt, scripts
