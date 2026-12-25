import os
import re
import subprocess
import sys

import pytest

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


# Value: protects=types aliased only in requiredEntryFields (phdthesis, electronic, mvreference) get their target's field list; fails_when=resolveFieldListType stops following requiredEntryFields aliases or mvreference points at collection; why_new=field tests only use types with own lists or optionalEntryFields aliases; seam=none; no_claim=every field of every type list
def test_required_field_alias_types_are_checked_against_their_targets_field_list(tmp_path):
    bib = """@phdthesis{p,
  author = {Doe, Jane},
  title = {Thesis},
  school = {Uni},
  type = {PhD thesis},
  journaltitle = {Not a thesis field},
  year = {2020},
}
@electronic{e,
  author = {Doe, Jane},
  title = {Page},
  url = {http://example.org},
  publisher = {Not an online field},
  year = {2020},
}
@mvreference{r,
  editor = {Doe, Jane},
  title = {Encyclopedia},
  volumes = {3},
  pages = {1--2},
  year = {2020},
}
"""
    res, _html = run_checker(bib, tmp_path)
    assert "field 'journaltitle' is not supported by type 'phdthesis'" in res.stderr
    assert "field 'publisher' is not supported by type 'electronic'" in res.stderr
    assert "field 'pages' is not supported by type 'mvreference'" in res.stderr
    assert "WARNING: Found 3 problems." in res.stdout


# Value: protects=BibTeX alias fields of generic or supported fields (annote, pdf, key, archiveprefix, primaryclass) pass the check unfixed; fails_when=the skip or lookup uses the written name, not its alias target; why_new=field tests only use the school alias, which maps to a type field; seam=none; no_claim=address on types without location
def test_aliases_of_generic_and_supported_fields_are_accepted(tmp_path):
    fields = (
        "  annote = {n},\n  pdf = {a.pdf},\n  key = {k},\n"
        "  archiveprefix = {arXiv},\n  primaryclass = {cs.SE},\n"
    )
    res, _html = run_checker(ARTICLE % fields, tmp_path)
    assert res.returncode == 0, res.stderr


# Value: protects=the aux filter keeps uncited entries out of the alias and field checks while cited ones still get them; fails_when=a usedIds guard around the alias or unknown-field check is dropped; why_new=no aux test has field problems; seam=none; no_claim=HTML of uncited entries
def test_aux_filter_limits_field_checks_to_cited_entries(tmp_path):
    bib = (ARTICLE % "  owner = {jane},\n") + """
@article{uncited,
  author = {Doe, Jane},
  title = {Title},
  journal = {Computer},
  journaltitle = {Computer},
  year = {2020},
  timestamp = {2020-01-01},
}
"""
    aux_file = tmp_path / "test.aux"
    aux_file.write_text("\\citation{a}\n", encoding="utf-8")
    res, _html = run_checker(bib, tmp_path, "-a", str(aux_file))
    assert "unknown field 'owner'" in res.stderr
    assert "WARNING: Found 1 problems." in res.stdout


# Value: protects=the optional-fields list omits fields set under an alias or inherited via crossref; fails_when=unset optional fields are computed from written or own fields only; why_new=the HTML test entry has no alias or crossref; seam=none; no_claim=the order of the listed fields
def test_html_unset_optional_fields_count_aliases_and_crossref(tmp_path):
    bib = """@xref{parent,
  journaltitle = {Computer},
  volume = {40},
}
@article{child,
  author = {Doe, Jane},
  title = {Title},
  crossref = {parent},
  primaryclass = {cs.SE},
  year = {2020},
}
"""
    res, html = run_checker(bib, tmp_path)
    assert res.returncode == 0, res.stderr
    child = html.split("<div id='child'")[1]
    optional = child.split("Optional fields not set: ")[1].split("</div>")[0].split(", ")
    assert "number" in optional
    assert "volume" not in optional
    assert "eprintclass" not in optional


# Value: protects=a value wrapped after a comma onto a line holding "=" is not reported as a field; fails_when=continuation lines with "=" become field names that the unknown-field check flags; why_new=regression, base passes this file; seam=none; no_claim=lines wrapped without a trailing comma
def test_wrapped_value_with_equals_sign_is_not_an_unknown_field(tmp_path):
    res, _html = run_checker(ARTICLE % "  abstract = {We show that,\n    x = 5 holds},\n", tmp_path)
    assert "unknown field" not in res.stderr
    assert res.returncode == 0, res.stderr


# Value: a quoted value that wraps onto a line with "=" must not read as a new field
def test_wrapped_quoted_value_with_equals_sign_is_not_an_unknown_field(tmp_path):
    res, _html = run_checker(ARTICLE % '  abstract = "We show that,\n    x = 5 holds",\n', tmp_path)
    assert "unknown field" not in res.stderr
    assert res.returncode == 0, res.stderr


