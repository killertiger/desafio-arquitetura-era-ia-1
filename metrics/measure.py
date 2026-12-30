"""Mede o acoplamento de um pacote Python: Ca, Ce, I, A e D por módulo.

Uso: python measure.py <caminho/para/helpdesk> <nome>
Grava results/<nome>.csv e results/<nome>.svg ao lado deste arquivo.

A régua é fixa (requisito 3 do desafio) e precisa ser a mesma em todas as medições:
- componente: cada módulo .py, incluindo subpastas, exceto os __init__.py
- dependência: import, relativo ou absoluto, que resolve para outro componente
- A: classes que herdam diretamente de typing.Protocol ou abc.ABC / total de classes

O código medido é só lido (ast), nunca importado nem executado.
"""

import ast
import re
import sys
from dataclasses import dataclass
from fractions import Fraction
from html import escape
from pathlib import Path

ABSTRACT_BASES = {"typing.Protocol", "abc.ABC"}
HALF = Fraction(1, 2)


@dataclass(frozen=True)
class Measure:
    component: str
    ca: int
    ce: int
    i: Fraction
    a: Fraction
    d: Fraction

    @property
    def in_pain_zone(self) -> bool:
        return self.a < HALF and self.i < HALF and self.d >= HALF


# --- Leitura do código ---------------------------------------------------------------


class Package:
    """Os componentes de um pacote e a resolução dos imports entre eles."""

    def __init__(self, root: Path):
        self.root = root
        self.components: dict[str, Path] = {}
        self.packages = {""}  # pastas, identificadas como os componentes; "" é a raiz
        for path in sorted(root.rglob("*.py")):
            parts = path.relative_to(root).with_suffix("").parts
            self.packages.update(".".join(parts[:n]) for n in range(1, len(parts)))
            if parts[-1] != "__init__":
                self.components[".".join(parts)] = path

    def inner_name(self, absolute: str) -> str | None:
        """helpdesk.adapters.gateway -> adapters.gateway; None se for de fora do pacote."""
        first, _, rest = absolute.partition(".")
        return rest if first == self.root.name else None

    def base_of(self, node: ast.ImportFrom, component: str) -> str | None:
        """O módulo de onde um `from ... import` importa, visto da raiz do pacote."""
        if node.level == 0:
            return self.inner_name(node.module or "")
        parents = component.split(".")[:-1]
        climb = node.level - 1
        if climb > len(parents):
            return None
        parts = parents[:len(parents) - climb]
        return ".".join(parts + ([node.module] if node.module else []))

    def targets(self, tree: ast.Module, component: str):
        """Os nomes internos que o módulo importa, com a linha de cada um."""
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    name = self.inner_name(alias.name)
                    if name is not None:
                        yield name, node.lineno
            elif isinstance(node, ast.ImportFrom):
                base = self.base_of(node, component)
                if base is None:
                    continue
                for alias in node.names:
                    # `from . import config` importa um módulo; `from .config import X`, um nome dele.
                    module = f"{base}.{alias.name}".lstrip(".")
                    yield (module if module in self.components else base), node.lineno

    def dependencies(self, component: str, tree: ast.Module) -> tuple[set[str], list[str]]:
        found, warnings = set(), []
        for name, line in self.targets(tree, component):
            if name in self.components:
                found.add(name)
            elif name in self.packages:
                warnings.append(f"{component}:{line} importa de um __init__.py ({name or self.root.name}); "
                                "pela régua, essa dependência não é contada")
        return found - {component}, warnings


