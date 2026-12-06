#!/usr/bin/env python

"""
BibLaTeX check on missing fields and consistent name conventions,
especially developed for requirements in Computer Science.
"""

__author__ = "Pez Cuckow"
__version__ = "1.2.0"
__credits__ = ["Pez Cuckow", "BibTex Check 0.2.0 by Fabian Beck"]
__license__ = "MIT"
__email__ = "email<at>pezcuckow.com"

####################################################################
# Properties (please change according to your needs)
####################################################################

# links
citeulikeUsername = ""  # if no username is provided, no CiteULike links appear
citeulikeHref = "http://www.citeulike.org/user/" + citeulikeUsername + "/article/"

libraries = [
    ("Scholar", "http://scholar.google.de/scholar?hl=en&q="),
    ("Google", "https://www.google.com/search?q="),
    ("DBLP", "http://dblp.org/search/index.php#query="),
    ("IEEE", "http://ieeexplore.ieee.org/search/searchresult.jsp?queryText="),
    ("ACM", "http://dl.acm.org/results.cfm?query="),
]

# fields that are required for a specific type of entry
requiredEntryFields = {
    "article": ["author", "title", "journaltitle/journal", "year/date"],
    "book": ["author", "title", "year/date"],
    "mvbook": "book",
    "inbook": ["author", "title", "booktitle", "year/date"],
    "bookinbook": "inbook",
    "suppbook": "inbook",
    "booklet": ["author/editor", "title", "year/date"],
    "collection": ["editor", "title", "year/date"],
    "mvcollection": "collection",
    "incollection": ["author", "title", "booktitle", "year/date"],
    "suppcollection": "incollection",
    "manual": ["author/editor", "title", "year/date"],
    "misc": ["author/editor", "title", "year/date"],
    "online": ["author/editor", "title", "year/date", "url"],
    "patent": ["author", "title", "number", "year/date"],
    "periodical": ["editor", "title", "year/date"],
    "suppperiodical": "article",
    "proceedings": ["title", "year/date"],
    "mvproceedings": "proceedings",
    "inproceedings": ["author", "title", "booktitle", "year/date"],
    "reference": "collection",
    "mvreference": "collection",
    "inreference": "incollection",
    "report": ["author", "title", "type", "institution", "year/date"],
    "thesis": ["author", "title", "type", "institution", "year/date"],
    "unpublished": ["author", "title", "year/date"],
    "xdata": [],
    "xref": [],
    # semi aliases (differing fields)
    "mastersthesis": ["author", "title", "institution", "year/date"],
    "techreport": ["author", "title", "institution", "year/date"],
    # other aliases
    "conference": "inproceedings",
    "electronic": "online",
    "phdthesis": "mastersthesis",
    "www": "online",
    "school": "mastersthesis",
}

# BibLaTeX has backwards compatibility with BibTeX for these fiends
fieldAliases = {
    "school": "institution",
    "address": "location",
    "journal": "journaltitle",
}

####################################################################

import string
import re
import sys
from optparse import OptionParser

### Backport Python 3 open(encoding="utf-8") to Python 2 ###
# based on http://stackoverflow.com/questions/10971033/backporting-python-3-openencoding-utf-8-to-python-2

if sys.version_info[0] > 2:
    # py3k
    pass
else:
    # py2
    import codecs
    import warnings

    reload(sys)  # pylint: disable=undefined-variable
    sys.setdefaultencoding("utf8")  # pylint: disable=no-member

    def open(
        file,
        mode="r",
        buffering=-1,
        encoding=None,
        errors=None,
        newline=None,
        closefd=True,
        opener=None,
    ):
        if newline is not None:
            warnings.warn("newline is not supported in py2")
        if not closefd:
            warnings.warn("closefd is not supported in py2")
        if opener is not None:
            warnings.warn("opener is not supported in py2")
        return codecs.open(
            filename=file,
            mode=mode,
            encoding=encoding,
            errors=errors,
            buffering=buffering,
        )


options = None
usedIds = set()

### Methods ###

removePunctuationMap = dict((ord(char), None) for char in string.punctuation)


def resolveAliasedRequiredFields(entryRequiredFields, requiredFieldsDict):
    # Aliases use a string to point at another set of fields
    while isinstance(entryRequiredFields, str):
        entryRequiredFields = requiredFieldsDict.get(entryRequiredFields)

    return entryRequiredFields