# Value: @string macros and @comment/@preamble blocks are not entries with fields
def test_string_comment_and_preamble_blocks_are_not_field_checked(tmp_path):
    bib = (
        '@string{ieee = "IEEE Press"}\n'
        "@string{acm,\n  acmpress = {ACM Press}\n}\n"
        "@comment{note,\n  jabref-meta = {x}\n}\n"
        + ARTICLE % ""
    )
    res, _html = run_checker(bib, tmp_path)
    assert "unknown field" not in res.stderr
    assert "not supported by type" not in res.stderr


# Value: an accent written as \" in a quoted value must not hide the fields after it
def test_escaped_quote_in_quoted_value_does_not_hide_later_fields(tmp_path):
    bib = '@article{a,\n  author = "M\\"uller, Jane",\n  title = {T},\n  journaltitle = {J},\n  year = {2020},\n}\n'
    res, _html = run_checker(bib, tmp_path)
    assert "missing field" not in res.stderr
    assert res.returncode == 0, res.stderr


# Value: a " inside a {...} value is text, not a quote delimiter
def test_quote_inside_braced_value_does_not_hide_later_fields(tmp_path):
    bib = '@article{a,\n  author = {Doe, Jane},\n  title = {A 12" record},\n  journaltitle = {J},\n  year = {2020},\n}\n'
    res, _html = run_checker(bib, tmp_path)
    assert "missing field" not in res.stderr
    assert res.returncode == 0, res.stderr


# Value: an unclosed brace hides the fields after it, so the entry must name that cause
def test_unbalanced_brace_is_reported(tmp_path):
    bib = '@article{a,\n  author = {Doe, Jane},\n  title = {Oops { brace},\n  journaltitle = {J},\n  year = {2020},\n}\n'
    res, _html = run_checker(bib, tmp_path)
    assert "unbalanced braces or quotes" in res.stderr


# Value: the data model allows dates, doi, url and eprint on every type (blx-dm.def)
def test_generic_date_and_link_fields_are_allowed_on_every_type(tmp_path):
    bib = (
        "@book{b,\n  author = {Doe, Jane},\n  title = {T},\n  year = {2020},\n"
        "  month = {6},\n  day = {1},\n  origyear = {1900},\n  urlyear = {2021},\n"
        "  doi = {10.1/x},\n  eprinttype = {arxiv},\n}\n"
    )
    res, _html = run_checker(bib, tmp_path)
    assert "unknown field" not in res.stderr
    assert "not supported" not in res.stderr


# Value: this tool reads citeulike-article-id itself, so it must not call it unknown
def test_citeulike_article_id_is_allowed(tmp_path):
    res, _html = run_checker(ARTICLE % "  citeulike-article-id = {123},\n", tmp_path)
    assert "unknown field" not in res.stderr


# Value: a brace at the start of a line that closes a value must not end the entry
def test_value_closed_at_line_start_keeps_later_fields(tmp_path):
    bib = (
        "@article{a,\n  author = {Doe, Jane},\n  abstract = {Line one\n},\n"
        "  title = {T},\n  journaltitle = {J},\n  year = {2020},\n}\n"
    )
    res, _html = run_checker(bib, tmp_path)
    assert "missing field" not in res.stderr
    assert "unbalanced" not in res.stderr


# Value: an entry whose closing brace is swallowed by an unclosed value is still reported
def test_entry_with_unclosed_value_is_reported_before_the_next_entry(tmp_path):
    bib = '@article{a,\n  title = {Oops { brace},\n  year = {2020},\n}\n' + ARTICLE % ""
    res, _html = run_checker(bib, tmp_path)
    assert "- a - unbalanced braces or quotes" in res.stderr


# Value: an escaped backslash before the closing quote does not keep the quote open
def test_quoted_value_ending_in_escaped_backslash_keeps_later_fields(tmp_path):
    bib = '@article{a,\n  author = {Doe, Jane},\n  title = "Path C:\\\\",\n  journaltitle = {J},\n  year = {2020},\n}\n'
    res, _html = run_checker(bib, tmp_path)
    assert "missing field" not in res.stderr
    assert res.returncode == 0, res.stderr


# Value: an empty bib file is a clean run, not a crash
def test_empty_file_is_clean(tmp_path):
    res, _html = run_checker("", tmp_path)
    assert res.returncode == 0, res.stderr


