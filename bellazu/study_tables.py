"""Tablas de ingresos (NOI y flujo): motor puro, sin Streamlit (2026-12-16).

Formulas (RE BIZ #18 diapositivas 23-25 y 28, RISK diapositivas 62 y 67):
  Ingreso efectivo = potencial - vacancias;  GOI = efectivo + otros ingresos;  NOI = GOI - gastos - reservas;
  Flujo antes de impuestos = NOI - servicio de la deuda;  ROI = NOI / precio;
  extras: cash-on-cash = flujo / efectivo invertido;  retorno sobre el capital = flujo / (valor actual - prestamo).
Los ejercicios (con sus numeros) viven en el catalogo cifrado: cat["tablas"] (los construye tools/study_tablas.py).
Aqui solo hay el motor: filas, ecuaciones, plan de solucion, lectura del numero que escribe el usuario, revision y pasos.
"""
from __future__ import annotations

import re
from decimal import Decimal as D, InvalidOperation

KIND = "tabla"                       # clase de intento en study.RUN_KINDS
CELL_SEP = "."                       # id de celda = "<ejercicio>.<fila>"
PCT_TOL = D("0.05")                  # el ROI se acepta con +/- 0.05 puntos

# clave: (signo en la tabla, espanol, ingles, nombre corto para los pasos, es porcentaje)
ROWS = {
    "POT": ("", "Ingreso potencial de alquileres", "Potential rental income", "Potencial", False),
    "VAC": ("−", "Pérdidas por vacancias y cobros", "Vacancy and collection loss", "Vacancias", False),
    "EFE": ("=", "Ingreso efectivo por alquiler", "Effective rental income", "Efectivo", False),
    "OTR": ("+", "Otros ingresos", "Other income", "Otros ingresos", False),
    "GOI": ("=", "Ingreso operativo bruto", "GOI – Gross operating income", "GOI", False),
    "GAS": ("−", "Gastos operativos", "Operating expenses", "Gastos", False),
    "RES": ("−", "Reservas", "Reserves", "Reservas", False),
    "NOI": ("=", "Ingreso operativo neto", "NOI – Net operating income", "NOI", False),
    "DEU": ("−", "Servicio de la deuda (principal e intereses)", "Debt service", "Deuda", False),
    "FLU": ("=", "Flujo de caja antes de impuestos", "Pre-tax cash flow", "Flujo", False),
    "PRE": ("", "Precio de compra", "Price", "Precio", False),
    "ROI": ("=", "Retorno sobre la inversión", "ROI – Return on investment", "ROI", True),
    "EFI": ("", "Efectivo invertido", "Cash invested", "Efectivo invertido", False),
    "COC": ("=", "Retorno sobre efectivo", "Cash-on-cash return", "Cash-on-cash", True),
    "VAL": ("", "Valor actual", "Current value", "Valor actual", False),
    "PRS": ("−", "Préstamo", "Loan", "Préstamo", False),
    "CAP": ("=", "Capital (valor actual − préstamo)", "Equity", "Capital", False),
    "ROE": ("=", "Retorno sobre el capital", "Return on equity", "Retorno s/ capital", True),
}
BASE_ROWS = ["POT", "VAC", "EFE", "OTR", "GOI", "GAS", "RES", "NOI", "DEU", "FLU"]

# ecuaciones lineales: resultado = suma de (signo * fila)
LINEAR = [
    ("EFE", [(1, "POT"), (-1, "VAC")]),
    ("GOI", [(1, "EFE"), (1, "OTR")]),
    ("NOI", [(1, "GOI"), (-1, "GAS"), (-1, "RES")]),
    ("FLU", [(1, "NOI"), (-1, "DEU")]),
    ("CAP", [(1, "VAL"), (-1, "PRS")]),
]
# razones (en %): resultado = numerador / denominador * 100
RATIOS = [("ROI", "NOI", "PRE"), ("COC", "FLU", "EFI"), ("ROE", "FLU", "CAP")]

TRUCO_LINES = [
    "P − V = E  (Potencial − Vacancias = Efectivo)",
    "+ O = GOI  (+ Otros ingresos = Ingreso operativo bruto)",
    "− G − R = NOI  (− Gastos − Reservas = Ingreso operativo neto)",
    "− Deuda = Flujo  (la deuda se resta DESPUÉS del NOI)",
    "ROI = NOI ÷ Precio  (en %)",
]


def label(key, es=True):
    """'Ingreso operativo bruto (GOI – Gross operating income)': el término en inglés entre paréntesis al lado del español."""
    _s, e, n, _short, _p = ROWS[key]
    return f"{e} ({n})" if es else f"{n} ({e})"


def is_pct(key):
    return ROWS[key][4]


def cell_id(ex_id, key):
    return f"{ex_id}{CELL_SEP}{key}"


def split_cell(cid):
    ex, _, key = str(cid).partition(CELL_SEP)
    return ex, key