# An entry header such as "@article{" or "@book (" outside any other entry
entryHeaderPattern = re.compile(r"@\s*([A-Za-z]\w*)\s*([{(])")
fieldNamePattern = re.compile(r"[A-Za-z_-]+")
commentPattern = re.compile(r"%[^\n\r]*")
outsideMarkPattern = re.compile(r"[@%]")


def skipGap(text, i):
    """Return the index of the first character at or after i that is not whitespace or a % comment."""
    while i < len(text):
        if text[i].isspace():
            i += 1
        elif text[i] == "%":
            i = commentPattern.match(text, i).end()
        else:
            break
    return i


def findEntryFields(text, start, closer, raw):
    """Find the field names of the entry whose body starts at `start`.

    Returns the (start, end) span of each field name, skipping anything inside
    {} or "" values and % comments, the index just past the entry's closer, and
    whether the entry is ambiguous. A raw body (@comment) is plain text that only
    has to balance its braces.
    """
    fields = []
    depth = 0
    inQuote = False
    ambiguous = False
    inKey = True  # the entry key, which may hold a "%", runs to the first "," or line end
    expectField = False  # a field name may follow each ","
    i = start
    while i < len(text):
        char = text[i]
        if not depth and not inQuote:
            if expectField:
                expectField = False
                name = fieldNamePattern.match(text, skipGap(text, i))
                if name:
                    afterName = skipGap(text, name.end())
                    if afterName < len(text) and text[afterName] == "=":
                        fields.append(name.span())
                        i = afterName + 1
                        continue
            if char == closer:
                return fields, i + 1, ambiguous
            if not raw and char == ",":
                expectField = True
                inKey = False
            elif char in "\n\r":
                inKey = False
            elif not raw and not inKey and char == "%":
                i = commentPattern.match(text, i).end()
                continue
        if char == "{":
            depth += 1
        elif char == "}" and depth:
            depth -= 1
        elif char == '"' and not depth and not raw:
            inQuote = not inQuote
            # A quoted value ending in an odd run of backslashes reads either as a
            # string ending in "\" or as an unbraced \" accent, so it can't be trusted
            backslashStart = i
            while text[backslashStart - 1] == "\\":
                backslashStart -= 1
            if (i - backslashStart) % 2:
                ambiguous = True
        i += 1
    return fields, len(text), ambiguous


def fixBibFile(bibFile):
    """Rewrite BibTeX field names to their BibLaTeX names in place."""
    with open(bibFile, "r", encoding="utf8", newline="") as fh:
        text = fh.read()

    renames = []
    position = 0
    while True:
        # Outside entries, look for the next "@", skipping % comment lines
        mark = outsideMarkPattern.search(text, position)
        if not mark:
            break
        if mark.group() == "%":
            position = commentPattern.match(text, mark.start()).end()
            continue
        header = entryHeaderPattern.match(text, mark.start())
        if not header:
            position = mark.start() + 1
            continue

        entryType = header.group(1).lower()
        closer = "}" if header.group(2) == "{" else ")"
        fields, position, ambiguous = findEntryFields(
            text, header.end(), closer, raw=entryType == "comment"
        )
        # From an ambiguous quoted value on, entries can't be told apart from value text
        if ambiguous:
            break
        # @comment, @preamble and @string blocks hold no entry fields
        if entryType in ("comment", "preamble", "string"):
            continue
        names = [text[fieldStart:fieldEnd].lower() for fieldStart, fieldEnd in fields]
        presentNames = set(names)
        for (fieldStart, fieldEnd), name in zip(fields, names):
            target = fieldAliases.get(name)
            # Leave the field alone if the entry already has the BibLaTeX name
            if target and target not in presentNames:
                renames.append((fieldStart, fieldEnd, target))

    if renames:
        parts = []
        last = 0
        for fieldStart, fieldEnd, target in renames:
            parts += [text[last:fieldStart], target]
            last = fieldEnd
        parts.append(text[last:])
        with open(bibFile, "w", encoding="utf8", newline="") as fh:
            fh.write("".join(parts))

    return len(renames)


