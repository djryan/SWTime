"""Shared WFF v2 expression parser and XML evaluation helpers for test suites."""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET

_TOKEN_RE = re.compile(
    r"\s*(?:"
    r"(?P<SOURCE>\[[A-Z0-9_.]+\])"
    r"|(?P<STRING>\"[^\"]*\")"
    r"|(?P<NUMBER>\d+(?:\.\d+)?)"
    r"|(?P<OP>==|!=|<=|>=|&&|\|\||[+\-*/%<>?:(),!])"
    r"|(?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)"
    r")"
)


class WffExprParser:
    """Strict recursive-descent evaluator for Watch Face Format v2 expressions.

    Supports short-circuit logical/ternary evaluation, string literals, ``null``,
    booleans (``true``/``false``/``TRUE``/``FALSE``), data-source tokens
    (``[MINUTE]``, ``[COMPLICATION.TEXT]``, etc.), and built-in WFF math
    functions (``clamp``, ``round``, ``floor``).
    """

    def __init__(self, expr: str, env: dict[str, object]) -> None:
        self.expr = expr
        self.env = env
        self.tokens: list[tuple[str, str]] = []
        pos = 0
        while pos < len(expr):
            if expr[pos].isspace():
                pos += 1
                continue
            m = _TOKEN_RE.match(expr, pos)
            if not m:
                raise SyntaxError(f"Unexpected token at {pos} in WFF expression: {expr!r}")
            kind = m.lastgroup
            assert kind is not None
            self.tokens.append((kind, m.group(kind)))
            pos = m.end()
        self.idx = 0

    def _peek(self) -> tuple[str, str] | None:
        return self.tokens[self.idx] if self.idx < len(self.tokens) else None

    def _consume(self, expected_val: str | None = None) -> tuple[str, str]:
        tok = self._peek()
        if tok is None:
            raise SyntaxError(f"Unexpected end of expression: {self.expr!r}")
        if expected_val is not None and tok[1] != expected_val:
            raise SyntaxError(
                f"Expected {expected_val!r}, got {tok[1]!r} in {self.expr!r}"
            )
        self.idx += 1
        return tok

    def parse(self) -> object:
        val = self._parse_ternary(True)
        if self._peek() is not None:
            raise SyntaxError(
                f"Trailing token {self._peek()!r} in WFF expression: {self.expr!r}"
            )
        return val

    def _parse_ternary(self, active: bool) -> object:
        cond = self._parse_or(active)
        if self._peek() == ("OP", "?"):
            self._consume("?")
            take_true = active and bool(cond)
            true_val = self._parse_ternary(take_true)
            self._consume(":")
            false_val = self._parse_ternary(active and not bool(cond))
            return true_val if take_true else false_val
        return cond

    def _parse_or(self, active: bool) -> object:
        left = self._parse_and(active)
        while self._peek() == ("OP", "||"):
            self._consume("||")
            right = self._parse_and(active and not bool(left))
            left = (bool(left) or bool(right)) if active else False
        return left

    def _parse_and(self, active: bool) -> object:
        left = self._parse_equality(active)
        while self._peek() == ("OP", "&&"):
            self._consume("&&")
            right = self._parse_equality(active and bool(left))
            left = (bool(left) and bool(right)) if active else False
        return left

    def _parse_equality(self, active: bool) -> object:
        left = self._parse_comparison(active)
        while self._peek() in (("OP", "=="), ("OP", "!=")):
            _, op = self._consume()
            right = self._parse_comparison(active)
            if active:
                left = (left == right) if op == "==" else (left != right)
        return left

    def _parse_comparison(self, active: bool) -> object:
        left = self._parse_additive(active)
        while self._peek() in (("OP", "<"), ("OP", "<="), ("OP", ">"), ("OP", ">=")):
            _, op = self._consume()
            right = self._parse_additive(active)
            if active:
                if op == "<":
                    left = left < right
                elif op == "<=":
                    left = left <= right
                elif op == ">":
                    left = left > right
                else:
                    left = left >= right
        return left

    def _parse_additive(self, active: bool) -> object:
        left = self._parse_multiplicative(active)
        while self._peek() in (("OP", "+"), ("OP", "-")):
            _, op = self._consume()
            right = self._parse_multiplicative(active)
            if active:
                left = (left + right) if op == "+" else (left - right)
        return left

    def _parse_multiplicative(self, active: bool) -> object:
        left = self._parse_unary(active)
        while self._peek() in (("OP", "*"), ("OP", "/"), ("OP", "%")):
            _, op = self._consume()
            right = self._parse_unary(active)
            if active:
                if op == "*":
                    left = left * right
                elif op == "/":
                    left = left / right
                else:
                    left = left % right
        return left

    def _parse_unary(self, active: bool) -> object:
        tok = self._peek()
        if tok == ("OP", "-"):
            self._consume("-")
            val = self._parse_unary(active)
            return -val if active else 0
        if tok == ("OP", "+"):
            self._consume("+")
            val = self._parse_unary(active)
            return +val if active else 0
        if tok == ("OP", "!"):
            self._consume("!")
            val = self._parse_unary(active)
            return (not bool(val)) if active else False
        return self._parse_primary(active)

    def _parse_primary(self, active: bool) -> object:
        tok = self._peek()
        if tok is None:
            raise SyntaxError(f"Unexpected end of expression: {self.expr!r}")
        kind, val = tok
        if kind == "OP" and val == "(":
            self._consume("(")
            inner = self._parse_ternary(active)
            self._consume(")")
            return inner
        if kind == "STRING":
            self._consume()
            return val[1:-1]
        if kind == "NUMBER":
            self._consume()
            return float(val) if "." in val else int(val)
        if kind == "SOURCE":
            self._consume()
            key = val[1:-1]
            if not active:
                return 0
            if key not in self.env:
                raise KeyError(f"Unknown WFF data source [{key}] in {self.expr!r}")
            return self.env[key]
        if kind == "IDENT":
            self._consume()
            if val in ("true", "TRUE"):
                return True
            if val in ("false", "FALSE"):
                return False
            if val == "null":
                return None
            if self._peek() == ("OP", "("):
                self._consume("(")
                args: list[object] = []
                if self._peek() != ("OP", ")"):
                    args.append(self._parse_ternary(active))
                    while self._peek() == ("OP", ","):
                        self._consume(",")
                        args.append(self._parse_ternary(active))
                self._consume(")")
                return self._eval_function(val, args, active)
            raise SyntaxError(f"Unexpected identifier {val!r} in {self.expr!r}")
        raise SyntaxError(f"Unexpected token {tok!r} in {self.expr!r}")

    def _eval_function(self, name: str, args: list[object], active: bool) -> object:
        if name == "clamp":
            if len(args) != 3:
                raise SyntaxError(f"clamp() expects 3 args in {self.expr!r}")
            if not active:
                return 0.0
            v, lo, hi = float(args[0]), float(args[1]), float(args[2])
            return max(lo, min(hi, v))
        if name == "round":
            if len(args) != 1:
                raise SyntaxError(f"round() expects 1 arg in {self.expr!r}")
            if not active:
                return 0
            # WFF v2 arithmetic docs: round() returns Integer
            return int(math.floor(float(args[0]) + 0.5))
        if name == "floor":
            if len(args) != 1:
                raise SyntaxError(f"floor() expects 1 arg in {self.expr!r}")
            if not active:
                return 0.0
            # WFF v2 arithmetic docs: floor() returns Float
            return float(math.floor(float(args[0])))
        raise SyntaxError(f"Unsupported WFF function {name!r} in {self.expr!r}")