# ------------------------------------------------------------------ numeros
def parse_num(text, pct=False):
    """Lee lo que escribe el usuario: '29,300', '$29300', '29.300', '(4,000)', '-4000', '8%', '6,5' -> Decimal, o None."""
    s = str(text or "").strip().replace("$", "").replace(" ", "").replace("\u2212", "-").replace("\u2013", "-")
    if not s:
        return None
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg, s = True, s[1:-1]
    if s.endswith("%"):
        s = s[:-1]
    if s.startswith("-"):
        neg, s = True, s[1:]
    elif s.startswith("+"):
        s = s[1:]
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    elif not pct and re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    elif pct and re.fullmatch(r"\d+,\d{1,2}", s):
        s = s.replace(",", ".")
    elif not re.fullmatch(r"\d+(\.\d+)?", s):
        return None
    try:
        v = D(s)
    except InvalidOperation:
        return None
    return -v if neg else v


def check(key, text, expected):
    """None = vacío; True = bien; False = mal (también si no se entiende el número)."""
    if not str(text or "").strip():
        return None
    v = parse_num(text, is_pct(key))
    if v is None:
        return False
    exp = D(str(expected))
    if is_pct(key):
        return abs(v - exp) <= PCT_TOL
    return v == exp


def fmt(key, v):
    v = D(str(v))
    if is_pct(key):
        return f"{int(v)}%" if v == v.to_integral() else f"{v.normalize():f}%"
    n = int(v)
    return f"−${abs(n):,}" if n < 0 else f"${n:,}"


def plain(key, v):
    """Número sin $ para los pasos."""
    v = D(str(v))
    if is_pct(key):
        return fmt(key, v)
    n = int(v)
    return f"−{abs(n):,}" if n < 0 else f"{n:,}"


# ------------------------------------------------------------------ plan de solucion
def _eqs(rows):
    """Ecuaciones cuyas filas están todas en el ejercicio."""
    out = []
    for res, terms in LINEAR:
        if res in rows and all(k in rows for _s, k in terms):
            out.append(("lin", res, terms))
    for res, num, den in RATIOS:
        if res in rows and num in rows and den in rows:
            out.append(("ratio", res, (num, den)))
    return out


def _eq_vars(eq):
    kind, res, t = eq
    return [res] + ([k for _s, k in t] if kind == "lin" else list(t))


def plan(ex):
    """{fila_oculta: ('story'|'fwd'|'back', ecuación|None)}. Falla si algún campo no se puede sacar con los datos de la tabla
    (así cada ejercicio tiene respuesta única que se calcula paso a paso)."""
    rows = list(ex["rows"])
    inputs = list(ex["inputs"])
    eqs = _eqs(rows)
    known = set(rows) - set(inputs)
    out = {}
    if ex.get("word"):                       # problema con texto: los datos base salen del enunciado
        results = {e[1] for e in eqs}
        for k in inputs:
            if k not in results:
                out[k] = ("story", None)
                known.add(k)
    progress = True
    while progress:
        progress = False
        for eq in eqs:
            unk = [v for v in _eq_vars(eq) if v not in known]
            if len(unk) == 1 and unk[0] in inputs:
                v = unk[0]
                out[v] = ("fwd" if v == eq[1] else "back", eq)
                known.add(v)
                progress = True
    missing = [k for k in inputs if k not in out]
    if missing:
        raise ValueError(f"{ex.get('id')}: no se puede calcular {missing} con los datos dados")
    return out


def holds(vals, rows):
    """True si todas las ecuaciones de las filas presentes se cumplen con esos valores."""
    for kind, res, t in _eqs(list(rows)):
        if kind == "lin":
            if sum(s * D(str(vals[k])) for s, k in t) != D(str(vals[res])):
                return False
        else:
            num, den = t
            if abs(D(str(vals[num])) / D(str(vals[den])) * 100 - D(str(vals[res]))) > PCT_TOL:
                return False
    return True


# ------------------------------------------------------------------ pasos ("Ver paso")
def _expr(terms, vals, numeric):
    """[(signo, fila)] -> 'A − B − C' (positivos primero)."""
    ts = sorted(terms, key=lambda t: t[0] < 0)
    parts = []
    for i, (s, k) in enumerate(ts):
        txt = plain(k, vals[k]) if numeric else ROWS[k][3]
        parts.append(txt if i == 0 else (" + " if s > 0 else " − ") + txt)
    return "".join(parts)


def _back_terms(res, terms, x):
    sx = next(s for s, k in terms if k == x)
    rest = [(s, k) for s, k in terms if k != x]
    if sx > 0:
        return [(1, res)] + [(-s, k) for s, k in rest]
    return rest + [(-1, res)]


