"""Rúbricas por capacidad. Las respuestas con explicaciones numéricas se revisan aparte."""
import ast
import functools
import json
import re
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

NUMBER = r"[+-]?(?:\d+\s*/\s*\d+|\d+(?:[.,]\d+)?)"
# Dimensión física y factor respecto a la unidad base de cada grupo.
GROUPS = {
    "longitud": {"m":1, "metro":1, "metros":1, "cm":"1/100", "centímetros":"1/100", "km":1000, "kilómetros":1000},
    "volumen": {"l":1, "L":1, "litros":1, "ml":"1/1000", "mL":"1/1000", "mililitros":"1/1000"},
    "velocidad": {"km/h":1, "km/min":60, "m/s":"18/5", "m/min":"3/50"},
    "masa": {"kg":1, "g":"1/1000", "gramos":"1/1000"},
    "datos": {"MB":1, "GB":1000, "kB":"1/1000", "KB":"1/1000", "Mb":"1/8", "MiB":"16384/15625"},
    "moneda": {"€":1, "euros":1, "euro":1},
    "fraccion": {"1":1, "%":"1/100"},
}
UNITS = {u:(dim,Fraction(f)) for dim, tab in GROUPS.items() for u,f in tab.items()}


def equivalent(value, expected, unit):
    if unit == "hora":
        match = re.fullmatch(r"(\d|[01]\d|2[0-3]):([0-5]\d)", value.strip())
        return bool(match and f"{int(match[1]):02}:{match[2]}" == expected)
    match = re.fullmatch(rf"\s*({NUMBER})\s*([^\d.]*?)\s*\.?\s*", value)
    if not match:
        return False
    def ratio(s):
        return Fraction(re.sub(r"\s+", "", s).replace(",", "."))
    def measure(u):
        return UNITS.get(u, (u, Fraction(1)))
    src, dst = measure(match[2].strip() or unit), measure(unit)
    try:
        return src[0] == dst[0] and ratio(match[1])*src[1] == ratio(expected)*dst[1]
    except (ValueError, ZeroDivisionError):
        return False


def json_metrics(answer, expected):
    def reject(_):
        raise ValueError("Constante JSON no finita")
    def unique(pairs):
        obj = dict(pairs)
        if len(pairs) != len(obj):
            raise ValueError("Claves duplicadas")
        return obj
    def parse(text):
        return json.loads(text, parse_constant=reject)
    try:
        parse(answer)
        syntax = True
    except ValueError:
        syntax = False
    fence = re.fullmatch(r"\s*\x60{3}(?:json)?[ \t]*\n(.*?)\n\x60{3}\s*", answer, re.S | re.I)
    try:
        parsed = json.loads(fence[1] if fence else answer, parse_constant=reject, object_pairs_hook=unique)
        def same(x, y):
            if isinstance(y, dict):
                return isinstance(x, dict) and x.keys()==y.keys() and all(same(x[k],v) for k,v in y.items())
            if isinstance(y, list):
                return isinstance(x, list) and len(x)==len(y) and all(same(a,b) for a,b in zip(x,y))
            if type(y) in (int,float):
                return type(x) in (int,float) and x==y
            return type(x) is type(y) and x==y
        content = same(parsed, expected)
    except ValueError:
        content = False
    return {"sintaxis": syntax, "contenido": content}


def source(answer):
    blocks = re.findall(r"^\x60{3}(?:python|py|javascript|js|kotlin|kt)?[ \t]*\n(.*?)^\x60{3}[ \t]*$", answer, re.M | re.S)
    return answer.strip() if not blocks else blocks[0].strip() if len(set(blocks))==1 else ""


def safe_expr(expr, names):
    if len(expr)>160:
        return False
    try:
        tree = ast.parse(expr, mode="eval")
    except (ValueError, SyntaxError):
        return False
    allowed = (ast.Expression,ast.BinOp,ast.UnaryOp,ast.Compare,ast.Add,ast.Sub,ast.Mult,ast.Mod,
               ast.Div,ast.FloorDiv,ast.Pow,ast.USub,ast.UAdd,ast.Eq,ast.NotEq,ast.Lt,ast.LtE,ast.Gt,ast.GtE,ast.Name,ast.Load,ast.Constant)
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            if (not isinstance(node.right, ast.Constant) or type(node.right.value) is not int
                    or not 0 <= node.right.value <= 4 or any(isinstance(child, ast.Pow) for child in ast.walk(node.left))):
                return False
    return all(isinstance(n, allowed) and (not isinstance(n,ast.Name) or n.id in names)
               and (not isinstance(n,ast.Constant) or type(n.value) is int and abs(n.value)<=10000)
               for n in ast.walk(tree))


