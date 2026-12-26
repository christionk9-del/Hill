"""Minimal strict interpreter for compiled Skyrim .pex files (testing only).

Strict on purpose: mixed int/float arithmetic, bad array indexes and unknown
functions raise instead of being papered over.
"""
import struct

ARGS = {0: 0, **{o: 3 for o in range(1, 10)}, **{o: 2 for o in range(10, 15)},
        **{o: 3 for o in range(15, 20)}, 20: 1, 21: 2, 22: 2, 23: 3, 24: 2, 25: 3,
        26: 1, 27: 3, 28: 3, 29: 3, 30: 2, 31: 2, 32: 3, 33: 3, 34: 4, 35: 4}


class Ident(str):
    pass


class Pex:
    def __init__(self, path):
        self.b, self.p = open(path, "rb").read(), 0
        assert self.u("I") == 0xFA57C0DE
        self.version = (self.u("B"), self.u("B"))
        self.game = self.u("H")
        self.u("Q")
        self.header = [self.raw(), self.raw(), self.raw()]
        self.strings = [self.raw() for _ in range(self.u("H"))]
        if self.u("B"):
            self.u("Q")
            for _ in range(self.u("H")):
                self.s(), self.s(), self.s(), self.u("B")
                for _ in range(self.u("H")):
                    self.u("H")
        for _ in range(self.u("H")):
            self.s(), self.u("B")
        assert self.u("H") == 1
        self.name = self.s()
        self.u("I")
        self.parent = self.s()
        self.s(), self.u("I"), self.s()
        self.vars = {}
        for _ in range(self.u("H")):
            n, t = self.s(), self.s()
            self.u("I")
            self.vars[n.lower()] = (t, self.val())
        self.props = {}
        for _ in range(self.u("H")):
            n, t = self.s(), self.s()
            self.s(), self.u("I")
            assert self.u("B") & 4, "only auto properties are supported"
            self.props[n.lower()] = (n, t, self.s().lower())
        self.funcs = {}
        for _ in range(self.u("H")):
            self.s()
            for _ in range(self.u("H")):
                n = self.s()
                self.funcs[n.lower()] = self.func()
        assert self.p == len(self.b), "trailing bytes"

    def u(self, f):
        v = struct.unpack_from(">" + f, self.b, self.p)[0]
        self.p += struct.calcsize(f)
        return v

    def raw(self):
        n = self.u("H")
        self.p += n
        return self.b[self.p - n:self.p].decode()

    def s(self):
        return self.strings[self.u("H")]

    def val(self):
        t = self.u("B")
        return [lambda: None, lambda: Ident(self.s()), self.s, lambda: self.u("i"),
                lambda: self.u("f"), lambda: bool(self.u("B"))][t]()

    def func(self):
        ret = self.s()
        self.s(), self.u("I"), self.u("B")
        params = [(self.s().lower(), self.s()) for _ in range(self.u("H"))]
        local = [(self.s().lower(), self.s()) for _ in range(self.u("H"))]
        code = []
        for _ in range(self.u("H")):
            op = self.u("B")
            a = [self.val() for _ in range(ARGS[op])]
            if op in (23, 24, 25):
                a.append([self.val() for _ in range(self.val())])
            code.append((op, a))
        return ret, params, local, code


def default(t):
    return {"int": 0, "float": 0.0, "bool": False, "string": ""}.get(t.lower())


def cast(v, t):
    t = t.lower()
    if t == "int":
        return int(v)
    if t == "float":
        return float(v)
    if t == "bool":
        return bool(v)
    if t == "string":
        return "%f" % v if isinstance(v, float) else str(v)
    return v


def f32(v):
    """The game stores and computes floats in 32 bits."""
    return struct.unpack("f", struct.pack("f", v))[0]


def check(v, t, where):
    if type(v) is float:
        v = f32(v)
    want = {"int": int, "float": float, "bool": bool, "string": str}.get(t.lower())
    if want and type(v) is not want:
        raise TypeError(f"{where}: {v!r} is not {t}")
    return v


