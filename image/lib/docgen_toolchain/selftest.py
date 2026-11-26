"""selftest: prove that the docgen image works offline and paginates as expected (design D8).

    selftest [--expected FILE] [--record FILE]

Checks the Python libraries, the document tools and the font matching, renders
the reference document with docgen-pdf to a PDF and a DOCX, compares both
tables of contents with the kit's expected values, checks the fonts embedded
in the PDF, and reads the PDF back encrypted with AES-128 and AES-256 and an
empty user password. Prints one line per check and exits 0 only when every
check passes. --record writes the expected values from this image instead of
comparing them (tools/record-expected.sh).
"""

import argparse
import importlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from docgen_toolchain import docx_fields, render

HOME = Path(__file__).resolve().parents[2]
SELFTEST = HOME / "selftest"
EXPECTED = SELFTEST / "expected.json"
LIBRARIES = ("docx", "ruamel.yaml", "jsonschema", "jinja2", "pypdf", "cryptography", "openpyxl")
TOOLS = (
    ("soffice", "--headless", "--version"),
    ("pdftotext", "-v"),
    ("pdftoppm", "-v"),
    ("pdffonts", "-v"),
    ("make", "--version"),
    ("pytest", "--version"),
    ("ruff", "--version"),
)
FONTS = {
    "Arial": "Liberation Sans",
    "Times New Roman": "Liberation Serif",
    "Courier New": "Liberation Mono",
    "Calibri": "Carlito",
    "Cambria": "Caladea",
}
EMBEDDED = ("LiberationSans", "LiberationSerif", "LiberationMono", "Carlito", "Caladea", "OpenSymbol")
TOC_LINE = re.compile(r"^\s*(.+?)\s*\.{3,}\s*(\d+)\s*$")
HEADER_TEXT = "Self-test: docgen reference document for Reference Customer"
ENCRYPTED_TEXT = "The provider operates the service"
TIMEOUT = 60


class CheckFailed(Exception):
    """One failed check; the message says what differs."""


def run(*command, **kwargs):
    return subprocess.run(command, check=False, capture_output=True, text=True, timeout=TIMEOUT, **kwargs)


def check_libraries():
    for name in LIBRARIES:
        try:
            importlib.import_module(name)
        except ImportError as error:
            raise CheckFailed(f"cannot import {name}: {error}") from None
    from pypdf._crypt_providers import crypt_provider

    if crypt_provider[0] != "cryptography":
        raise CheckFailed(f"pypdf uses {crypt_provider[0]} instead of cryptography")
    uno = run("/usr/bin/python3", "-c", "import uno")
    if uno.returncode != 0:
        raise CheckFailed("the system Python cannot import uno: " + uno.stderr.strip()[-200:])
    return f"{len(LIBRARIES)} libraries, pypdf with cryptography, uno"


def check_tools():
    for command in TOOLS:
        try:
            result = run(*command)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise CheckFailed(f"{command[0]}: {error}") from None
        if result.returncode != 0:
            raise CheckFailed(f"{' '.join(command)} exited with status {result.returncode}")
    return ", ".join(command[0] for command in TOOLS)


def check_fonts():
    problems = []
    for requested, expected in FONTS.items():
        got = run("fc-match", "-f", "%{family[0]}", requested).stdout.strip()
        if got != expected:
            problems.append(f"{requested} resolves to {got or 'nothing'} instead of {expected}")
    if problems:
        raise CheckFailed("; ".join(problems))
    return ", ".join(f"{requested} -> {expected}" for requested, expected in FONTS.items())


