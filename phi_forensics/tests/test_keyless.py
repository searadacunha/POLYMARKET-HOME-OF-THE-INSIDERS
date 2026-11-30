"""The toolkit needs no key: it answers with an empty environment, and its sources read no variable that could hold one.

The first test runs the core functions and the command line in a child interpreter started with no environment
variable at all, against tests/world.py. The figures it checks are those worked out by hand in test_investigate and
test_cli. The second reads the source of every module the wheel ships and lists each use of the environment.
"""
import ast
import json
import os
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# What the interpreter itself may put in an empty environment: PEP 538 locale coercion, and macOS CoreFoundation.
PYTHON_OWN = {"LC_CTYPE", "__CF_USER_TEXT_ENCODING"}
CHILD = r"""
import contextlib, io, json, os
from unittest import mock
from phi_forensics import cli, investigate, sources
from phi_forensics.tests import world
from phi_forensics.tests.world import F, V, W

class Case:
    def addCleanup(self, function, *args):
        pass  # one-shot process: nothing to undo

the = world.World()
world.offline(Case(), the)
mock.patch.object(sources, "Sources", the.sources).start()

def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()

answers = {"environ": sorted(os.environ),
           "ledger": investigate.wallet_ledger(the.sources(), W)["totals"],
           "exact": investigate.wallet_ledger(the.sources(), W, exact=True, block_at=the.block_at)["totals"]}
for name, argv in {"investigate_wallet": ("investigate_wallet", "--wallet", W),
                   "reconstruct_positions": ("reconstruct_positions", "--wallet", W, "--exact"),
                   "trace_address": ("trace_address", "--address", F, "--direction", "downstream", "--at_block", "88000000", "--hops", "1"),
                   "link_wallets": ("link_wallets", "--wallets", W, V),
                   "server_status": ("server_status",)}.items():
    code, out, err = run(*argv)
    answers[name] = {"code": code, "err": err, "answer": json.loads(out) if code == 0 else None}
code, out, err = run("generate_report", "--wallet", V)
answers["generate_report"] = {"code": code, "err": err, "answer": out}
print(json.dumps(answers))
"""


def environment_uses(source):
    """({names read from os.environ or os.getenv}, {functions that use the environment as a whole}) in one module."""
    tree, named, whole, covered = ast.parse(source), set(), set(), set()

    def is_environ(node):
        return isinstance(node, ast.Attribute) and node.attr == "environ" and isinstance(node.value, ast.Name) and node.value.id == "os"

    def key(node):
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else "<computed>"

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "os" and {a.name for a in node.names} & {"environ", "getenv", "environb"}:
            whole.add("<from os import>")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if is_environ(node.func.value) and node.func.attr in ("get", "pop", "setdefault") and node.args:
                named.add(key(node.args[0]))
                covered.add(id(node.func.value))
            elif node.func.attr in ("getenv", "getenvb") and isinstance(node.func.value, ast.Name) and node.func.value.id == "os" and node.args:
                named.add(key(node.args[0]))
        elif isinstance(node, ast.Subscript) and is_environ(node.value):
            named.add(key(node.slice))
            covered.add(id(node.value))
        elif isinstance(node, ast.Compare) and any(is_environ(c) for c in node.comparators):
            named.add(key(node.left))
            covered.update(id(c) for c in node.comparators)
    def own(scope):
        """The nodes of `scope` outside the functions it defines."""
        todo = list(ast.iter_child_nodes(scope))
        while todo:
            node = todo.pop()
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield node
                todo += ast.iter_child_nodes(node)

    for scope in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))] + [tree]:
        if any(is_environ(node) and id(node) not in covered for node in own(scope)):
            whole.add(getattr(scope, "name", "<module>"))
    return named, whole


def shipped_modules():
    """Every .py file of the packages pyproject.toml puts in the wheel, as repository paths."""
    packages = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]["packages"]
    return sorted(p.relative_to(ROOT).as_posix() for package in packages for p in (ROOT / package.replace(".", "/")).glob("*.py"))


class EmptyEnvironment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run([sys.executable, "-B", "-c", CHILD], cwd=ROOT, env={}, capture_output=True, text=True, timeout=300)
        if done.returncode:
            raise AssertionError(done.stderr[-2000:])
        cls.got = json.loads(done.stdout)

    def test_the_child_ran_with_no_variable_but_those_python_sets_itself(self):
        self.assertLessEqual(set(self.got["environ"]), PYTHON_OWN)
        self.assertNotIn("PHI_REPO_ROOT", self.got["environ"])

    def test_the_core_functions_answer(self):
        self.assertEqual((self.got["ledger"]["trading_cash"], self.got["ledger"]["realised"]), ("42.500000", "140.000000"))
        self.assertEqual(self.got["exact"]["net_trading_result"], "159.400000")

    def test_the_command_line_answers(self):
        for name in ("investigate_wallet", "reconstruct_positions", "trace_address", "link_wallets", "server_status", "generate_report"):
            self.assertEqual((self.got[name]["code"], self.got[name]["err"]), (0, ""), name)
        self.assertEqual(self.got["investigate_wallet"]["answer"]["trading"]["trading_cash"], "42.500000")
        self.assertEqual(self.got["reconstruct_positions"]["answer"]["totals"]["net_trading_result"], "159.400000")
        self.assertEqual([s["reason"] for s in self.got["trace_address"]["answer"]["stops"]], ["contract", "hop limit", "hop limit"])
        self.assertEqual([l["type"] for l in self.got["link_wallets"]["answer"]["links"]], ["COMMON_DESTINATION", "COMMON_FUNDER", "SHARED_SERVICE"])
        self.assertIn("- Net trading result: **75.000000**", self.got["generate_report"]["answer"])
        # Run from the source tree, the archives are found without PHI_REPO_ROOT.
        status = self.got["server_status"]["answer"]
        self.assertEqual((status["read_only"], status["archive_tools_available"]), (True, True))


class Sources(unittest.TestCase):
    def test_the_scanner_sees_every_form_of_reading_the_environment(self):
        sample = ("import os\nA = os.environ.get('API_KEY')\nB = os.getenv('TOKEN', '')\nC = os.environ['SECRET']\nD = 'PASSWORD' in os.environ\n"
                  "def run(name):\n    os.environ.get(name)\n    return {**os.environ}\ndef nested():\n    def inner():\n        return os.environ.copy()\n"
                  "from os import getenv\n")
        self.assertEqual(environment_uses(sample), ({"API_KEY", "TOKEN", "SECRET", "PASSWORD", "<computed>"}, {"run", "inner", "<from os import>"}))
        self.assertEqual(environment_uses("import os\nprint(os.path.join('a', 'b'))\n"), (set(), set()))

    def test_the_shipped_modules_read_only_the_checkout_path(self):
        modules = shipped_modules()
        self.assertIn("phi_forensics/sources.py", modules)
        self.assertIn("monitoring/phi_monitor/net.py", modules)
        named, whole = {}, {}
        for path in modules:
            reads, uses = environment_uses((ROOT / path).read_text(encoding="utf-8"))
            named.update({name: path for name in reads})
            whole.update({use: path for use in uses})
        self.assertEqual(named, {"PHI_REPO_ROOT": "phi_forensics/__init__.py"})
        # The one whole-environment use hands the caller's environment on to the CI step that reproduce_check runs.
        self.assertEqual(whole, {"run_check": "phi_forensics/archive.py"})


if __name__ == "__main__":
    unittest.main()