# Value: a value and its entry closing together on one "}}" line still ends the entry
def test_value_and_entry_closing_on_one_line_keeps_the_entry(tmp_path):
    bib = (
        "@article{a,\n  author = {Doe, Jane},\n  title = {T},\n  journaltitle = {J},\n"
        "  year = {2020},\n  publisher = {P},\n  abstract = {multi\n}}\n"
    )
    res, _html = run_checker(bib, tmp_path)
    assert "field 'publisher' is not supported by type 'article'" in res.stderr
    assert "unbalanced" not in res.stderr


# Value: text after the brace that closes an entry is a comment, even with a stray {
def test_brace_in_comment_after_closing_brace_is_ignored(tmp_path):
    res, _html = run_checker(ARTICLE.replace("%s}", "} % see {draft"), tmp_path)
    assert "unbalanced" not in res.stderr
    assert res.returncode == 0, res.stderr


# Value: @comment text that looks like an alias and its target is not an alias conflict
def test_comment_block_is_not_checked_for_alias_conflicts(tmp_path):
    bib = "@comment{c,\n  journal = {old},\n  journaltitle = {new},\n}\n" + ARTICLE % ""
    res, _html = run_checker(bib, tmp_path)
    assert "are aliases" not in res.stderr
    assert res.returncode == 0, res.stderr


# Value: biblatex splits eventdate into parts (blx-dm.def), so eventyear is valid on proceedings
def test_event_date_parts_are_allowed_where_eventdate_is(tmp_path):
    bib = (
        "@inproceedings{p,\n  author = {Doe, Jane},\n  title = {T},\n  booktitle = {B},\n"
        "  year = {2020},\n  eventyear = {2019},\n  eventendmonth = {6},\n}\n"
    )
    res, html = run_checker(bib, tmp_path)
    assert "eventyear" not in res.stderr
    assert "eventendmonth" not in res.stderr
    optional = re.search(r"Optional fields not set: ([^<]*)", html).group(1)
    assert "eventdate" in optional
    assert "eventyear" not in optional


# Value: the date parts stay tied to their date field, so eventyear on @article is still flagged
def test_event_date_parts_are_not_supported_without_eventdate(tmp_path):
    res, _html = run_checker(ARTICLE % "  eventyear = {2019},\n", tmp_path)
    assert "field 'eventyear' is not supported by type 'article'" in res.stderr


# Value: blx-dm.def allows volume on multi-volume works and author on @mvcollection
def test_multivolume_fields_from_the_data_model_are_allowed(tmp_path):
    bib = (
        "@mvbook{m,\n  author = {Doe, Jane},\n  title = {T},\n  year = {2020},\n  volume = {2},\n}\n"
        "@mvcollection{c,\n  author = {Doe, Jane},\n  editor = {Roe, R},\n  title = {T},\n"
        "  year = {2020},\n  volume = {2},\n}\n"
    )
    res, _html = run_checker(bib, tmp_path)
    assert "not supported" not in res.stderr


# Value: a % comment line between fields is not value text, so an unmatched { or " in it
# does not swallow the fields after it
def test_comment_line_with_unmatched_brace_or_quote_is_ignored(tmp_path):
    bib = (
        "@article{a,\n  author = {Doe, Jane},\n  % A comment with an unmatched { brace\n"
        '  % and a stray " quote\n  title = {Title},\n  journaltitle = {Computer},\n'
        "  year = {2020},\n}\n"
    )
    res, _html = run_checker(bib, tmp_path)
    assert "PROBLEM" not in res.stderr
    assert res.returncode == 0, res.stderr


# Value: an inline % comment after a field is not value text, but a % inside a value is
def test_inline_comment_after_a_field_is_ignored(tmp_path):
    bib = (
        "@article{a,\n  author = {Doe, Jane},\n  year = {2020}, % see {draft,\n"
        "  title = {50% Off},\n  journaltitle = {Computer},\n}\n"
    )
    res, _html = run_checker(bib, tmp_path)
    assert "PROBLEM" not in res.stderr
    assert res.returncode == 0, res.stderr


# Value: protects=every key of a multi-key \citation is checked and \nocite{*} checks all entries; fails_when=the aux list is split on ", " only or "*" is taken as an entry id; why_new=aux tests cite one key per line; seam=none; no_claim=biblatex \abx@aux@cite lines
@pytest.mark.parametrize("citation", ["a,b", "a, b", "*"])
def test_aux_multi_key_and_nocite_all(citation, tmp_path):
    bib = ARTICLE % "  owner = {jane},\n"
    bib += bib.replace("{a,", "{b,")
    aux_file = tmp_path / "test.aux"
    aux_file.write_text("\\citation{%s}\n" % citation, encoding="utf-8")
    res, _html = run_checker(bib, tmp_path, "-a", str(aux_file))
    assert "WARNING: Found 2 problems." in res.stdout