def abstractness(tree: ast.Module) -> Fraction:
    names = {}  # nome local -> nome completo, para reconhecer aliases
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            for alias in node.names:
                names[alias.asname or alias.name] = f"{node.module}.{alias.name}"

    def full_name(base: ast.expr) -> str:
        if isinstance(base, ast.Subscript):  # Protocol[T]
            base = base.value
        if isinstance(base, ast.Attribute):
            return f"{full_name(base.value)}.{base.attr}"
        return names.get(base.id, base.id) if isinstance(base, ast.Name) else ""

    classes = [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
    if not classes:
        return Fraction(0)
    abstract = sum(any(full_name(b) in ABSTRACT_BASES for b in c.bases) for c in classes)
    return Fraction(abstract, len(classes))


def measure(root: Path) -> tuple[list[Measure], list[str]]:
    package = Package(root)
    trees = {name: ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
             for name, path in package.components.items()}
    efferent, warnings = {}, []
    for name, tree in trees.items():
        efferent[name], found = package.dependencies(name, tree)
        warnings += found

    measures = []
    for name in sorted(trees):
        ce = len(efferent[name])
        ca = sum(name in others for others in efferent.values())
        i = Fraction(ce, ce + ca) if ce + ca else Fraction(0)
        a = abstractness(trees[name])
        measures.append(Measure(name, ca, ce, i, a, abs(a + i - 1)))
    return measures, warnings


# --- Saídas --------------------------------------------------------------------------


def number(value: Fraction) -> str:
    return f"{float(value):.2f}"


def to_csv(measures: list[Measure]) -> str:
    rows = [f"{m.component},{m.ca},{m.ce},{number(m.i)},{number(m.a)},{number(m.d)}" for m in measures]
    return "\n".join(["component,ca,ce,i,a,d", *rows]) + "\n"


def to_table(measures: list[Measure]) -> str:
    width = max(len("component"), *(len(m.component) for m in measures))
    lines = [f"{'component':<{width}}  ca  ce     i     a     d"]
    for m in measures:
        flag = "  <- zona de dor" if m.in_pain_zone else ""
        lines.append(f"{m.component:<{width}}  {m.ca:>2}  {m.ce:>2}  "
                     f"{number(m.i)}  {number(m.a)}  {number(m.d)}{flag}")
    return "\n".join(lines)


WIDTH, HEIGHT = 820, 600
LEFT, TOP, RIGHT, BOTTOM = 80, 100, 700, 520
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, RED = "#257de0", "#dc3c3d"
LINE_HEIGHT, CHAR_WIDTH = 15, 6.8


def place_labels(points: dict) -> list[tuple]:
    """Põe cada rótulo perto do seu ponto, sem cobrir outro rótulo, outro ponto ou a Main Sequence."""
    # Cada ponto reserva a faixa logo acima dele, onde fica melhor o seu próprio rótulo.
    reserved = {(x, y): (x - 7, y - 30, x + 7, y + 7) for x, y in points}
    taken: list[tuple] = []

    def is_free(point, left, top, right, bottom) -> bool:
        if top < 66 or bottom > BOTTOM or right > WIDTH - 5 or left < LEFT:
            return False
        slope = (BOTTOM - TOP) / (RIGHT - LEFT)
        line_from, line_to = (TOP + (x - LEFT) * slope for x in (left, right))
        if left < RIGHT and line_from < bottom + 3 and line_to > top - 3:
            return False
        others = taken + [box for other, box in reserved.items() if other != point]
        return not any(left < r and right > l and top < b and bottom > t for l, t, r, b in others)

    def candidates(x, y, width, height):
        for distance in range(12, 400, 6):
            for bottom in (y - distance, y + distance + height):
                yield x + 6, bottom - height, x + 6 + width, bottom
                yield x - 6 - width, bottom - height, x - 6, bottom

    placed = []
    for (x, y), members in sorted(points.items()):
        names = [m.component for m in members]
        width, height = max(map(len, names)) * CHAR_WIDTH, len(names) * LINE_HEIGHT
        options = list(candidates(x, y, width, height))
        box = next((o for o in options if is_free((x, y), *o)), options[0])
        taken.append(box)
        placed.append((x, y, box, names))
    return placed


def to_svg(measures: list[Measure], title: str) -> str:
    def px(i) -> float:
        return round(LEFT + float(i) * (RIGHT - LEFT), 1)

    def py(a) -> float:
        return round(BOTTOM - float(a) * (BOTTOM - TOP), 1)

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" font-family="system-ui, sans-serif" font-size="12">',
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>',
        f'<text x="{LEFT}" y="32" font-size="17" font-weight="600" fill="{INK}">'
        f'Acoplamento: {escape(title)}</text>',
        f'<circle cx="{LEFT + 5}" cy="54" r="5" fill="{BLUE}"/>',
        f'<text x="{LEFT + 16}" y="58" fill="{MUTED}">componente</text>',
        f'<circle cx="{LEFT + 115}" cy="54" r="5" fill="{RED}"/>',
        f'<text x="{LEFT + 126}" y="58" fill="{MUTED}">componente na zona de dor</text>',
        f'<path d="M{px(0)},{py(HALF)} L{px(HALF)},{py(0)} L{px(0)},{py(0)} Z" fill="{RED}" fill-opacity="0.09"/>',
    ]
    for tick in (0, 0.25, 0.5, 0.75, 1):
        out += [
            f'<line x1="{px(tick)}" y1="{TOP}" x2="{px(tick)}" y2="{BOTTOM}" stroke="{GRID}"/>',
            f'<line x1="{LEFT}" y1="{py(tick)}" x2="{RIGHT}" y2="{py(tick)}" stroke="{GRID}"/>',
            f'<text x="{px(tick)}" y="{BOTTOM + 22}" text-anchor="middle" fill="{MUTED}">{tick:g}</text>',
            f'<text x="{LEFT - 12}" y="{py(tick) + 4}" text-anchor="end" fill="{MUTED}">{tick:g}</text>',
        ]
    middle_x, middle_y = (LEFT + RIGHT) / 2, (TOP + BOTTOM) / 2
    out += [
        f'<text x="{middle_x}" y="{BOTTOM + 50}" text-anchor="middle" fill="{MUTED}">I (instabilidade)</text>',
        f'<text transform="translate({LEFT - 50},{middle_y}) rotate(-90)" text-anchor="middle" '
        f'fill="{MUTED}">A (abstração)</text>',
        f'<line x1="{px(0)}" y1="{py(1)}" x2="{px(1)}" y2="{py(0)}" stroke="{MUTED}" '
        f'stroke-width="2" stroke-dasharray="6 4"/>',
        f'<text x="{px(0.3) + 10}" y="{py(0.7) - 8}" fill="{MUTED}">Main Sequence (A + I = 1)</text>',
        f'<text x="{px(0) + 10}" y="{py(0.3)}" fill="{MUTED}">zona de dor</text>',
    ]

    points: dict[tuple[float, float], list[Measure]] = {}
    for m in measures:
        points.setdefault((px(m.i), py(m.a)), []).append(m)
    labels = place_labels(points)
    for x, y, (left, top, right, bottom), _ in labels:
        near_x, near_y = (left if left > x else right), (bottom if bottom < y else top)
        if abs(near_y - y) > 20:  # rótulo afastado: liga ao ponto
            out.append(f'<line x1="{x}" y1="{y}" x2="{near_x:.1f}" y2="{near_y:.1f}" stroke="{MUTED}"/>')
    for (x, y), members in points.items():
        color = RED if members[0].in_pain_zone else BLUE
        tip = "\n".join(f"{m.component}: Ca={m.ca} Ce={m.ce} I={number(m.i)} A={number(m.a)} D={number(m.d)}"
                        for m in members)
        out.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{color}" stroke="#ffffff" stroke-width="2">'
                   f'<title>{escape(tip)}</title></circle>')
    for x, _, (left, top, right, _), names in labels:
        anchor, text_x = ("start", left) if left > x else ("end", right)
        for n, name in enumerate(names, start=1):
            out.append(f'<text x="{text_x:.1f}" y="{top + n * LINE_HEIGHT - 4:.1f}" text-anchor="{anchor}" '
                       f'fill="{INK}">{escape(name)}</text>')
    return "\n".join([*out, "</svg>"]) + "\n"


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not re.fullmatch(r"[\w.-]+", argv[1]):
        print("uso: measure.py <caminho/para/helpdesk> <nome>", file=sys.stderr)
        return 2
    root, name = Path(argv[0]).resolve(), argv[1]
    measures, warnings = measure(root)
    if not measures:
        print(f"nenhum módulo .py em {root}", file=sys.stderr)
        return 1

    results = Path(__file__).resolve().parent / "results"
    results.mkdir(exist_ok=True)
    (results / f"{name}.csv").write_text(to_csv(measures), encoding="utf-8")
    (results / f"{name}.svg").write_text(to_svg(measures, name), encoding="utf-8")

    print(to_table(measures))
    for warning in warnings:
        print(f"aviso: {warning}", file=sys.stderr)
    print(f"\nmetrics/results/{name}.csv\nmetrics/results/{name}.svg")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
