import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT_PATH = os.path.join(REPO_ROOT, "biblatex_check.py")


def run_checker(bib_content, aux_content=None, tmp_path=None):
    bib_file = tmp_path / "test.bib"
    bib_file.write_text(bib_content, encoding="utf-8")
    cmd = [sys.executable, SCRIPT_PATH, "-b", str(bib_file)]
    if aux_content is not None:
        aux_file = tmp_path / "test.aux"
        aux_file.write_text(aux_content, encoding="utf-8")
        cmd.extend(["-a", str(aux_file)])
    else:
        cmd.extend(["-a", ""])
    return subprocess.run(cmd, capture_output=True, text=True, cwd=str(tmp_path))


def test_xref_entry_with_crossref_article(tmp_path):
    bib = """@xref{computer,
  journaltitle = {Computer},
  publisher = {{IEEE}},
  issn = {0018-9162},
}

@article{Bowman2007a,
  title = {Virtual Reality},
  subtitle = {How Much Immersion Is Enough?},
  author = {Doug A. Bowman and Ryan P. McMahan},
  crossref = {computer},
  volume = 40,
  number = 7,
  date = {2007-07},
  doi = {10.1109/MC.2007.257},
  url = {http://ieeexplore.ieee.org/xpl/articleDetails.jsp?arnumber=4287241&sortType%3Dasc_p_Sequence%26filter%3DAND%28p_IS_Number%3A4287226%29}
}
"""
    res = run_checker(bib, tmp_path=tmp_path)
    assert res.returncode == 0, res.stderr
    assert "PROBLEM:" not in res.stderr


def test_crossref_target_defined_after_child(tmp_path):
    bib = """@article{Bowman2007a,
  title = {Virtual Reality},
  author = {Doug A. Bowman and Ryan P. McMahan},
  crossref = {computer},
  date = {2007-07}
}

@xref{computer,
  journaltitle = {Computer},
  publisher = {{IEEE}},
}
"""
    res = run_checker(bib, tmp_path=tmp_path)
    assert res.returncode == 0, res.stderr
    assert "PROBLEM:" not in res.stderr


def test_crossref_proceedings_title_maps_to_booktitle(tmp_path):
    bib = """@inproceedings{smith2020paper,
  author = {Smith, Jane},
  title = {A Paper},
  crossref = {proc2020},
}

@proceedings{proc2020,
  title = {Proceedings of TestConf},
  year = {2020},
}
"""
    res = run_checker(bib, tmp_path=tmp_path)
    assert res.returncode == 0, res.stderr
    assert "PROBLEM:" not in res.stderr


def test_crossref_still_reports_missing_fields_and_handles_aux(tmp_path):
    bib = """@xref{incomplete,
  publisher = {{IEEE}},
}

@article{Bowman2007a,
  title = {Virtual Reality},
  author = {Doug A. Bowman and Ryan P. McMahan},
  crossref = {incomplete},
  date = {2007-07},
}
"""
    aux = "\\citation{Bowman2007a}\n"
    res = run_checker(bib, aux_content=aux, tmp_path=tmp_path)
    assert res.returncode != 0
    assert "missing field 'journaltitle/journal'" in res.stderr


def test_crossref_cycle_does_not_hang(tmp_path):
    bib = """@article{a,
  title = {T},
  author = {Doe, John},
  journaltitle = {J},
  date = {2020},
  crossref = {b},
}

@article{b,
  title = {T},
  author = {Doe, John},
  journaltitle = {J},
  date = {2020},
  crossref = {a},
}
"""
    bib_file = tmp_path / "test.bib"
    bib_file.write_text(bib, encoding="utf-8")
    res = subprocess.run(
        [sys.executable, SCRIPT_PATH, "-a", "", "-b", str(bib_file)],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
        timeout=10,
    )
    assert res.returncode == 0, res.stderr


def test_parent_title_does_not_satisfy_child_title(tmp_path):
    bib = """@inproceedings{p1,
  author = {Smith, Jane},
  crossref = {proc2020},
  date = {2020},
}

@proceedings{proc2020,
  title = {Proceedings of TestConf},
  year = {2020},
}
"""
    res = run_checker(bib, tmp_path=tmp_path)
    assert res.returncode != 0
    assert "missing field 'title'" in res.stderr
    assert "missing field 'booktitle'" not in res.stderr


def test_conference_alias_inherits_booktitle(tmp_path):
    bib = """@conference{c1,
  author = {Smith, Jane},
  title = {A Paper},
  crossref = {proc2020},
}

@proceedings{proc2020,
  title = {Proceedings of TestConf},
  year = {2020},
}
"""
    res = run_checker(bib, tmp_path=tmp_path)
    assert res.returncode == 0, res.stderr


def test_stray_field_line_after_entry_does_not_change_it(tmp_path):
    bib = """@article{a1,
  author = {Doe, John},
  journal = {J},
  date = {2020}
}

title = {x},
"""
    res = run_checker(bib, tmp_path=tmp_path)
    assert res.returncode != 0
    assert "missing field 'title'" in res.stderr


def test_existing_input_bib_expected_problem_count():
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
