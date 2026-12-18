"""Output comparison modes. Pure functions: no database, no network."""
import math


def _lines(text: str) -> list[str]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines = [line.rstrip() for line in lines]
    while lines and lines[-1] == "":
        lines.pop()
    return lines


def _to_float(token: str):
    try:
        return float(token)
    except ValueError:
        return None


def _tokens_close(a: str, b: str, tolerance: float) -> bool:
    fa, fb = _to_float(a), _to_float(b)
    if fa is None or fb is None:
        return a == b
    if not (math.isfinite(fa) and math.isfinite(fb)):
        return a == b or fa == fb
    return math.isclose(fa, fb, rel_tol=tolerance, abs_tol=tolerance)


def outputs_match(actual: str, expected: str, mode: str = "ignore_trailing_ws",
                  tolerance: float = 1e-6) -> bool:
    if mode == "exact":
        return actual == expected
    if mode == "ignore_trailing_ws":
        return _lines(actual) == _lines(expected)
    if mode == "token":
        return actual.split() == expected.split()
    if mode == "float":
        a, e = actual.split(), expected.split()
        return len(a) == len(e) and all(_tokens_close(x, y, tolerance) for x, y in zip(a, e))
    raise ValueError(f"Unknown compare mode: {mode}")
