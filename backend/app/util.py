"""Small helpers that reproduce JavaScript semantics where the original Node backend's output must be reproduced (the API contract)."""
import math
from datetime import datetime, UTC
from decimal import ROUND_HALF_UP, Decimal


def js_round(x: float) -> int:
    """Math.round: halves round toward +infinity (Python's round() is banker's rounding)."""
    return math.floor(x + 0.5)


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def r2(v):
    return js_round(v * 100) / 100 if is_num(v) else None


def num_out(v):
    """JSON-friendly number: whole floats print as ints (JS prints 5, not 5.0)."""
    return int(v) if isinstance(v, float) and v.is_integer() and abs(v) < 1e15 else v


def to_fixed(v: float, d: int) -> float:
    """Number(v.toFixed(d)): exact decimal rounding, ties away from zero (JavaScript semantics)."""
    return float(Decimal(v).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))


def js_round_to(v, d=4):
    return to_fixed(v, d) if is_num(v) else v


def parse_ms(s):
    """Date.parse for 'YYYY-MM-DD' and ISO-8601 strings (UTC). None when not parseable (JS NaN)."""
    if not isinstance(s, str):
        return None
    try:
        dt = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.timestamp() * 1000
    except ValueError:
        pass
    try:                                  # RFC 2822 / HTTP dates ("Fri, 11 Dec 2026 13:00:00 GMT"), as JavaScript's Date.parse accepts
        from email.utils import parsedate_to_datetime
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.timestamp() * 1000
    except (TypeError, ValueError):
        return None


def g(obj, *path):
    """Optional-chaining get: g(a, "b", "c") == a?.b?.c (None when any link is missing)."""
    cur = obj
    for p in path:
        if isinstance(cur, dict):
            cur = cur.get(p)
        elif isinstance(cur, (list, tuple)) and isinstance(p, int):
            cur = cur[p] if -len(cur) <= p < len(cur) else None
        else:
            return None
        if cur is None:
            return None
    return cur


def truthy(v) -> bool:
    """JavaScript truthiness for the values we handle."""
    return not (v is None or v is False or v == 0 or v == "" or (isinstance(v, float) and v != v))


def or_(*vals):
    """JS a || b || c (returns the last value when none is truthy)."""
    for v in vals[:-1]:
        if truthy(v):
            return v
    return vals[-1]


def iso_ms(ms: float) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def iso_now() -> str:
    return iso_ms(datetime.now(UTC).timestamp() * 1000)


def fixed_str(v: float, d: int) -> str:
    """(v).toFixed(d) as a string (exact decimal rounding, ties away from zero)."""
    return format(Decimal(v).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP), "f")


def fixed_loc(v: float, d: int) -> str:
    """Digits as Intl/toLocaleString produces them: round the shortest decimal representation half away from zero
    (differs from toFixed, which rounds the exact binary value)."""
    return format(Decimal(repr(float(v))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP), "f")


def js_num_str(x) -> str:
    """String(Number): shortest representation, integers without a decimal point."""
    if isinstance(x, bool):
        return str(x).lower()
    if isinstance(x, int):
        return str(x)
    if x != x:
        return "NaN"
    if x == int(x) and abs(x) < 1e21:
        return str(int(x))
    s = repr(float(x))
    if "e" in s:
        mant, exp = s.split("e")
        e = int(exp)
        if -7 <= e < 21:
            return format(Decimal(s), "f")
        return f"{mant}e{'+' if e > 0 else '-'}{abs(e)}"
    return s


def locale_num(v: float, max_frac: int = 3, indian: bool = False) -> str:
    """Number.prototype.toLocaleString("en-US" | "en-IN", {maximumFractionDigits}) for non-negative/negative finite numbers."""
    neg = v < 0 or str(v).startswith("-")
    s = fixed_loc(abs(v), max_frac)
    whole, _, frac = s.partition(".")
    frac = frac.rstrip("0")
    if indian and len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    else:
        whole = f"{int(whole):,}"
    return ("-" if neg else "") + whole + ("." + frac if frac else "")


class Signal:
    """Minimal AbortSignal: `aborted` is True once abort() was called."""

    def __init__(self):
        self.aborted = False

    def abort(self):
        self.aborted = True


def seq_sum(values) -> float:
    """Left-to-right float addition like JS reduce((a, b) => a + b, 0). (Python >= 3.12 sum() uses compensated summation and would differ in the last digit.)"""
    total = 0
    for v in values:
        total = total + v
    return total
