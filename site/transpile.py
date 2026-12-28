"""Converts engine.py, home.py and rig.py to JavaScript, so the desktop and the site share one engine.

Not a general-purpose converter: it only knows the Python used in these files and
stops at anything it does not recognise instead of silently skipping it.
"""
import ast

PRELUDE = r"""
const $T = v => Array.isArray(v) ? v.length > 0 : v && v.constructor === Object ? Object.keys(v).length > 0 : !!v;
const $eq = (a, b) => Array.isArray(a) && Array.isArray(b) ? a.length === b.length && a.every((v, i) => $eq(v, b[i])) : a === b;
const $it = x => x.constructor === Object ? Object.keys(x) : x;
const $in = (k, c) => c.constructor === Object ? k in c : c.includes(k);
const $mod = (a, b) => ((a % b) + b) % b;
const $range = n => Array.from({length: n}, (_, i) => i);
const $enum = x => $it(x).map((v, i) => [i, v]);
const $len = x => $it(x).length;
const $sum = a => a.reduce((x, y) => x + y, 0);
const $get = (o, k, d) => k in o ? o[k] : d;
const $upd = (o, x) => Object.assign(o, Array.isArray(x) ? Object.fromEntries(x) : x);
const $setd = (o, k, v) => k in o ? o[k] : (o[k] = v);
const $sign = (a, b) => b < 0 || Object.is(b, -0) ? -Math.abs(a) : Math.abs(a);
class $Random { random() { return Math.random(); } uniform(a, b) { return a + (b - a) * this.random(); } }
"""
MATH = {"pi": "Math.PI", "tau": "(2 * Math.PI)", "copysign": "$sign"}
RESERVED = {"new", "in", "with", "default", "var", "let", "function", "this", "delete", "do", "switch", "case"}
OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.Pow: "**", ast.BitAnd: "&", ast.BitOr: "|"}
CMP = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
LISTS = {"prims", "thighs", "shins", "paws"}          # lists that rig.py accumulates