def generateEntryProblemsHTML(
    itemHTML, itemId, type, articleId, title, problems, author, lineNumber
):
    cleanedTitle = title.translate(removePunctuationMap)
    html = "<div id='" + itemId + "' class='problem severe" + str(len(problems)) + "'>"
    html += "<h2>" + itemId + " (" + type + ")</h2> "
    html += "<div class='links'>"
    if citeulikeUsername:
        html += (
            "<a href='"
            + citeulikeHref
            + articleId
            + "' target='_blank'>CiteULike</a> |"
        )

    librariesList = []
    for name, site in libraries:
        librariesList.append(
            " <a href='" + site + cleanedTitle + "' target='_blank'>" + name + "</a>"
        )
    html += " | ".join(librariesList)

    html += "</div>"
    html += "<div class='reference'>" + title + " (" + author + ")"
    html += "</div>"
    html += "<ul>"

    for subproblem in problems:
        html += "<li>" + subproblem + "</li>"
        if not options.no_console:
            errorMessage = "PROBLEM: {}:{} - {} - {}\n".format(
                options.bibFile, lineNumber, itemId, subproblem
            )
            sys.stderr.write(errorMessage)

    html += "</ul>"
    html += "<form class='problem_control'><label>checked</label><input type='checkbox' class='checked'/></form>"
    html += "<div class='bibtex_toggle'>Current BibLaTex Entry</div>"
    html += "<div class='bibtex'>" + itemHTML + "</div>"
    html += "</div>"

    return html


### Globals ###

entriesIds = []
entriesProblemsHTML = []
parsedEntries = []
entriesById = {}

entryArticleId = ""
entryAuthor = ""
entryFields = []
entryFieldValues = {}
entryHTML = ""
entryId = ""
entryProblems = []
entryTitle = ""
entryType = ""

counterFlawedNames = 0
counterMissingCommas = 0
counterMissingFields = 0
counterNonUniqueId = 0
counterWrongFieldNames = 0
counterWrongTypes = 0

lastLine = 0

BOOK_CONTAINER_TYPES = set(
    [
        "proceedings",
        "mvproceedings",
        "collection",
        "mvcollection",
        "book",
        "mvbook",
        "reference",
        "mvreference",
    ]
)

IN_CONTAINER_TYPES = set(
    [
        "inproceedings",
        "incollection",
        "inbook",
        "bookinbook",
        "suppbook",
        "suppcollection",
        "inreference",
        "conference",
    ]
)

### Global Abusing Handlers ###


def resolveCrossrefFields(entry, entriesMap):
    """Return entry field names merged with inherited crossref parent fields."""
    mergedFields = list(entry["fields"])
    visited = set([entry["id"]])
    current = entry

    while True:
        crossrefKey = current["fieldValues"].get("crossref", "").strip('"')
        if not crossrefKey or crossrefKey in visited:
            break
        parent = entriesMap.get(crossrefKey)
        if parent is None:
            break
        visited.add(crossrefKey)

        for fieldName in parent["fields"]:
            # A parent's title is never the child's title (it maps to booktitle below)
            if fieldName != "title" and fieldName not in mergedFields:
                mergedFields.append(fieldName)

        if (
            current["type"].lower() in IN_CONTAINER_TYPES
            and parent["type"].lower() in BOOK_CONTAINER_TYPES
            and "title" in parent["fields"]
            and "booktitle" not in mergedFields
        ):
            mergedFields.append("booktitle")

        current = parent

    return [
        fieldAliases[name] if name in fieldAliases else name for name in mergedFields
    ]


def handleNewEntryStarting(line):
    global entryArticleId, entryAuthor, entryFields, entryHTML, entryId, entryProblems, entryTitle, entryType
    global entryFieldValues, counterMissingCommas, counterNonUniqueId

    entryArticleId = ""
    entryAuthor = ""
    entryFields = []
    entryFieldValues = {}
    entryProblems = []
    entryTitle = u""

    entryId = line.split("{")[1].rstrip(",\n")

    if line[-1] != ",":
        entryProblems.append("missing comma at '@" + entryId + "' definition")
        counterMissingCommas += 1

    if entryId in entriesIds:
        entryProblems.append("non-unique id: '" + entryId + "'")
        counterNonUniqueId += 1
    else:
        entriesIds.append(entryId)

    entryType = line.split("{")[0].strip("@ ")
    entryHTML = line + "<br />"