class Script:
    """One script instance. `statics` maps (class, function) to Python callables."""

    def __init__(self, pex, statics, natives=None):
        self.pex, self.statics, self.natives = pex, statics, natives or {}
        self.v = {n: default(t) if d is None else d for n, (t, d) in pex.vars.items()}
        self.steps = 0

    def setprop(self, name, value):
        self.v[self.pex.props[name.lower()][2]] = value

    def getprop(self, name):
        return self.v[self.pex.props[name.lower()][2]]

    def call(self, name, *args):
        f = self.pex.funcs.get(name.lower())
        if f is None:
            return self.natives[name.lower()](*args)
        ret, params, local, code = f
        where = f"{self.pex.name}.{name}"
        assert len(args) == len(params), where
        types = dict(params + local)
        env = {n: check(a, t, where) for (n, t), a in zip(params, args)}
        env.update({n: default(t) for n, t in local})

        def get(x):
            if not isinstance(x, Ident):
                return x
            k = x.lower()
            if k == "self":
                return self
            return env[k] if k in env else self.v[k]

        def put(x, v):
            k = x.lower()
            if k == "::nonevar":
                return
            if k in env:
                env[k] = check(v, types[k], f"{where} {k}")
            else:
                self.v[k] = check(v, self.pex.vars[k][0], f"{where} {k}")

        def num(a, b, t):
            a, b = get(a), get(b)
            if type(a) is not t or type(b) is not t:
                raise TypeError(f"{where}: {a!r}, {b!r} should be {t.__name__}")
            return a, b

        pc = 0
        while pc < len(code):
            op, a = code[pc]
            self.steps += 1
            nxt = pc + 1
            if op == 0:
                pass
            elif op <= 9:
                t = int if op in (1, 3, 5, 7, 9) else float
                x, y = num(a[1], a[2], t)
                if op in (7, 8, 9) and y == 0:
                    raise ZeroDivisionError(where)
                put(a[0], x + y if op < 3 else x - y if op < 5 else x * y if op < 7
                    else int(x / y) if op == 7 else x / y if op == 8 else x - y * int(x / y))
            elif op == 10:
                put(a[0], not get(a[1]))
            elif op in (11, 12):
                put(a[0], -get(a[1]))
            elif op == 13:
                put(a[0], get(a[1]))
            elif op == 14:
                k = a[0].lower()
                put(a[0], cast(get(a[1]), types.get(k) or self.pex.vars[k][0]))
            elif op <= 19:
                x, y = get(a[1]), get(a[2])
                if op > 15 and type(x) is not type(y):
                    raise TypeError(f"{where}: comparing {x!r} and {y!r}")
                put(a[0], [x == y, None, None, None, None][0] if op == 15 else
                    x < y if op == 16 else x <= y if op == 17 else x > y if op == 18 else x >= y)
            elif op == 20:
                nxt = pc + a[0]
            elif op == 21:
                nxt = pc + a[1] if get(a[0]) else nxt
            elif op == 22:
                nxt = nxt if get(a[0]) else pc + a[1]
            elif op == 23:
                r = get(a[1]).call(a[0], *map(get, a[3]))
                put(a[2], r)
            elif op == 25:
                r = self.statics[a[0].lower(), a[1].lower()](*map(get, a[3]))
                put(a[2], r)
            elif op == 26:
                return get(a[0])
            elif op == 27:
                put(a[0], check(get(a[1]), "string", where) + check(get(a[2]), "string", where))
            elif op == 28:
                put(a[2], get(a[1]).getprop(a[0]))
            elif op == 30:
                t = (types.get(a[0].lower()) or self.pex.vars[a[0].lower()][0])[:-2]
                put(a[0], [default(t)] * get(a[1]))
            elif op == 31:
                put(a[0], len(get(a[1])))
            elif op == 34:
                arr, x, start = get(a[0]), get(a[2]), get(a[3])
                put(a[1], next((i for i in range(start, len(arr)) if arr[i] == x), -1))
            elif op in (32, 33):
                arr, i = get(a[1] if op == 32 else a[0]), get(a[2] if op == 32 else a[1])
                if arr is None or not 0 <= i < len(arr):
                    raise IndexError(f"{where}: index {i}")
                if op == 32:
                    put(a[0], arr[i])
                else:
                    v = get(a[2])
                    if type(arr[i]) in (int, float, bool, str) and type(arr[i]) is not type(v):
                        raise TypeError(f"{where}: storing {v!r} over {arr[i]!r}")
                    arr[i] = v
            else:
                raise NotImplementedError(op)
            pc = nxt
        return None