class Js(ast.NodeVisitor):
    def __init__(self, classes=()):
        self.classes = set(classes)
        self.names = []

    def generic_visit(self, n):
        raise SyntaxError(f"transpile.py does not know this: {type(n).__name__} (line {getattr(n, 'lineno', '?')})")

    # -- expressions
    def e(self, n):
        return self.visit(n)

    def id(self, s):
        return s + "_" if s in RESERVED else s

    def truth(self, n):
        if isinstance(n, ast.BoolOp):
            return "(" + (" && " if isinstance(n.op, ast.And) else " || ").join(self.truth(v) for v in n.values) + ")"
        if isinstance(n, (ast.Compare, ast.Constant)) or isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            return self.e(n)
        return f"$T({self.e(n)})"

    def visit_Constant(self, n):
        v = n.value
        if v is None or isinstance(v, bool):
            return {None: "null", True: "true", False: "false"}[v]
        return ascii(v) if isinstance(v, str) else repr(v)

    def visit_Name(self, n):
        return self.id(n.id)

    def visit_Attribute(self, n):
        if isinstance(n.value, ast.Name) and n.value.id == "math":
            return MATH.get(n.attr, "Math." + n.attr)
        return f"{self.e(n.value)}.{n.attr}"

    def visit_Subscript(self, n):
        i = n.slice
        if isinstance(i, ast.UnaryOp):
            return f"{self.e(n.value)}.at({self.e(i)})"
        return f"{self.e(n.value)}[{self.e(i)}]"

    def visit_List(self, n):
        return "[" + ", ".join(map(self.e, n.elts)) + "]"

    visit_Tuple = visit_List

    def visit_Starred(self, n):
        return "..." + self.e(n.value)

    def visit_Dict(self, n):
        return "({" + ", ".join(f"[{self.e(k)}]: {self.e(v)}" if k else f"...{self.e(v)}"
                                for k, v in zip(n.keys, n.values)) + "})"

    def visit_BinOp(self, n):
        a, b = self.e(n.left), self.e(n.right)
        if isinstance(n.op, ast.Mod):
            return f"$mod({a}, {b})"
        listy = lambda x: isinstance(x, (ast.List, ast.ListComp)) or isinstance(x, ast.Name) and x.id in LISTS \
            or isinstance(x, ast.BinOp) and listy(x.left)
        if isinstance(n.op, ast.Add) and (listy(n.left) or listy(n.right)):
            return f"[...{a}, ...{b}]"
        return f"({a} {OPS[type(n.op)]} {b})"

    def visit_UnaryOp(self, n):
        if isinstance(n.op, ast.Not):
            return "!" + self.truth(n.operand)
        return {ast.USub: "(-", ast.Invert: "(~"}[type(n.op)] + self.e(n.operand) + ")"

    def visit_BoolOp(self, n):
        return "(" + (" && " if isinstance(n.op, ast.And) else " || ").join(map(self.e, n.values)) + ")"

    def visit_Compare(self, n):
        out, left = [], n.left
        for op, right in zip(n.ops, n.comparators):
            a, b = self.e(left), self.e(right)
            const = isinstance(left, ast.Constant) or isinstance(right, ast.Constant)
            if type(op) in CMP:
                out.append(f"{a} {CMP[type(op)]} {b}")
            elif isinstance(op, (ast.Is, ast.IsNot)):
                out.append(f"{a} {'==' if isinstance(op, ast.Is) else '!='} {b}")
            elif isinstance(op, (ast.Eq, ast.NotEq)):
                no = "" if isinstance(op, ast.Eq) else "!"
                out.append(f"{a} {no or '='}== {b}" if const else f"{no}$eq({a}, {b})")
            else:
                out.append(f"{'!' if isinstance(op, ast.NotIn) else ''}$in({a}, {b})")
            left = right
        return "(" + " && ".join(out) + ")"

    def visit_IfExp(self, n):
        return f"({self.truth(n.test)} ? {self.e(n.body)} : {self.e(n.orelse)})"

    def comp(self, n, body):
        g, = n.generators
        t, src = self.e(g.target), f"$it({self.e(g.iter)})"
        for c in g.ifs:
            src += f".filter(({t}) => {self.truth(c)})"
        return f"{src}.map(({t}) => {body})"

    def visit_ListComp(self, n):
        return self.comp(n, self.e(n.elt))

    visit_GeneratorExp = visit_ListComp

    def visit_DictComp(self, n):
        return f"Object.fromEntries({self.comp(n, f'[{self.e(n.key)}, {self.e(n.value)}]')})"

    def kwargs(self, ks):
        return "{" + ", ".join(f"{k.arg}: {self.e(k.value)}" if k.arg else f"...{self.e(k.value)}" for k in ks) + "}"

    def visit_Call(self, n):
        f, args = n.func, [self.e(a) for a in n.args]
        a = ", ".join(args)
        if isinstance(f, ast.Name):
            k = f.id
            if k == "dict":
                return f"({self.kwargs(n.keywords)})" if n.keywords else f"({{...{a}}})"
            simple = {"min": "Math.min", "max": "Math.max", "abs": "Math.abs", "range": "$range", "enumerate": "$enum", "sum": "$sum", "len": "$len"}
            if k in simple:
                return f"{simple[k]}({a})"
            if k == "list":
                return f"[...$it({a})]"
            if k == "getattr":
                return f"{args[0]}[{args[1]}]"
            if k == "setattr":
                return f"({args[0]}[{args[1]}] = {args[2]})"
            if n.keywords:
                assert not args, "positional and keyword arguments mixed"
                a = self.kwargs(n.keywords)
            return f"{'new ' if k in self.classes else ''}{self.id(k)}({a})"
        o, m = self.e(f.value), f.attr
        if m == "Random":
            return "new $Random()"
        if m == "fromkeys":
            return f"Object.fromEntries({args[0]}.map(k => [k, {args[1]}]))"
        if m == "update" and o != "self":
            return f"$upd({o}, {self.kwargs(n.keywords) if n.keywords else a})"
        table = {"get": f"$get({o}, {a})", "items": f"Object.entries({o})", "setdefault": f"$setd({o}, {a})", "append": f"{o}.push({a})"}
        assert not n.keywords, f"line {n.lineno}"
        return table.get(m) or f"{self.e(f)}({a})"

    # -- statements
    def body(self, stmts):
        return "{\n" + "".join(self.visit(s) for s in stmts) + "}\n"

    def visit_Expr(self, n):
        return "" if isinstance(n.value, ast.Constant) else self.e(n.value) + ";\n"

    def visit_Pass(self, n):
        return ""

    def visit_Break(self, n):
        return "break;\n"

    def visit_Return(self, n):
        return f"return {self.e(n.value) if n.value else ''};\n"

    def visit_Assign(self, n):
        return " = ".join([self.e(t) for t in n.targets] + [self.e(n.value)]) + ";\n"

    def visit_AugAssign(self, n):
        if isinstance(n.target, ast.Name) and n.target.id in LISTS:
            return f"{n.target.id}.push(...{self.e(n.value)});\n"
        return f"{self.e(n.target)} {OPS[type(n.op)]}= {self.e(n.value)};\n"

    def visit_Delete(self, n):
        return "".join(f"delete {self.e(t)};\n" for t in n.targets)

    def visit_If(self, n):
        s = f"if ({self.truth(n.test)}) {self.body(n.body)}"
        return s + (f"else {self.body(n.orelse)}" if n.orelse else "")

    def visit_For(self, n):
        return f"for ({self.e(n.target)} of $it({self.e(n.iter)})) {self.body(n.body)}"

    def visit_FunctionDef(self, n, method=False):
        a = n.args
        names = [x.arg for x in a.args]
        pad = [None] * (len(names) - len(a.defaults)) + a.defaults
        ps = [self.id(x) + (f" = {self.e(d)}" if d else "") for x, d in zip(names, pad)]
        if a.kwarg:
            ps.append(f"{a.kwarg.arg} = {{}}")
        local = set()

        def walk(s):
            for c in ast.iter_child_nodes(s):
                if isinstance(c, ast.FunctionDef):
                    continue
                if isinstance(c, (ast.ListComp, ast.GeneratorExp, ast.DictComp)):
                    continue
                if isinstance(c, ast.Name) and isinstance(c.ctx, ast.Store):
                    local.add(self.id(c.id))
                walk(c)
        for s in n.body:
            walk(ast.Module([s], []))
        local -= {self.id(x) for x in names}
        head = f"let {', '.join(sorted(local))};\n" if local else ""
        if method:
            ps, head = ps[1:], "const self = this;\n" + head
        inner = "{\n" + head + self.body(n.body)[2:]
        if not method:
            return f"function {n.name}({', '.join(ps)}) {inner}"
        if any(isinstance(d, ast.Name) and d.id == "property" for d in n.decorator_list):
            return f"get {n.name}() {inner}"
        return f"{'constructor' if n.name == '__init__' else n.name}({', '.join(ps)}) {inner}"

    def visit_ClassDef(self, n):
        return f"class {n.name} {{\n" + "".join(self.visit_FunctionDef(s, True) for s in n.body
                                                if isinstance(s, ast.FunctionDef)) + "}\n"

    def module(self, tree):
        out = []
        for s in tree.body:
            if isinstance(s, (ast.Import, ast.ImportFrom)):
                continue
            if isinstance(s, ast.ClassDef):
                self.classes.add(s.name)
            out.append(("const " if isinstance(s, ast.Assign) else "") + self.visit(s))
        return "".join(out)


def convert(*paths):
    js, out = Js(), [PRELUDE]
    for p in paths:
        with open(p, encoding="utf-8") as f:
            out.append(js.module(ast.parse(f.read())))
    return "(function (root) {\n\"use strict\";" + "\n".join(out) + \
        "\nroot.Engine = {Cat, Home, Yarn, furnish, layers, build, feet, kind_of, ease, clamp, lerp, ramp, wrap, Spring};\n})(typeof window === 'undefined' ? globalThis : window);\n"


def shader(path):
    """Adapts the Qt shader to WebGL 2: separate uniforms instead of one block."""
    import re
    with open(path, encoding="utf-8") as f:
        s = f.read()
    i = s.index("layout(std140")
    j = s.index("};", i)
    fields = re.sub(r"//.*", "", s[s.index("{", i) + 1:j])
    decl = "\n".join("uniform " + x.strip() + ";" for x in fields.split(";") if x.strip() and "qt_" not in x)
    s = s[:i] + decl + s[j + 2:]
    s = s.replace("#version 440", "#version 300 es\nprecision highp float;\nprecision highp int;")
    s = s.replace("layout(location = 0) in vec2", "in vec2").replace("layout(location = 0) out", "out").replace(" * qt_Opacity", "")
    return s