def function(answer, spec):
    return _run(source(answer), json.dumps(spec, sort_keys=True))


@functools.lru_cache(maxsize=1024)
def _run(code, specification):
    spec = json.loads(specification)
    name, lang, tests = spec["name"], spec["language"], spec["tests"]
    if not re.fullmatch(r"[a-zA-Z_]\w*", name) or not code or len(code)>3000:
        return False
    expected = [y for xs,y in tests]
    if lang == "python":
        try:
            tree = ast.parse(code)
            for fn in tree.body:
                if not isinstance(fn,ast.FunctionDef) or fn.name!=name or fn.decorator_list or fn.returns or fn.type_params:
                    return False
                args = fn.args
                names = [a.arg for a in args.args]
                if (len(names)!=len(spec["args"]) or any(a.annotation for a in args.args) or args.defaults or
                    args.vararg or args.kwarg or args.kwonlyargs or args.posonlyargs or
                    len(fn.body)!=1 or not isinstance(fn.body[0],ast.Return) or not fn.body[0].value or
                    not safe_expr(ast.unparse(fn.body[0].value),names)):
                    return False
            ns = {"__builtins__":{}}
            exec(compile(tree,"<funcion>","exec"),ns)
            values = [ns[name](*xs) for xs,_ in tests]
        except (SyntaxError, ValueError, KeyError, ArithmeticError, TypeError):
            return False
    else:
        ident = r"[a-zA-Z_][a-zA-Z_0-9]*"
        if lang == "kotlin":
            pattern = rf"fun\s+{name}\s*\(([^()]*)\)\s*(?::\s*Int\s*)?(?:=\s*([^;{{}}\n]+)|\{{\s*return\s+([^;{{}}\n]+);?\s*\}})"
        elif lang == "javascript":
            pattern = rf"(?:function\s+{name}\s*\(([^()]*)\)\s*\{{\s*return\s+([^;{{}}\n]+);?\s*\}}|(?:const|let)\s+{name}\s*=\s*\(([^()]*)\)\s*=>\s*([^;{{}}\n]+));?"
        else:
            raise ValueError(lang)
        m = re.fullmatch(pattern,code)
        if not m:
            return False
        if lang=="javascript":
            params, expr = (m[1],m[2]) if m[1] is not None else (m[3],m[4])
        else:
            params, expr = m[1], m[2] or m[3]
        raw = [s.strip() for s in params.split(",")]
        form = rf"({ident})\s*:\s*Int" if lang=="kotlin" else rf"({ident})"
        parsed = [re.fullmatch(form,s) for s in raw]
        if len(parsed)!=len(spec["args"]) or not all(parsed):
            return False
        names = [p[1] for p in parsed]
        expr = expr.strip()
        if (len(set(names))!=len(names) or not re.fullmatch(r"[a-zA-Z_0-9 ()+*/%!=<> \t-]+",expr) or
            not safe_expr(expr.replace("!==","!=").replace("===","=="),names)):
            return False
        calls = [name+"("+",".join(map(str,xs))+")" for xs,_ in tests]
        try:
            if lang=="javascript":
                run=subprocess.run(["node","-e",code+"\nconsole.log(JSON.stringify(["+",".join(calls)+"]));"],capture_output=True,text=True,timeout=6)
                if run.returncode:
                    return False
                values=json.loads(run.stdout)
            else:
                with tempfile.TemporaryDirectory() as d:
                    p=Path(d)/"Check.kt"
                    p.write_text(code+"\nfun main(){\n"+"\n".join("println("+c+")" for c in calls)+"\n}")
                    compiled=subprocess.run(["kotlinc",str(p),"-d",d],capture_output=True,timeout=45)
                    if compiled.returncode:
                        return False
                    run=subprocess.run(["kotlin","-cp",d,"CheckKt"],capture_output=True,text=True,timeout=8)
                    return run.returncode==0 and run.stdout.splitlines()==[str(x) for x in expected]
        except (ValueError,subprocess.TimeoutExpired):
            return False
    return len(values)==len(expected) and all(type(x) is type(y) and x==y for x,y in zip(values,expected))
