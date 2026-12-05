import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT_PATH = os.path.join(REPO_ROOT, "biblatex_check.py")


def run_checker(bib_content, tmp_path, *extra_args):
    bib_file = tmp_path / "test.bib"
    bib_file.write_text(bib_content, encoding="utf-8")
    html_file = tmp_path / "out.html"
    cmd = [sys.executable, SCRIPT_PATH, "-a", "", "-b", str(bib_file), "-o", str(html_file)]
    cmd.extend(extra_args)
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=str(tmp_path))
    return res, html_file.read_text(encoding="utf-8")


ARTICLE = """@article{a,
  author = {Doe, Jane},
  title = {Title},
  journaltitle = {Computer},
  year = {2020},
%s}
"""


def test_unsupported_field_is_reported_with_its_written_name(tmp_path):
    res, _html = run_checker(ARTICLE % "  School = {Uni},\n", tmp_path)
    assert "field 'school' is not supported by type 'article'" in res.stderr
    assert "WARNING: Found 1 problems." in res.stdout


def test_unknown_field_is_reported(tmp_path):
    res, _html = run_checker(ARTICLE % "  owner = {jane},\n", tmp_path)
    assert "unknown field 'owner'" in res.stderr


def test_type_independent_and_custom_fields_are_allowed(tmp_path):
    fields = "  abstract = {A},\n  keywords = {k},\n  usera = {u},\n  shorthand = {S},\n"
    res, _html = run_checker(ARTICLE % fields, tmp_path)
    assert res.returncode == 0, res.stderr


def test_skip_field_check_silences_field_problems(tmp_path):
    res, _html = run_checker(
        ARTICLE % "  owner = {jane},\n  school = {Uni},\n", tmp_path, "--skip-field-check"
    )
    assert res.returncode == 0, res.stderr


def test_alias_and_target_together_are_reported_even_when_skipping_field_check(tmp_path):
    res, _html = run_checker(ARTICLE % "  journal = {Computer},\n", tmp_path, "--skip-field-check")
    assert "fields 'journal' and 'journaltitle' are aliases" in res.stderr


def test_alias_target_type_supports_semi_alias_fields(tmp_path):
    bib = """@techreport{r,
  author = {Doe, Jane},
  title = {Report},
  institution = {Uni},
  type = {Tech report},
  isrn = {X},
  year = {2020},
}
"""
    res, _html = run_checker(bib, tmp_path)
    assert res.returncode == 0, res.stderr


def test_entry_types_without_field_lists_only_get_unknown_field_check(tmp_path):
    bib = """@artwork{w,
  author = {Doe, Jane},
  title = {Painting},
  journaltitle = {Not checked},
  owner = {jane},
}
"""
    res, _html = run_checker(bib, tmp_path)
    assert "unknown field 'owner'" in res.stderr
    assert "not supported" not in res.stderr


def test_html_lists_unset_optional_fields(tmp_path):
    bib = """@mastersthesis{m,
  author = {Doe, Jane},
  title = {Thesis},
  institution = {Uni},
  year = {2020},
  note = {Note},
}
"""
    _res, html = run_checker(bib, tmp_path)
    optional = html.split("Optional fields not set: ")[1].split("</div>")[0].split(", ")
    assert "type" in optional
    assert "subtitle" in optional
    assert "note" not in optional
    assert "author" not in optional