def load_reference_builder():
    spec = importlib.util.spec_from_file_location("make_reference", SELFTEST / "make_reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pdf_pages(pdf):
    info = run("pdfinfo", str(pdf)).stdout
    count = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    return [run("pdftotext", "-layout", "-f", str(n), "-l", str(n), str(pdf), "-").stdout for n in range(1, count + 1)]


def pdf_toc(pages):
    entries = []
    for text in pages:
        for line in text.splitlines():
            match = TOC_LINE.match(line)
            if match:
                entries.append([match.group(1).strip(), int(match.group(2))])
    return entries


def docx_toc(path):
    with zipfile.ZipFile(path) as archive:
        root = docx_fields.etree.fromstring(archive.read(docx_fields.DOCUMENT))
    fields = docx_fields.scan(root, docx_fields.DOCUMENT)
    toc = next((field for field in fields if field.type == "TOC"), None)
    entries = []
    for field in fields:
        if toc is not None and field.parent is toc and field.type == "PAGEREF":
            paragraph = docx_fields.paragraph_of(field.begin)
            text = "".join(node.text or "" for node in paragraph.iter(docx_fields.w("t")))
            page = "".join(
                t.text or "" for node in docx_fields.result_runs(field) for t in node.iter(docx_fields.w("t"))
            )
            entries.append([text[: len(text) - len(page)].strip(), int(page)])
    return entries


def compare_toc(name, actual, expected):
    problems = []
    if len(actual) != len(expected):
        problems.append(f"{name} lists {len(actual)} headings instead of {len(expected)}")
    for (heading, page), (expected_heading, expected_page) in zip(actual, expected):
        if heading != expected_heading:
            problems.append(f"{name} lists {heading!r} where {expected_heading!r} is expected")
        elif page != expected_page:
            problems.append(f"{name}: {heading!r} is on page {page}, expected page {expected_page}")
    if problems:
        raise CheckFailed("; ".join(problems[:5]) + (f" (and {len(problems) - 5} more)" if len(problems) > 5 else ""))


def check_embedded_fonts(pdf):
    output = run("pdffonts", str(pdf)).stdout.splitlines()[2:]
    names = sorted({line.split()[0].split("+")[-1] for line in output if line.strip()})
    unexpected = [name for name in names if not name.startswith(EMBEDDED)]
    if unexpected:
        raise CheckFailed("unexpected fonts in the PDF: " + ", ".join(unexpected))
    return ", ".join(names)


def check_encrypted(pdf, work):
    from pypdf import PdfReader, PdfWriter

    for algorithm in ("AES-128", "AES-256"):
        target = work / f"encrypted-{algorithm}.pdf"
        writer = PdfWriter(clone_from=PdfReader(pdf))
        writer.encrypt(user_password="", owner_password="docgen-owner", algorithm=algorithm)
        with open(target, "wb") as stream:
            writer.write(stream)
        reader = PdfReader(target)
        if not reader.is_encrypted:
            raise CheckFailed(f"the {algorithm} copy is not encrypted")
        reader.decrypt("")
        if ENCRYPTED_TEXT not in "".join(page.extract_text() or "" for page in reader.pages):
            raise CheckFailed(f"pypdf cannot read the text of a PDF encrypted with {algorithm}")
        extracted = run("pdftotext", str(target), "-")
        if extracted.returncode != 0 or ENCRYPTED_TEXT not in " ".join(extracted.stdout.split()):
            raise CheckFailed(f"pdftotext cannot read the text of a PDF encrypted with {algorithm}")
    return "AES-128 and AES-256 with an empty user password, read by pypdf and pdftotext"


def rendered(work):
    source = load_reference_builder().build(work / "reference.docx")
    pdf, docx = work / "reference.pdf", work / "reference-out.docx"
    try:
        render.render(source, pdf, docx)
    except render.RenderError as error:
        raise CheckFailed(f"docgen-pdf failed: {error}") from None
    return pdf, docx


def main(argv=None):
    parser = argparse.ArgumentParser(prog="selftest", description="Check that the docgen image works offline.")
    parser.add_argument("--expected", type=Path, default=EXPECTED, help="expected values (default: %(default)s)")
    parser.add_argument("--record", type=Path, help="write the expected values from this image and exit")
    args = parser.parse_args(argv)
    render.become_subreaper()
    started = time.monotonic()
    failures = []

    def check(name, function, *arguments):
        try:
            detail = function(*arguments)
        except CheckFailed as error:
            failures.append(name)
            print(f"FAIL {name}: {error}", flush=True)
            return None
        print(f"ok   {name}" + (f": {detail}" if detail else ""), flush=True)
        return detail

    with tempfile.TemporaryDirectory(prefix="docgen-selftest-") as directory:
        work = Path(directory)
        if args.record:
            pdf, _ = rendered(work)
            pages = pdf_pages(pdf)
            expected = {"pages": len(pages), "toc": pdf_toc(pages)}
            args.record.write_text(expected_json(expected))
            print(f"recorded {len(expected['toc'])} table of contents entries on {len(pages)} pages in {args.record}")
            return 0
        check("python libraries", check_libraries)
        check("document tools", check_tools)
        check("font matching", check_fonts)
        if check("rendering", lambda: _render_detail(work)):
            pdf, docx = work / "reference.pdf", work / "reference-out.docx"
            expected = json.loads(args.expected.read_text())
            pages = pdf_pages(pdf)
            check("pdf pages", lambda: _equal("the PDF has", len(pages), expected["pages"], "pages"))
            check("pdf table of contents", lambda: compare_toc("the PDF", pdf_toc(pages), expected["toc"]))
            check("docx table of contents", lambda: compare_toc("the DOCX", docx_toc(docx), expected["toc"]))
            check("document properties", lambda: _contains(pages[0], HEADER_TEXT))
            check("embedded fonts", check_embedded_fonts, pdf)
            check("encrypted pdf", check_encrypted, pdf, work)
    elapsed = time.monotonic() - started
    if failures:
        print(f"selftest failed: {', '.join(failures)} ({elapsed:.0f} s)")
        return 1
    print(f"selftest passed ({elapsed:.0f} s)")
    return 0


def expected_json(expected):
    """The expected values with one table of contents entry per line, for readable diffs."""
    rows = ",\n".join("    " + json.dumps(entry) for entry in expected["toc"])
    pages = expected["pages"]
    return f'{{\n  "pages": {pages},\n  "toc": [\n{rows}\n  ]\n}}\n'


def _render_detail(work):
    rendered(work)
    return "reference document to PDF and DOCX with docgen-pdf"


def _equal(label, actual, expected, unit):
    if actual != expected:
        raise CheckFailed(f"{label} {actual} {unit} instead of {expected}")


def _contains(text, expected):
    if expected not in " ".join(text.split()):
        raise CheckFailed(f"the first page does not show {expected!r}")


if __name__ == "__main__":
    sys.exit(main())