def handleEntryEnding(lineNumber, line):
    global entryArticleId, entryAuthor, entryFields, entryHTML, entryId, entryProblems, entryTitle, entryType
    global entryFieldValues, counterMissingCommas
    global parsedEntries, entriesById
    global lastLine

    # Last line of entry is allowed to have missing comma
    if lastLine == lineNumber - 1:
        entryProblems = entryProblems[:-1]
        counterMissingCommas -= 1

    # Support for type aliases
    entryFields = list(map(
        lambda typeName: fieldAliases.get(typeName)
        if typeName in fieldAliases
        else typeName,
        entryFields,
    ))

    entryHTML += line + "<br />"

    entryRecord = {
        "id": entryId,
        "type": entryType,
        "articleId": entryArticleId,
        "title": entryTitle,
        "author": entryAuthor,
        # Copies: stray lines after the closing brace must not alter this entry
        "fields": list(entryFields),
        "fieldValues": dict(entryFieldValues),
        "problems": list(entryProblems),
        "html": entryHTML,
        "lineNumber": lineNumber,
    }
    parsedEntries.append(entryRecord)
    if entryId and entryId not in entriesById:
        entriesById[entryId] = entryRecord


def finalizeParsedEntries():
    global counterMissingFields, entriesProblemsHTML

    for entry in parsedEntries:
        curId = entry["id"]
        curProblems = entry["problems"]

        if curId in usedIds or not usedIds:
            entryRequiredFields = requiredEntryFields.get(entry["type"].lower())
            entryRequiredFields = resolveAliasedRequiredFields(
                entryRequiredFields, requiredEntryFields
            )
            if entryRequiredFields:
                mergedFields = resolveCrossrefFields(entry, entriesById)
                for requiredEntryField in entryRequiredFields:
                    # support for author/editor syntax
                    requiredEntryField = requiredEntryField.split("/")

                    # at least one the required fields is not found
                    if set(requiredEntryField).isdisjoint(mergedFields):
                        curProblems.append(
                            "missing field '" + "/".join(requiredEntryField) + "'"
                        )
                        counterMissingFields += 1
        else:
            curProblems = []

        if curId in usedIds or (curId and not usedIds):
            entryProblemsHTML = generateEntryProblemsHTML(
                entry["html"],
                curId,
                entry["type"],
                entry["articleId"],
                entry["title"],
                curProblems,
                entry["author"],
                entry["lineNumber"],
            )
            entriesProblemsHTML.append(entryProblemsHTML)


def handleEntryLine(lineNumber, line):
    global entryHTML

    if line != "":
        entryHTML += line + "<br />"

    if "=" in line:
        handleEntryField(lineNumber, line)


def handleEntryField(lineNumber, line):
    global entryArticleId, entryAuthor, entryFields, entryHTML, entryId, entryProblems, entryTitle, entryType
    global entryFieldValues, counterFlawedNames, counterWrongTypes, counterWrongFieldNames, counterMissingCommas
    global lastLine

    fieldName = line.split("=")[0].strip().lower()  # biblatex is not case sensitive
    fieldValue = line.split("=")[1].strip(", \n").strip("{} \n")

    entryFields.append(fieldName)
    entryFieldValues[fieldName] = fieldValue

    if not (entryId in usedIds or not usedIds):
        return

    # Checks per field type
    if fieldName == "author":
        entryAuthor = "".join(filter(lambda x: not (x in '\\"{}'), fieldValue.split(" and ")[0]))
        for author in fieldValue.split(" and "):
            comp = author.split(",")
            if len(comp) == 0:
                entryProblems.append(
                    "too little name components for an author in field 'author'"
                )
            elif len(comp) > 2:
                entryProblems.append(
                    "too many name components for an author in field 'author'"
                )
            elif len(comp) == 2:
                if comp[0].strip() == "":
                    entryProblems.append(
                        "last name of an author in field 'author' empty"
                    )
                if comp[1].strip() == "":
                    entryProblems.append(
                        "first name of an author in field 'author' empty"
                    )

    elif fieldName == "citeulike-article-id":
        entryArticleId = fieldValue

    elif fieldName == "title":
        entryTitle = re.sub(r"\}|\{", r"", fieldValue)

    ###############################################################
    # Checks (please (de)activate/extend to your needs)
    ###############################################################

    # check if type 'proceedings' might be 'inproceedings'
    elif entryType == "proceedings" and fieldName == "pages":
        entryProblems.append(
            "wrong type: maybe should be 'inproceedings' because entry has page numbers"
        )
        counterWrongTypes += 1

    # check if abbreviations are used in journal titles
    elif (
        not options.skip_journal_abbreviation_check
        and entryType == "article"
        and fieldName in ("journal", "journaltitle")
    ):
        if "." in line:
            entryProblems.append(
                "flawed name: abbreviated journal title '" + fieldValue + "'"
            )
            counterFlawedNames += 1

    # check booktitle format; expected format "ICBAB '13: Proceeding of the 13th International Conference on Bla and Blubb"
    # if entryType == "inproceedings" and fieldName == "booktitle":
    # if ":" not in line or ("Proceedings" not in line and "Companion" not in line) or "." in line or " '" not in line or "workshop" in line or "conference" in line or "symposium" in line:
    # entryProblems.append("flawed name: inconsistent formatting of booktitle '"+fieldValue+"'")
    # counterFlawedNames += 1

    # check if title is capitalized (heuristic)
    # if fieldName == "title":
    # for word in entryTitle.split(" "):
    # word = word.strip(":")
    # if len(word) > 7 and word[0].islower() and not  "-" in word and not "_"  in word and not "[" in word:
    # entryProblems.append("flawed name: non-capitalized title '"+entryTitle+"'")
    # counterFlawedNames += 1
    # break

    # check for commas at end of line
    if line[-1] != ",":
        entryProblems.append(
            "missing comma at end of line, at '" + fieldName + "' field definition."
        )
        counterMissingCommas += 1
        lastLine = lineNumber