def step(ex, key):
    """Explicación en español sencillo de una fila oculta (con los números del ejercicio)."""
    vals = ex["vals"]
    kind, eq = plan(ex)[key]
    short = ROWS[key][3]
    ans = fmt(key, vals[key])
    if kind == "story":
        note = (ex.get("notes") or {}).get(key)
        base = f"Es un dato del problema: **{ans}**. " + (note or f"Búscalo en el texto: «{ROWS[key][1].lower()}».")
        return base
    out = []
    ekind, res, t = eq
    if ekind == "lin":
        if kind == "fwd":
            out.append(f"**{short}** = {_expr(t, {k: vals[k] for k in vals}, False)} → "
                       f"{_expr(t, vals, True)} = **{ans}**.")
        else:
            bt = _back_terms(res, t, key)
            fwd = f"{ROWS[res][3]} = {_expr(t, vals, False)}"
            out.append(f"Trabaja hacia atrás: **{short}** = {_expr(bt, vals, False)} → {_expr(bt, vals, True)} = **{ans}**.")
            out.append(f"(Porque {fwd}.)")
    else:
        num, den = t
        r = D(str(vals[res])) / 100
        if kind == "fwd":
            out.append(f"**{short}** = {ROWS[num][3]} ÷ {ROWS[den][3]} → {plain(num, vals[num])} ÷ {plain(den, vals[den])} "
                       f"= {r:f} → ×100 = **{ans}**. Escríbelo en % (por ejemplo 8, no 0.08).")
        elif key == den:
            out.append(f"Trabaja hacia atrás: **{short}** = {ROWS[num][3]} ÷ {ROWS[res][3]} → {plain(num, vals[num])} ÷ {r:f} = **{ans}**. "
                       f"(Porque {ROWS[res][3]} = {ROWS[num][3]} ÷ {ROWS[den][3]}.)")
        else:
            out.append(f"Trabaja hacia atrás: **{short}** = {ROWS[den][3]} × {ROWS[res][3]} → {plain(den, vals[den])} × {r:f} = **{ans}**.")
    out.extend(_warnings(ex, key, kind))
    note = (ex.get("notes") or {}).get(key)
    if note:
        out.append(note)
    return "  \n".join(out)


def _warnings(ex, key, kind):
    """Errores comunes, calculados con los números del ejercicio."""
    v = ex["vals"]
    w = []
    if key == "NOI" and kind == "fwd":
        w.append("⚠ Se restan los gastos **y las reservas**. La deuda NO entra en el NOI: se resta después para sacar el flujo.")
        if "GAS" in v and "RES" in v and "GOI" in v and "DEU" in v:
            a = int(v["GOI"]) - int(v["GAS"])
            b = int(v["NOI"]) - int(v["DEU"])
            if a != int(v["NOI"]):
                w.append(f"Si te dio {plain('NOI', a)}: olvidaste restar las reservas. Si te dio {plain('NOI', b)}: restaste la deuda (eso es el flujo, no el NOI).")
    if key == "FLU" and kind == "fwd":
        w.append("⚠ Aquí sí se resta el servicio de la deuda (principal + intereses). Si sale negativo, la propiedad pierde efectivo ese año.")
    if key == "ROI" and kind == "fwd" and "FLU" in v and "PRE" in v and int(v["FLU"]) != int(v["NOI"]):
        wrong = D(int(v["FLU"])) / D(int(v["PRE"])) * 100
        w.append(f"⚠ El ROI usa el **NOI**, no el flujo (con el flujo saldría {fmt('ROI', round(wrong, 1))}, que está mal).")
    if key == "GOI" and kind == "back":
        w.append("Recuerda: GOI − Gastos − Reservas = NOI, así que para volver al GOI se SUMAN los gastos y las reservas.")
    return w


# ------------------------------------------------------------------ catálogo / intentos
def exercises(cat):
    return list((cat or {}).get("tablas") or [])


def by_id(cat, ex_id):
    return next((e for e in exercises(cat) if e.get("id") == ex_id), None)


def all_cell_ids(cat):
    return [cell_id(e["id"], k) for e in exercises(cat) for k in e["inputs"]]


def grade_cell(cat, cid, text):
    """(None|True|False, respuesta correcta formateada) de una celda por su id. (None, '') si la celda ya no existe."""
    ex_id, key = split_cell(cid)
    ex = by_id(cat, ex_id)
    if not ex or key not in (ex.get("vals") or {}):
        return None, ""
    return check(key, text, ex["vals"][key]), fmt(key, ex["vals"][key])


def attempt_score(cat, a):
    """(contestadas, correctas, total) de un intento de tablas."""
    ids = a.get("ids") or []
    ans = a.get("answers") or {}
    answered = sum(1 for c in ids if str(ans.get(c) or "").strip())
    ok = sum(1 for c in ids if grade_cell(cat, c, ans.get(c))[0] is True)
    return answered, ok, len(ids)


def exercise_score(ex, answers):
    """(contestadas, correctas, total) de un ejercicio con las respuestas de un intento."""
    n = ok = 0
    for k in ex["inputs"]:
        t = (answers or {}).get(cell_id(ex["id"], k)) or ""
        if str(t).strip():
            n += 1
            ok += 1 if check(k, t, ex["vals"][k]) else 0
    return n, ok, len(ex["inputs"])
