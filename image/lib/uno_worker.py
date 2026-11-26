#!/usr/bin/python3
"""LibreOffice side of docgen-pdf. Runs with the system Python, the only one with UNO.

    uno_worker.py --input DOCX --pdf PDF --json JSON --profile DIR --pipe NAME

Starts a private headless LibreOffice, loads the DOCX hidden, updates every
index and field until the tables of contents are stable, exports the PDF and
writes a JSON layout report:

    {"tocs": [[[level, text, page], ...], ...],   # content indexes in order
     "bookmarks": {name: page},
     "headings": [[level, text, page], ...]}

docgen-pdf runs this script in its own process group and kills the group on
timeout, so LibreOffice never outlives the run.
"""

import argparse
import contextlib
import json
import subprocess
import sys
import time

import uno
from com.sun.star.beans import PropertyValue
from com.sun.star.connection import NoConnectException
from com.sun.star.uno import Exception as UnoException

CONNECT_TIMEOUT = 60
MAX_ROUNDS = 4


def prop(name, value):
    item = PropertyValue()
    item.Name = name
    item.Value = value
    return item


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def start_office(profile, pipe, log):
    return subprocess.Popen(
        [
            "soffice",
            "--headless",
            "--invisible",
            "--norestore",
            "--nolockcheck",
            "--nodefault",
            "--nologo",
            "-env:UserInstallation=" + uno.systemPathToFileUrl(profile),
            f"--accept=pipe,name={pipe};urp;StarOffice.ComponentContext",
        ],
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=log,
    )


def connect(office, pipe):
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
    deadline = time.monotonic() + CONNECT_TIMEOUT
    while True:
        try:
            return resolver.resolve(f"uno:pipe,name={pipe};urp;StarOffice.ComponentContext")
        except NoConnectException:
            if office.poll() is not None:
                fail(f"LibreOffice exited during startup with status {office.returncode}")
            if time.monotonic() > deadline:
                fail(f"LibreOffice did not accept a connection within {CONNECT_TIMEOUT} s")
            time.sleep(0.1)


def content_indexes(document):
    indexes = document.getDocumentIndexes()
    found = []
    for position in range(indexes.getCount()):
        index = indexes.getByIndex(position)
        if index.supportsService("com.sun.star.text.ContentIndex"):
            found.append(index)
    return found


def toc_entries(index):
    """The entry paragraphs of one content index: [level, text, page]."""
    levels = {}
    for level in range(1, 11):
        levels.setdefault(index.getPropertyValue(f"ParaStyleLevel{level}"), level)
    entries = []
    paragraphs = index.getAnchor().createEnumeration()
    while paragraphs.hasMoreElements():
        paragraph = paragraphs.nextElement()
        if not paragraph.supportsService("com.sun.star.text.Paragraph"):
            continue
        level = levels.get(paragraph.ParaStyleName)
        if level is None:
            continue
        text, _, page = paragraph.getString().rpartition("\t")
        entries.append([level, text, page])
    return entries


def update(document):
    """Update indexes and fields until every table of contents stops changing."""
    previous = None
    for _ in range(MAX_ROUNDS):
        for index in content_indexes(document):
            index.update()
        document.getTextFields().refresh()
        for index in content_indexes(document):
            index.update()
        current = [toc_entries(index) for index in content_indexes(document)]
        if current == previous:
            return current
        previous = current
    fail(f"the table of contents did not stabilise after {MAX_ROUNDS} updates")


def page_of(cursor, text_range):
    try:
        cursor.gotoRange(text_range, False)
    except UnoException:
        # Ranges in headers, frames or notes have no body page.
        return None
    return cursor.getPage()


def layout(document, tocs):
    cursor = document.getCurrentController().getViewCursor()
    bookmarks = {}
    marks = document.getBookmarks()
    for name in marks.getElementNames():
        page = page_of(cursor, marks.getByName(name).getAnchor())
        if page is not None:
            bookmarks[name] = page
    headings = []
    paragraphs = document.getText().createEnumeration()
    while paragraphs.hasMoreElements():
        paragraph = paragraphs.nextElement()
        if paragraph.supportsService("com.sun.star.text.Paragraph") and paragraph.OutlineLevel > 0:
            page = page_of(cursor, paragraph.getStart())
            headings.append([paragraph.OutlineLevel, paragraph.getString(), page])
    return {"tocs": tocs, "bookmarks": bookmarks, "headings": headings}


def main():
    parser = argparse.ArgumentParser()
    for option in ("--input", "--pdf", "--json", "--profile", "--pipe", "--log"):
        parser.add_argument(option, required=True)
    args = parser.parse_args()
    with open(args.log, "ab") as log:
        office = start_office(args.profile, args.pipe, log)
    context = connect(office, args.pipe)
    desktop = context.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", context)
    document = desktop.loadComponentFromURL(
        uno.systemPathToFileUrl(args.input), "_blank", 0, (prop("Hidden", True), prop("UpdateDocMode", 0))
    )
    if document is None or not document.supportsService("com.sun.star.text.TextDocument"):
        fail("LibreOffice cannot open the input as a text document")
    tocs = update(document)
    report = layout(document, tocs)
    document.storeToURL(uno.systemPathToFileUrl(args.pdf), (prop("FilterName", "writer_pdf_Export"),))
    document.close(True)
    # The bridge closes while LibreOffice exits.
    with contextlib.suppress(UnoException):
        desktop.terminate()
    try:
        office.wait(30)
    except subprocess.TimeoutExpired:
        office.kill()
    with open(args.json, "w", encoding="utf-8") as stream:
        json.dump(report, stream)


if __name__ == "__main__":
    main()
