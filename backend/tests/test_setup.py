"""What the setup installs must be enough. A package that only developers have is missing on every other computer.

This happened once: the private PostgreSQL for a PC was only in the developers' list, so the README could not be followed on a new PC.
"""
from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
from importlib.metadata import packages_distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"


def _name(text: str) -> str:
    return re.sub(r"[-_.]+", "-", text).lower()


def _pinned(name: str) -> dict[str, str]:
    return {_name(found[1]): found[2] for found in re.finditer(r"^([\w.-]+)==([^\s;\\]+)", (BACKEND / f"{name}.lock").read_text("utf-8"), re.M)}


def _imported() -> dict[str, set[str]]:
    """Every package that the product and its setup import, also inside functions, with the files that do so."""
    found: dict[str, set[str]] = {}
    for file in [*(BACKEND / "app").rglob("*.py"), *(BACKEND / "migrations").rglob("*.py"), *(ROOT / "scripts").rglob("*.py")]:
        for node in ast.walk(ast.parse(file.read_text("utf-8"))):
            modules = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and not node.level else []
            for module in (str(x).split(".")[0] for x in modules):
                if module != "app" and module not in sys.stdlib_module_names and not (file.parent / f"{module}.py").exists():
                    found.setdefault(module, set()).add(file.relative_to(ROOT).as_posix())
    return found


def test_the_setup_installs_every_package_that_is_imported():
    server, pc, names = _pinned("requirements"), _pinned("requirements-local"), packages_distributions()
    assert len(server) > 40 and "pixeltable-pgserver" in pc
    for module, files in _imported().items():
        packages = {_name(x) for x in names.get(module, [module])}
        assert packages & (set(server) | set(pc)), f"{module} is imported in {', '.join(sorted(files))}, but the setup does not install it"
        if not packages & set(server):  # not on a server with containers, so only the part that runs a PC may use it
            assert files == {"backend/app/localenv.py"}, f"{module} is missing on a server, but {', '.join(sorted(files))} needs it"
    script = (ROOT / "scripts" / "setup" / "setup-backend.ps1").read_text("utf-8")
    assert "{ @('requirements-dev') } else { @('requirements', 'requirements-local') }" in script


def test_what_is_tested_is_what_gets_installed():
    tested = _pinned("requirements-dev")
    for name in ("requirements", "requirements-local"):
        assert {package: version for package, version in _pinned(name).items() if tested.get(package) != version} == {}, f"{name}.lock differs from the versions used in the tests"


def test_every_file_with_tests_runs_on_github():
    checks = (ROOT / ".github" / "workflows" / "checks.yml").read_text("utf-8")
    assert [file.name for file in sorted((BACKEND / "tests").glob("test_*.py")) if not re.search(rf"\b{file.name}\b", checks)] == []


def test_the_model_runtime_reports_nothing_to_its_maker(tmp_path):
    """Without the switch in app/__init__.py, ONNX Runtime keeps a device number in the home folder and sends it to Microsoft."""
    use = "import app, onnxruntime as o; from onnxruntime.datasets import get_example as g; o.InferenceSession(g('sigmoid.onnx'), providers=['CPUExecutionProvider'])"
    env = {k: v for k, v in os.environ.items() if k != "ORT_DISABLE_TELEMETRY"}
    subprocess.run([sys.executable, "-c", use], cwd=BACKEND, env=env | dict.fromkeys(("HOME", "XDG_CACHE_HOME", "LOCALAPPDATA"), str(tmp_path)), check=True)
    assert not list(tmp_path.rglob("*"))
