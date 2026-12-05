import ast
import importlib
import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETUP_PATH = os.path.join(REPO_ROOT, "setup.py")
SCRIPT_PATH = os.path.join(REPO_ROOT, "biblatex_check.py")


def test_setup_py_defines_console_script_entrypoint():
    assert os.path.isfile(SETUP_PATH), "setup.py must exist"
    with open(SETUP_PATH, "r", encoding="utf-8") as fh:
        source = fh.read()
    tree = ast.parse(source, filename=SETUP_PATH)

    setup_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "setup"
    ]
    assert len(setup_calls) == 1

    kwargs = {kw.arg: ast.literal_eval(kw.value) for kw in setup_calls[0].keywords if kw.arg != "version"}
    assert "biblatex_check" in kwargs.get("py_modules", [])
    console_scripts = kwargs.get("entry_points", {}).get("console_scripts", [])
    assert "biblatex_check=biblatex_check:main" in console_scripts


def test_import_and_main_invocation(tmp_path, monkeypatch):
    if REPO_ROOT not in sys.path:
        monkeypatch.syspath_prepend(REPO_ROOT)

    mod = importlib.import_module("biblatex_check")
    assert hasattr(mod, "main") and callable(mod.main)

    clean_bib = tmp_path / "clean.bib"
    clean_bib.write_text(
        "@book{lamport1986,\n"
        "  author={Lamport, Leslie},\n"
        "  title={LaTeX},\n"
        "  year={1986}\n"
        "}\n",
        encoding="utf-8",
    )
    assert mod.main(["-N", "-a", "", "-b", str(clean_bib)]) == 0

    bad_bib = tmp_path / "bad.bib"
    bad_bib.write_text(
        "@book{lamport1986,\n"
        "  title={LaTeX}\n"
        "}\n",
        encoding="utf-8",
    )
    rc = mod.main(["-N", "-a", "", "-b", str(bad_bib)])
    assert rc != 0

    # Calling main() again on a clean file must not retain stale problem counts
    assert mod.main(["-N", "-a", "", "-b", str(clean_bib)]) == 0


def test_script_cli_still_reports_expected_problems():
    res = subprocess.run(
        [
            sys.executable,
            SCRIPT_PATH,
            "-N",
            "-b",
            os.path.join(REPO_ROOT, "tests", "input.bib"),
        ],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )
    with open(os.path.join(REPO_ROOT, "tests", "input.bib"), encoding="utf-8") as fh:
        expected = re.search(r"(\d+) errors expected", fh.read()).group(1)
    assert res.returncode != 0
    assert "WARNING: Found {} problems.".format(expected) in res.stdout


def test_missing_bib_file_returns_nonzero(tmp_path, monkeypatch):
    if REPO_ROOT not in sys.path:
        monkeypatch.syspath_prepend(REPO_ROOT)
    mod = importlib.import_module("biblatex_check")
    missing = tmp_path / "does_not_exist.bib"
    assert mod.main(["-N", "-b", str(missing)]) == -1


def test_html_output_and_aux_filter_reset(tmp_path, monkeypatch):
    if REPO_ROOT not in sys.path:
        monkeypatch.syspath_prepend(REPO_ROOT)
    mod = importlib.import_module("biblatex_check")
    bib = tmp_path / "b.bib"
    bib.write_text("@book{a,\n  title={T}\n}\n", encoding="utf-8")
    aux = tmp_path / "r.aux"
    aux.write_text("\\citation{a}\n", encoding="utf-8")
    out = tmp_path / "o.html"
    assert mod.main(["-N", "-b", str(bib), "-a", str(aux), "-o", str(out)]) != 0
    assert "# problems" in out.read_text(encoding="utf-8")

    # A second call citing a different id must not keep the first call's usedIds
    aux.write_text("\\citation{zzz}\n", encoding="utf-8")
    assert mod.main(["-N", "-b", str(bib), "-a", str(aux), "-o", str(out)]) == 0
