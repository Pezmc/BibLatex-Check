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


# Value: protects=no duplicate target field when the target shares a line with another field or sits on the @ line; fails_when=target presence only reads the first field at the start of each line; why_new=other skip tests put each field on its own line; seam=none; no_claim=renaming fields that share a line (covered elsewhere)
def test_fix_skips_when_target_shares_a_line(tmp_path):
    bib = (
        "@article{a,\n"
        "  journal = {A}, journaltitle = {B},\n"
        "}\n"
        "\n"
        "@article{b, journaltitle = {C},\n"
        "  journal = {D},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 0 fields" in result.stdout
    assert fixed == bib


# Value: protects=only real field names count as an existing target; fails_when=target presence matches name= text inside values or comments, or misses a name whose = is on the next line; why_new=other skip tests only use plain one-line fields; seam=none; no_claim=a value containing ", name =" still counts as a field
def test_fix_target_presence_ignores_values_and_comments(tmp_path):
    bib = (
        "@book{a,\n"
        "  address = {Ghent},\n"
        "  url = {http://e.org/?location=main},\n"
        "% journaltitle = {old}\n"
        "  journal = {J},\n"
        "}\n"
        "\n"
        "@book{b,\n"
        "  location\n"
        "    = {Paris},\n"
        "  address = {X},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 2 fields" in result.stdout
    assert fixed == bib.replace("  address = {Ghent}", "  location = {Ghent}").replace(
        "  journal = {J}", "  journaltitle = {J}"
    )


# Value: protects=--fix only rewrites real entries; fails_when=text before the first entry or a multi-line @comment/@preamble block is treated as an entry, or a BOM hides the first entry; why_new=every other test starts with a plain @ entry; seam=none; no_claim=multi-line @string blocks
def test_fix_leaves_non_entry_text_alone(tmp_path):
    bib = (
        "﻿address = free text before any entry\n"
        "@comment{\n"
        "  journal = {commented out},\n"
        "}\n"
        "@Preamble{\n"
        "  school = {not a field},\n"
        "}\n"
        "@book{a,\n"
        "  address = {Ghent},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 1 fields" in result.stdout
    assert fixed == bib.replace("  address = {Ghent}", "  location = {Ghent}")


# Value: protects=--fix ends each entry at its closing brace and skips only exact @comment/@preamble types; fails_when=entries run to the next @ line (notes after "}" renamed, or a stray target there blocks a rename) or the skip is a prefix match that drops @commentary; why_new=other tests have no text between entries and no type that starts with "comment"; seam=none; no_claim=entries inside a multi-line @comment block
def test_fix_stops_at_entry_close_and_matches_exact_types(tmp_path):
    bib = (
        "@article{a,\n"
        "  journal = {J},\n"
        "}\n"
        "address = my note\n"
        "journaltitle = stray note\n"
        "@commentary{c,\n"
        "  school = {S},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 2 fields" in result.stdout
    assert fixed == bib.replace("  journal = ", "  journaltitle = ").replace(
        "  school = ", "  institution = "
    )


# Value: protects=no duplicate target field when the target is indented with a non-breaking space; fails_when=the target scan accepts only spaces and tabs while the rename accepts any whitespace; why_new=other tests indent with spaces or tabs only; seam=none; no_claim=other Unicode spaces
def test_fix_sees_target_indented_with_nbsp(tmp_path):
    bib = "@article{a,\n  journal = {J},\n\u00a0 journaltitle = {T},\n}\n"
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 0 fields" in result.stdout
    assert fixed == bib


# Value: protects=--fix never edits text inside a field value or an @string macro; fails_when=a value line that looks like "journal = {...}" is renamed, or an @string macro named like a field is renamed and its references break; why_new=other tests keep every value on one line and have no @string; seam=none; no_claim=values with unbalanced or escaped braces
def test_fix_leaves_values_and_string_macros_alone(tmp_path):
    bib = (
        "@string{\n"
        "  journal = {Nature}\n"
        "}\n"
        "@article{a,\n"
        "  title = {An example:\n"
        "    journal = {Computer}},\n"
        "  note = \"A note:\n"
        "    address = {Ghent}\",\n"
        "  address = {Paris},\n"
        "}\n"
        "@book(b,\n"
        "  school = {S},\n"
        ")\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 2 fields" in result.stdout
    assert fixed == bib.replace("  address = {Paris}", "  location = {Paris}").replace(
        "  school = ", "  institution = "
    )


# Value: protects=--fix finds where entries and values end for (...) entries and despite quotes in % comments; fails_when=a ( entry ends at the first balanced braces or never ends, or a quote in a % comment line flips the value tracking; why_new=other ( tests have no braced value before the field and no text after the entry, and no comment holds a quote; seam=none; no_claim=% comments that hold braces in other positions
def test_fix_tracks_paren_entries_and_ignores_comment_quotes(tmp_path):
    bib = (
        "@book(b,\n"
        "  title = {Title},\n"
        "  address = {Paris},\n"
        ")\n"
        "@book(c,\n"
        '  title = "T",\n'
        ")\n"
        "address = a note\n"
        "@article{a,\n"
        '% a "quoted comment\n'
        '  note = "Example:\n'
        "  address = {Ghent}\",\n"
        "  journal = {J},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 2 fields" in result.stdout
    assert fixed == bib.replace("  address = {Paris}", "  location = {Paris}").replace(
        "  journal = ", "  journaltitle = "
    )


# Value: protects=--fix only reads real entry fields, wherever they sit; fails_when=an "@" line or "name =" text inside a value is taken as an entry or a field (renaming value text or blocking a real rename), or a field after "{" on the @ line, after a comma on a shared line, or with "=" on the next line is missed; why_new=other tests keep each field first on its own line and no value holds "@" or "name ="; seam=none; no_claim=malformed entries with unbalanced braces
def test_fix_finds_fields_anywhere_and_ignores_value_text(tmp_path):
    bib = (
        "@article{a, journal = {J}, school = {S},\n"
        "  address\n"
        "    = {Ghent},\n"
        "}\n"
        "@misc{b,\n"
        "  title = {An example of {location = Paris}},\n"
        "  note = {Cite it as\n"
        "@book{example,\n"
        "  address = {Paris},\n"
        "}},\n"
        "  address = {Ghent},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 4 fields" in result.stdout
    assert fixed == (
        "@article{a, journaltitle = {J}, institution = {S},\n"
        "  location\n"
        "    = {Ghent},\n"
        "}\n"
        "@misc{b,\n"
        "  title = {An example of {location = Paris}},\n"
        "  note = {Cite it as\n"
        "@book{example,\n"
        "  address = {Paris},\n"
        "}},\n"
        "  location = {Ghent},\n"
        "}\n"
    )


# Value: protects=--fix reads @comment bodies as plain text and finds every real entry; fails_when=a % or " in an @comment hides every later entry, an entry after another on the same line or with a line break after "@" is missed, a \\" (escaped backslash) does not end a quoted value, a % in an entry key is read as a comment, or a % comment between a field name and "=" hides the field; why_new=no other test has these in one file; seam=none; no_claim=@comment blocks with unbalanced braces
def test_fix_handles_comment_bodies_and_entry_forms(tmp_path):
    bib = (
        "@comment{Coverage is 100% complete}\n"
        '@comment{He said "hi}\n'
        "@misc{a, title = {A}} @article{b, journal = {J}}\n"
        '@misc{e, title = "Break \\\\", note = "Keep, address = text", school = {S}}\n'
        "@thesis{d,\n"
        "  school % where\n"
        "    = {S},\n"
        "}\n"
        "@\n"
        "article{f, journal = {J}}\n"
        "@article{doi:10.1%2Fx,\n"
        "  address = {A},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 5 fields" in result.stdout
    assert fixed == (
        bib.replace("journal = {J}", "journaltitle = {J}")
        .replace("school = {S}}", "institution = {S}}")
        .replace("  school % where", "  institution % where")
        .replace("  address = {A}", "  location = {A}")
    )


# Value: protects=--fix never guesses past a quoted value that ends in an odd run of backslashes; fails_when=such a value ("C:\" in valid BibTeX, or an unbraced \" accent) is read one way and the rest of the file is scanned with the wrong quote state, creating a duplicate field or renaming value text; why_new=no other test has a backslash before a closing quote; seam=none; no_claim=renames after that point (they are skipped on purpose)
def test_fix_stops_at_an_ambiguous_quoted_value(tmp_path):
    bib = (
        "@article{a,\n"
        "  journal = {J},\n"
        "}\n"
        "@article{b,\n"
        "  journal = {J},\n"
        '  note = "C:\\",\n'
        "  journaltitle = {T},\n"
        "}\n"
        '@book{c, title = "A \\"{o}, address = hidden", address = {Ghent}}\n'
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 1 fields" in result.stdout
    assert fixed == bib.replace("  journal = {J},\n}", "  journaltitle = {J},\n}", 1)


# Value: protects=--fix stays fast on runs of % comment lines inside an entry; fails_when=the gap before a field name is skipped with a backtracking regex, which goes exponential when no field follows the comments; why_new=no other test has a long comment run; seam=none; no_claim=timing on very slow machines
def test_fix_is_fast_on_comment_runs(tmp_path):
    bib = "@article{b,\n  journal = {J},\n" + "%% comment\n" * 40 + "%" * 60 + "\n}\n"
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 1 fields" in result.stdout
    assert fixed == bib.replace("journal = ", "journaltitle = ")


def test_fix_renames_in_bom_first_entry(tmp_path):
    bib = "﻿@book{a,\n  address = {Ghent},\n}\n"
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 1 fields" in result.stdout
    assert fixed == bib.replace("address", "location")


def test_fix_preserves_crlf_line_endings(tmp_path):
    bib = "@book{a,\r\n  title = {T},\r\n  address = {Ghent},\r\n}\r\n"
    _result, fixed = run_fix(bib, tmp_path)

    assert fixed == bib.replace("address", "location")


# Value: protects=target-present check is scoped to the entry, not the file; fails_when=presentFields is computed file-wide so an entry's journal is left unrenamed because another entry has journaltitle; why_new=existing skip test has a single entry and the multi-entry test has no target field in any entry; seam=none; no_claim=entry splitting on non-@ boundaries such as multi-line @string
def test_fix_target_in_other_entry_does_not_block_rename(tmp_path):
    bib = (
        "@article{a,\n"
        "  journaltitle = {Computer},\n"
        "}\n"
        "\n"
        "@article{b,\n"
        "  journal = {Computer},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 1 fields" in result.stdout
    assert fixed == bib.replace("  journal = ", "  journaltitle = ")


# Value: protects=no duplicate target field when the existing target uses different case; fails_when=presentFields stops lowercasing names so JournalTitle is not seen and journal is renamed into a duplicate; why_new=existing skip test uses an all-lowercase target; seam=none; no_claim=case handling of the renamed field itself (covered by Journal in the first test)
def test_fix_skips_field_when_target_present_in_other_case(tmp_path):
    bib = (
        "@article{a,\n"
        "  journal = {Comp.},\n"
        "  JournalTitle = {Computer},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 0 fields" in result.stdout
    assert fixed == bib


# Value: protects=--fix on an unreadable bib file reports a clean error and non-zero exit; fails_when=the IOError handler around fixBibFile is removed or swallows the error and continues; why_new=no test runs --fix against a missing file; seam=none; no_claim=write-permission failures
def test_fix_missing_file_reports_error(tmp_path):
    missing = tmp_path / "missing.bib"
    result = subprocess.run(
        [sys.executable, SCRIPT_PATH, "-N", "-a", "", "--fix", "-b", str(missing)],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
    )

    assert result.returncode != 0
    assert "ERROR: Could not fix '{}'".format(missing) in result.stdout
    assert "Traceback" not in result.stderr
    assert not missing.exists()


# Value: protects=a plain check run never rewrites the user's bib file; fails_when=--fix defaults to on or the fix branch runs unconditionally; why_new=every existing --fix-less test asserts only checker output, and renaming is invisible there because aliases make journal and journaltitle check identically; seam=none; no_claim=HTML output side effects
def test_check_without_fix_leaves_file_untouched(tmp_path):
    bib = "@book{a,\n  title = {T},\n  address = {Ghent},\n}\n"
    bib_file = tmp_path / "test.bib"
    bib_file.write_bytes(bib.encode("utf-8"))
    result = subprocess.run(
        [sys.executable, SCRIPT_PATH, "-N", "-a", "", "-b", str(bib_file)],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
    )

    assert "Fixed" not in result.stdout
    assert bib_file.read_bytes().decode("utf-8") == bib


# Value: protects=--fix with nothing to rename neither rewrites the file nor skips the check that follows; fails_when=the fixedCount write guard is dropped (file rewritten, mtime bumped) or main returns right after fixing; why_new=existing tests compare only content (identical rewrite passes) and the happy-path test has no problems to report; seam=none; no_claim=which problems the check reports beyond the count
def test_fix_without_renames_keeps_file_and_still_checks(tmp_path):
    bib = "@book{a,\n  author = {Doe, Jane},\n  year = {2020},\n}\n"
    bib_file = tmp_path / "test.bib"
    bib_file.write_bytes(bib.encode("utf-8"))
    os.utime(bib_file, (1, 1))
    result = subprocess.run(
        [sys.executable, SCRIPT_PATH, "-N", "-a", "", "--fix", "-b", str(bib_file)],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
    )

    assert "Fixed 0 fields" in result.stdout
    assert bib_file.stat().st_mtime == 1
    assert result.returncode != 0
    assert "WARNING: Found 1 problems." in result.stdout


def test_fix_renames_newer_field_aliases(tmp_path):
    bib = (
        "@misc{a,\n"
        "  annote = {A},\n"
        "  archiveprefix = {arXiv},\n"
        "  primaryclass = {cs.SE},\n"
        "  key = {k},\n"
        "  pdf = {a.pdf},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "Fixed 5 fields" in result.stdout
    assert fixed == (
        bib.replace("annote", "annotation")
        .replace("archiveprefix", "eprinttype")
        .replace("primaryclass", "eprintclass")
        .replace("  key", "  sortkey")
        .replace("pdf =", "file =")
    )


def test_fix_renames_hard_entry_type_aliases(tmp_path):
    bib = (
        "@Conference{a,\n  title = {T},\n}\n"
        "@electronic{b,\n  title = {T},\n}\n"
        "@ www {c,\n  title = {T},\n}\n"
        "@phdthesis{d,\n  title = {T},\n}\n"
    )
    result, fixed = run_fix(bib, tmp_path)

    assert "0 fields and 3 entry types" in result.stdout
    assert fixed == (
        bib.replace("@Conference", "@inproceedings")
        .replace("@electronic", "@online")
        .replace("@ www", "@ online")
    )


# Value: a BOM-led file still gets its first entry type renamed
def test_fix_renames_entry_type_after_bom(tmp_path):
    bib = "﻿@www{a,\n  author = {Doe, Jane},\n  title = {T},\n  url = {http://x},\n  year = {2020},\n}\n"
    result, fixed = run_fix(bib, tmp_path)
    assert "Fixed 0 fields and 1 entry types" in result.stdout
    assert fixed.startswith("﻿@online{a,")


# Value: --fix must never rewrite text inside a wrapped field value
def test_fix_leaves_wrapped_value_lines_alone(tmp_path):
    bib = (
        "@article{a,\n"
        "  abstract = {We map each\n"
        "    key = value pair},\n"
        "  address = {Ghent},\n"
        "}\n"
    )
    result, fixed = run_fix(bib, tmp_path)
    assert "Fixed 1 fields" in result.stdout
    assert fixed == bib.replace("  address", "  location")


# Value: @string macro names are not fields, so renaming them breaks every reference
def test_fix_leaves_string_macros_alone(tmp_path):
    bib = '@string{\n  key = "Some Press"\n}\n\n@book{a,\n  publisher = key,\n}\n'
    _result, fixed = run_fix(bib, tmp_path)
    assert fixed == bib


# Value: an @ line inside a field value is text, not a new entry to retype
def test_fix_leaves_at_lines_inside_values_alone(tmp_path):
    bib = "@misc{a,\n  note = {Text\n@www{literal}\n  },\n}\n"
    _result, fixed = run_fix(bib, tmp_path)
    assert fixed == bib


# Value: a target set after a wrapped value closes, on the same line, still blocks the rename
def test_fix_sees_target_after_a_wrapped_value_on_one_line(tmp_path):
    bib = "@article{a,\n  journal = {Old},\n  abstract = {multi\n    line}, journaltitle = {New},\n}\n"
    _result, fixed = run_fix(bib, tmp_path)
    assert fixed == bib


# Value: an @ line inside an open "..." value is text, not a new entry to retype
def test_fix_leaves_at_lines_inside_quoted_values_alone(tmp_path):
    bib = '@misc{a,\n  note = "Text\n@www{literal}\n",\n}\n'
    _result, fixed = run_fix(bib, tmp_path)
    assert fixed == bib