def buildOptionParser():
    usage = (
        "%prog [-b|--bib=<input.bib>] [-a|--aux=<input.aux>]"
        + " [-o|--output=<output.html>] [-v|--view] [-N|--no-console]"
        + " [--skip-journal-abbreviation-check] [--fix] [-h|--help]"
    )

    parser = OptionParser(usage, prog="biblatex_check")

    parser.add_option(
        "-b",
        "--bib",
        dest="bibFile",
        help="Bib File",
        metavar="input.bib",
        default="input.bib",
    )

    parser.add_option(
        "-a",
        "--aux",
        dest="auxFile",
        help="Aux File",
        metavar="input.aux",
        default="references.aux",
    )

    parser.add_option(
        "-o",
        "--output",
        dest="htmlOutput",
        help="HTML Output File",
        metavar="output.html",
    )

    parser.add_option(
        "-v", "--view", dest="view", action="store_true", help="Open in Browser"
    )

    parser.add_option(
        "-N",
        "--no-console",
        dest="no_console",
        action="store_true",
        help="Do not print problems to console",
    )

    parser.add_option(
        "--skip-journal-abbreviation-check",
        action="store_true",
        default=False,
        help="Skip the journal title abbreviation check",
    )

    parser.add_option(
        "--fix",
        action="store_true",
        default=False,
        help="Rename BibTeX field names to their BibLaTeX names in the bib file",
    )

    return parser


def resetState():
    global entriesIds, entriesProblemsHTML, parsedEntries, entriesById
    global entryArticleId, entryAuthor, entryFields, entryFieldValues, entryHTML
    global entryId, entryProblems, entryTitle, entryType
    global counterFlawedNames, counterMissingCommas, counterMissingFields
    global counterNonUniqueId, counterWrongFieldNames, counterWrongTypes
    global lastLine, usedIds

    entriesIds = []
    entriesProblemsHTML = []
    parsedEntries = []
    entriesById = {}
    entryArticleId = ""
    entryAuthor = ""
    entryFields = []
    entryFieldValues = {}
    entryHTML = ""
    entryId = ""
    entryProblems = []
    entryTitle = ""
    entryType = ""
    counterFlawedNames = 0
    counterMissingCommas = 0
    counterMissingFields = 0
    counterNonUniqueId = 0
    counterWrongFieldNames = 0
    counterWrongTypes = 0
    lastLine = 0
    usedIds = set()