def eval_wff_expr(expr: str, env: dict[str, object]) -> object:
    """Evaluate a WFF v2 expression string against a data-source dictionary."""
    return WffExprParser(expr.strip(), env).parse()


def resolve_element_attrs(
    el: ET.Element, env: dict[str, object], ambient: bool
) -> tuple[dict[str, object], bool]:
    """Compute effective element attributes after applying <Transform> and <Variant>.

    Returns ``(attrs, uses_second)``.
    """
    attrs: dict[str, object] = dict(el.attrib)
    uses_second = False
    for child in el:
        if child.tag == "Transform":
            target = child.attrib["target"]
            val_expr = child.attrib["value"]
            if "[SECOND]" in val_expr or "[SECOND_" in val_expr:
                uses_second = True
            attrs[target] = eval_wff_expr(val_expr, env)
        elif child.tag == "Variant":
            if ambient and child.attrib.get("mode") == "AMBIENT":
                target = child.attrib["target"]
                val_str = child.attrib["value"]
                attrs[target] = eval_wff_expr(val_str, env)
    return attrs, uses_second


def render_template(template_el: ET.Element, env: dict[str, object]) -> tuple[str, bool]:
    """Format a WFF <Template> element using its <Parameter> children.

    Enforces Java/WFF strict integer typing for ``%d``/``%02d`` placeholders so
    floating-point parameters fail loudly during tests just as Wear OS throws
    ``IllegalFormatConversionException``.
    """
    fmt = template_el.text or ""
    params: list[object] = []
    uses_second = False
    for child in template_el:
        if child.tag == "Parameter":
            expr = child.attrib["expression"]
            if "[SECOND]" in expr or "[SECOND_" in expr:
                uses_second = True
            params.append(eval_wff_expr(expr, env))
            if child.tail:
                fmt += child.tail

    if params:
        specifiers = re.findall(r"%(?:0?\d+)?(?:\.\d+)?[dfs%]", fmt)
        real_specs = [s for s in specifiers if s != "%%"]
        for spec, param in zip(real_specs, params):
            if spec.endswith("d") and (isinstance(param, bool) or not isinstance(param, int)):
                raise TypeError(
                    f"WFF %d format specifier {spec!r} requires int, got {type(param).__name__} ({param!r})"
                )
        formatted = fmt % tuple(params)
    else:
        formatted = fmt
    return formatted, uses_second


def select_condition_children(node: ET.Element, env: dict[str, object]) -> list[ET.Element]:
    """Evaluate a WFF <Condition> element and return the active branch's child elements."""
    expr_map: dict[str, str] = {}
    exprs_el = node.find("Expressions")
    if exprs_el is not None:
        for expr_el in exprs_el.findall("Expression"):
            expr_map[expr_el.attrib["name"]] = (expr_el.text or "").strip()

    for child in node:
        if child.tag == "Compare":
            expr_text = expr_map[child.attrib["expression"]]
            if bool(eval_wff_expr(expr_text, env)):
                return list(child)

    default_el = node.find("Default")
    return list(default_el) if default_el is not None else []
