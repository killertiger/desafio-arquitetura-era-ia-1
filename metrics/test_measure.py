"""Testes da régua: python -m unittest test_measure (ver "Como rodar" no README)."""

import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from measure import measure, to_csv


class RulerTest(unittest.TestCase):
    def measure(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "helpdesk"
            for name, source in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding="utf-8")
            measures, self.warnings = measure(root)
        return {m.component: m for m in measures}

    def assert_only_dependency(self, statement: str, target: str, importer: str = "a.py"):
        """`importer` depende só de `target`, e uma única vez."""
        files = {"config.py": "", "ports.py": "", "adapters/__init__.py": "", "adapters/gateway.py": ""}
        found = self.measure({**files, importer: statement})
        self.assertEqual(found[importer[:-3].replace("/", ".")].ce, 1)
        self.assertEqual({name for name, m in found.items() if m.ca}, {target})

    def test_relative_imports(self):
        self.assert_only_dependency("from . import config", "config")
        self.assert_only_dependency("from .config import X", "config")
        self.assert_only_dependency("from .adapters.gateway import X", "adapters.gateway")
        self.assert_only_dependency("from .adapters import gateway", "adapters.gateway")

    def test_relative_imports_from_subfolder(self):
        self.assert_only_dependency("from ..ports import Gateway", "ports", "adapters/other.py")
        self.assert_only_dependency("from .. import config", "config", "adapters/other.py")
        self.assert_only_dependency("from .gateway import X", "adapters.gateway", "adapters/other.py")

    def test_absolute_imports(self):
        self.assert_only_dependency("from helpdesk import config", "config")
        self.assert_only_dependency("from helpdesk.config import X", "config")
        self.assert_only_dependency("import helpdesk.adapters.gateway as g", "adapters.gateway")

    def test_repeated_and_nested_imports_count_once(self):
        self.assert_only_dependency(
            "from . import config\nfrom .config import X\ndef f():\n    from .config import Y", "config")

    def test_several_modules_in_one_import(self):
        found = self.measure({"a.py": "from . import b, c", "b.py": "", "c.py": ""})
        self.assertEqual((found["a"].ce, found["b"].ca, found["c"].ca), (2, 1, 1))

    def test_external_and_self_imports_do_not_count(self):
        found = self.measure({
            "a.py": "import json\nimport config\nfrom openai import OpenAI\nfrom ...far import x\nfrom . import a",
            "config.py": ""})
        self.assertEqual((found["a"].ce, found["config"].ca), (0, 0))

    def test_init_is_not_a_component_and_reexport_warns(self):
        found = self.measure({
            "__init__.py": "", "a.py": "from .adapters import Gateway",
            "adapters/__init__.py": "from .gateway import Gateway", "adapters/gateway.py": ""})
        self.assertEqual(set(found), {"a", "adapters.gateway"})
        self.assertEqual((found["a"].ce, found["adapters.gateway"].ca), (0, 0))
        self.assertEqual(len(self.warnings), 1)

    def test_abstractness(self):
        cases = {
            "from typing import Protocol\nclass P(Protocol): ...": 1,
            "import typing as t\nclass P(t.Protocol): ...": 1,
            "from typing import Protocol as Port\nclass P(Port[int]): ...": 1,
            "import abc\nclass P(abc.ABC): ...": 1,
            "from abc import ABC\nclass P(ABC): ...\nclass Impl(P): ...": Fraction(1, 2),
            "from pydantic import BaseModel\nclass M(BaseModel): ...": 0,
            "def f(): ...": 0,
        }
        for source, expected in cases.items():
            with self.subTest(source):
                self.assertEqual(self.measure({"a.py": source})["a"].a, expected)

    def test_formulas_zone_and_csv(self):
        found = self.measure({
            "core.py": "", "ports.py": "from typing import Protocol\nclass P(Protocol): ...",
            "a.py": "from . import core, ports", "b.py": "from . import a, core", "alone.py": ""})
        self.assertEqual(to_csv(list(found.values())),
                         "component,ca,ce,i,a,d\n"
                         "a,1,2,0.67,0.00,0.33\n"
                         "alone,0,0,0.00,0.00,1.00\n"
                         "b,0,2,1.00,0.00,0.00\n"
                         "core,2,0,0.00,0.00,1.00\n"
                         "ports,1,0,0.00,1.00,0.00\n")
        self.assertEqual({n for n, m in found.items() if m.in_pain_zone}, {"alone", "core"})


if __name__ == "__main__":
    unittest.main()