def main(argv=None):
    """Run BibLaTeX checker CLI and return exit status code."""
    global options, usedIds

    resetState()
    parser = buildOptionParser()
    (options, _args) = parser.parse_args(argv)

    if options.fix:
        try:
            fixedCount = fixBibFile(options.bibFile)
        except IOError as error:
            print("ERROR: Could not fix '" + options.bibFile + "': " + str(error))
            return -1
        print("INFO: Fixed {} fields in '{}'".format(fixedCount, options.bibFile))

    print("INFO: Reading references from '" + options.bibFile + "'")
    try:
        fIn = open(options.bibFile, "r", encoding="utf8")
    except IOError:
        print(
            "ERROR: Input bib file '"
            + options.bibFile
            + "' doesn't exist or is not readable"
        )
        return -1

    if options.no_console:
        print("INFO: Will suppress problems on console")

    if options.htmlOutput:
        print(
            "INFO: Will output HTML to '"
            + options.htmlOutput
            + "'"
            + (" and auto open in the default web browser" if options.view else "")
        )

    # Filter by reference ID's that are used
    if options.auxFile:
        print("INFO: Filtering by references found in '" + options.auxFile + "'")
        try:
            fInAux = open(options.auxFile, "r", encoding="utf8")
            for auxLine in fInAux:
                if auxLine.startswith("\\citation"):
                    entryIds = auxLine.split("{")[1].rstrip("} \n").split(", ")
                    for citedId in entryIds:
                        if citedId != "":
                            usedIds.add(citedId)
            fInAux.close()
        except IOError:
            print(
                "WARNING: Aux file '"
                + options.auxFile
                + "' doesn't exist -> not restricting entries"
            )

    ### Parse input file ###

    for (bibLineNumber, bibLine) in enumerate(fIn):
        bibLine = bibLine.strip("\n")

        # Staring a new entry
        if bibLine.startswith("@"):
            handleNewEntryStarting(bibLine)

        # Closing out the current entry
        elif bibLine.startswith("}"):
            handleEntryEnding(bibLineNumber, bibLine)

        else:
            handleEntryLine(bibLineNumber, bibLine)

    fIn.close()
    finalizeParsedEntries()

    problemCount = (
        counterMissingFields
        + counterFlawedNames
        + counterWrongFieldNames
        + counterWrongTypes
        + counterNonUniqueId
        + counterMissingCommas
    )

    # Write out our HTML file
    if options.htmlOutput:
        html = open(options.htmlOutput, "w", encoding="utf8")
        html.write(
            """<!doctype html>
<html>
<head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8"/>
<title>BibLatex Check</title>
<style>
body {
    font-family: Calibri, Arial, Sans;
    padding: 10px;
    width: 1030px;
    margin: 10px auto;
    border-top: 1px solid black;
}

#title {
    width: 720px;
    border-bottom: 1px solid black;
}

#title h1 {
    margin: 10px 0px;
}

#title h1 a {
    color: black;
    text-decoration: none;
}

#control {
    clear: both;
}

#search {
    float: left;
}

#search input {
    width: 300px;
    font-size: 14pt;
}

#mode {
    text-align: right;
}

#mode label:first-child {
    font-weight: bold;
}

#mode input {
    margin-left: 20px;
}

.info {
    margin-top: 10px;
    padding: 10px;
    background: #FAFADD;
    width: 250px;
    float: right;
    box-shadow: 1px 1px 1px 1px #ccc;
    clear: both;
}

.info h2 {
    font-size: 12pt;
    padding: 0px;
    margin: 0px;
}

.problem {
    margin-top: 10px;
    margin-bottom: 10px;
    padding: 10px;
    background: #FFBBAA;
    counter-increment: problem;
    width: 700px;
    border: 1px solid #993333;
    border-left: 5px solid #993333;
    box-shadow: 1px 1px 1px 1px #ccc;
    float: left;
}

.active {
    box-shadow: 5px 5px 3px 3px #ccc;
    position: relative;
    top: -2px;
}

.severe0 {
    background: #FAFAFA;
    border: 1px solid black;
    border-left: 5px solid black;
}

.severe1 {
    background: #FFEEDD;
}

.severe2 {
    background: #FFDDCC;
}

.severe3 {
    background: #FFCCBB;
}

.problem_checked {
    border: 1px solid #339933;
    border-left: 5px solid #339933;
}

.problem h2:before {
    content: counter(problem) ". "; color: gray;
}

.problem h2 {
    font-size: 12pt;
    padding: 0px;
    margin: 0px;
}

.problem .links {
    float: right;
    position:relative;
    top: -22px;
}

.problem .links a {
    color: #3333CC;
}

.problem .links a:visited {
    color: #666666;
}

.problem .reference {
    clear: both;
    font-size: 9pt;
    margin-left: 20px;
    font-style:italic;
    font-weight:bold;
}

.problem ul {
    clear: both;
}

.problem .problem_control {
    float: right;
    margin: 0px;
    padding: 0px;
}

.problem .bibtex_toggle{
    text-decoration: underline;
    font-size: 9pt;
    cursor: pointer;
    padding-top: 5px;
}

.problem .bibtex {
    margin-top: 5px;
    font-family: Monospace;
    font-size: 8pt;
    display: none;
    border: 1px solid black;
    background-color: #FFFFFF;
    padding: 5px;
}
</style>
<script src="http://ajax.googleapis.com/ajax/libs/jquery/1.5/jquery.min.js"></script>
<script>

function isInProblemMode() {
    return $('#mode_problems:checked').val() == 'problems'
}

function update() {
    if ($('#search input').val() !== "") {
        $('.problem').hide();
        $('.problem[id*='+$('#search input').val()+' i]').show();
    } else {
        $('.problem').show();
    }
    $('.problem .checked').each(function () {
        if ($(this).attr('checked')) {
            $(this).parents('.problem').addClass('problem_checked');
        } else {
            $(this).parents('.problem').removeClass('problem_checked');
        }
    });
    if (isInProblemMode()) {
        $('.severe0').hide();
        $('.problem_checked').hide();
    }
}

$(document).ready(function(){

    $(".bibtex_toggle").click(function(event){
        event.preventDefault();
        $(this).next().slideToggle();
    });

    $('#search input').live('input', function() {
        update();
    });

    $('#mode input').change(function() {
        update();
    });

    $("#uncheck_button").click(function(){
        $('.problem .checked').attr('checked',false);
        localStorage.clear();
        update();
    });

    $('.problem a').mousedown(function(event) {
        $('.problem').removeClass('active');
        $(this).parents('.problem').addClass('active');
    });

    $('.problem .checked').change(function(event) {
        var problem = $(this).parents('.problem');
        problem.toggleClass('problem_checked');
        var checked = problem.hasClass('problem_checked');
        localStorage.setItem(problem.attr('id'),checked);
        if (checked && isInProblemMode()) {
            problem.slideUp();
        }
    });

    $('.problem .checked').each(function () {
        $(this).attr('checked',localStorage.getItem($(this).parents('.problem').attr('id'))=='true');
    });
    update();
});

</script>
</head>
<body>
<div id="title">
<h1><a href='http://github.com/pezmc/BibLatex-Check'>BibLaTeX Check</a></h1>
<div id="control">
<form id="search"><input placeholder="search entry ID ..."/></form>
<form id="mode">
<label>show entries:</label>
<input type = "radio"
                 name = "mode"
                 id = "mode_problems"
                 value = "problems"
                 checked = "checked" />
          <label for = "mode_problems">problems</label>
          <input type = "radio"
                 name = "mode"
                 id = "mode_all"
                 value = "all" />
          <label for = "mode_all">all</label>
<input type="button" value="uncheck all" id="uncheck_button"></button>
</form>
<br style="clear: both; " />
</div>
</div>
"""
        )
        html.write("<div class='info'><h2>Info</h2><ul>")
        html.write("<li>bib file: " + options.bibFile + "</li>")
        html.write("<li>aux file: " + options.auxFile + "</li>")
        html.write(
            "<li># entries with errors: " + str(len(entriesProblemsHTML)) + "</li>"
        )
        html.write("<li># problems: " + str(problemCount) + "</li><ul>")
        html.write("<li># missing fields: " + str(counterMissingFields) + "</li>")
        html.write("<li># flawed names: " + str(counterFlawedNames) + "</li>")
        html.write("<li># wrong types: " + str(counterWrongTypes) + "</li>")
        html.write("<li># non-unique id: " + str(counterNonUniqueId) + "</li>")
        html.write("<li># wrong field: " + str(counterWrongFieldNames) + "</li>")
        html.write("<li># missing comma: " + str(counterMissingCommas) + "</li>")
        html.write("</ul></ul></div>")

        entriesProblemsHTML.sort()
        for problem in entriesProblemsHTML:
            html.write(problem)
        html.write("</body></html>")
        html.close()

        if options.view:
            import os
            import pathlib
            import webbrowser

            webbrowser.open(pathlib.Path(os.path.abspath(html.name)).as_uri())

        print("SUCCESS: Report {} has been generated".format(options.htmlOutput))

    if problemCount > 0:
        print("WARNING: Found {} problems.".format(problemCount))
        return -1

    return 0


if __name__ == "__main__":
    sys.exit(main())
