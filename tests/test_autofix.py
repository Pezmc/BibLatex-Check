import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT_PATH = os.path.join(REPO_ROOT, "biblatex_check.py")


def run_fix(bib_content, tmp_path):
    bib_file = tmp_path / "test.bib"
    bib_file.write_bytes(bib_content.encode("utf-8"))
    result = subprocess.run(
        [sys.executable, SCRIPT_PATH, "-N", "-a", "", "--fix", "-b", str(bib_file)],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
    )
    return result, bib_file.read_bytes().decode("utf-8")


def test_fix_renames_bibtex_fields_in_place(tmp_path):
    bib = (
        "@article{a,\n"
        "  author = {Doe, Jane},\n"
        "  title = {School of Thought},\n"
        "  Journal = {Computer},\n"
        "  year = {2020},\n"
        "}\n"
        "\n"
        "@thesis{b,\n"
        "  author = {Doe, Jane},\n"
        "  title = {Thesis},\n"
        "  type = {phdthesis},\n"
        "\tschool={Uni},\n"
        "  address = {Ghent},\n"
        "  year = {2021},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert result.returncode == 0, result.stdout
    assert "Fixed 3 fields" in result.stdout
    assert fixed == (
        bib.replace("Journal = ", "journaltitle = ")
        .replace("\tschool=", "\tinstitution=")
        .replace("address = ", "location = ")
    )


def test_fix_skips_field_when_target_already_present(tmp_path):
    bib = (
        "@article{a,\n"
        "  author = {Doe, Jane},\n"
        "  title = {Title},\n"
        "  journal = {Comp.},\n"
        "  journaltitle = {Computer},\n"
        "  year = {2020},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 0 fields" in result.stdout
    assert fixed == bib


def test_fix_preserves_crlf_line_endings(tmp_path):
    bib = "@book{a,\r\n  title = {T},\r\n  address = {Ghent},\r\n}\r\n"
    _result, fixed = run_fix(bib, tmp_path)

    assert fixed == bib.replace("address", "location")
