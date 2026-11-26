"""docgen-pdf (document-rendering spec), run from the kit's sources inside the image.

Run inside the image without network: `make test`.
"""

import concurrent.futures
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pytest
from docx import Document
from docx.oxml import parse_xml
from lxml import etree

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT / "image/lib"))

from docgen_toolchain import docx_fields, samples

W = docx_fields.W
TOC_LINE = re.compile(r"^\s*(.+?)\s*\.{3,}\s*(\d+)\s*$")
CONTENT_CONTROL = (
    f'<w:sdt xmlns:w="{W}"><w:sdtPr><w:alias w:val="Customer"/><w:tag w:val="customer"/><w:id w:val="4242"/>'
    "</w:sdtPr><w:sdtContent><w:p><w:r><w:t>Customer block</w:t></w:r></w:p></w:sdtContent></w:sdt>"
)


def w(tag):
    return f"{{{W}}}{tag}"


def build(path, headings=40, toc_switches="\\h \\z \\u", extra=None):
    """A generator-like DOCX: stale TOC, header properties, footer page number, a PAGEREF, a content control."""
    document = Document()
    document.core_properties.title = "Service Description"
    document.add_paragraph("Contents")
    samples.add_toc(document, switches=toc_switches)
    header = document.sections[0].header.paragraphs[0]
    header.add_run("Title: ")
    samples.add_field(header, "DOCPROPERTY Title \\* MERGEFORMAT", "stale")
    header.add_run(" Customer: ")
    samples.add_field(header, 'DOCPROPERTY "Customer Name"', "stale")
    footer = document.sections[0].footer.paragraphs[0]
    footer.add_run("Page ")
    samples.add_field(footer, "PAGE", "1")
    reference = document.add_paragraph("The target is on page ")
    samples.add_field(reference, "PAGEREF _RefTarget \\h", "?")
    document.element.body.append(parse_xml(CONTENT_CONTROL))
    if extra:
        extra(document)
    for number in range(1, headings + 1):
        level = 1 if number % 5 == 1 else (2 if number % 5 in (2, 3) else 3)
        heading = document.add_heading(f"Heading {number}", level=level)
        if number == headings - 7:
            samples.add_bookmark(heading, "_RefTarget", 900)
        for _ in range(3):
            document.add_paragraph("Body text " * 40)
    document.save(path)
    samples.set_custom_properties(path, {"Customer Name": "Telenet"})
    return path


def docgen_pdf(*args, timeout=300):
    environment = dict(os.environ, PYTHONPATH=str(KIT / "image/lib"))
    return subprocess.run(
        [sys.executable, "-m", "docgen_toolchain.render", *map(str, args)],
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=environment,
    )


def pdf_pages(pdf):
    count = int(re.search(r"Pages:\s+(\d+)", subprocess.check_output(["pdfinfo", str(pdf)], text=True)).group(1))
    return [
        subprocess.check_output(["pdftotext", "-layout", "-f", str(n), "-l", str(n), str(pdf), "-"], text=True)
        for n in range(1, count + 1)
    ]


def pdf_toc(pages):
    """(entry, page) of the PDF's table of contents, and the pages it spans."""
    entries, spans = [], set()
    for number, text in enumerate(pages, start=1):
        for line in text.splitlines():
            match = TOC_LINE.match(line)
            if match:
                entries.append((match.group(1).strip(), int(match.group(2))))
                spans.add(number)
    return entries, spans


def heading_page(pages, heading):
    for number, text in enumerate(pages, start=1):
        if any(line.strip() == heading for line in text.splitlines()):
            return number
    return None


def docx_toc(path):
    """(entry, page) of the DOCX's table of contents result."""
    with zipfile.ZipFile(path) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
    fields = docx_fields.scan(root, docx_fields.DOCUMENT)
    toc = next(f for f in fields if f.type == "TOC")
    entries = []
    for field in fields:
        if field.type == "PAGEREF" and field.parent is toc:
            paragraph = docx_fields.paragraph_of(field.begin)
            text = "".join(node.text or "" for node in paragraph.iter(w("t")))
            page = "".join(t.text for node in docx_fields.result_runs(field) for t in node.iter(w("t")))
            entries.append((text[: -len(page)].strip(), int(page)))
    return entries


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def soffice_processes():
    found = []
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                name = (entry / "comm").read_text().strip()
            except OSError:
                continue
            if "soffice" in name or name == "oosplash":
                found.append((entry.name, name))
    return found


def docgen_temporary_directories():
    return sorted(Path(tempfile.gettempdir()).glob("docgen-pdf-*"))


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    return build(tmp_path_factory.mktemp("sample") / "report.docx")


@pytest.fixture(scope="module")
def rendered(sample, tmp_path_factory):
    """One run with both outputs, shared by the read-only checks."""
    out = tmp_path_factory.mktemp("rendered") / "out"
    before = digest(sample)
    result = docgen_pdf(sample, "--pdf", out / "report.pdf", "--docx", out / "report.docx")
    assert result.returncode == 0, result.stderr
    assert digest(sample) == before
    return out / "report.pdf", out / "report.docx", pdf_pages(out / "report.pdf")


# Rendering command and LibreOffice side (tasks 4.1, 4.2)


def test_both_deliverables_in_a_new_directory(rendered):
    pdf, docx, _ = rendered
    assert pdf.stat().st_size > 0
    assert docx.stat().st_size > 0


def test_toc_points_to_heading_pages(rendered):
    _, _, pages = rendered
    entries, _ = pdf_toc(pages)
    assert len(entries) == 40
    for entry, page in entries:
        assert heading_page(pages, entry) == page, entry


def test_toc_growing_past_one_page(tmp_path):
    source = build(tmp_path / "long.docx", headings=90)
    result = docgen_pdf(source, "--pdf", tmp_path / "long.pdf")
    assert result.returncode == 0, result.stderr
    pages = pdf_pages(tmp_path / "long.pdf")
    entries, spans = pdf_toc(pages)
    assert len(entries) == 90
    assert len(spans) >= 2, "the table of contents should span more than one page"
    for entry, page in entries:
        assert heading_page(pages, entry) == page, entry


def test_document_properties_in_the_pdf_header(rendered):
    _, _, pages = rendered
    assert "Title: Service Description Customer: Telenet" in pages[0]


def test_pageref_in_the_pdf(rendered):
    _, _, pages = rendered
    target = heading_page(pages, "Heading 33")
    assert any(f"The target is on page {target}" in page for page in pages)


def test_pdf_only_leaves_the_input_unchanged(sample, tmp_path):
    before = digest(sample)
    result = docgen_pdf(sample, "--pdf", tmp_path / "only.pdf")
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "only.pdf").stat().st_size > 0
    assert digest(sample) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["only.pdf"]


def test_corrupt_input_creates_no_output(tmp_path):
    source = tmp_path / "broken.docx"
    source.write_text("not a document")
    result = docgen_pdf(source, "--pdf", tmp_path / "broken.pdf", "--docx", tmp_path / "broken-out.docx")
    assert result.returncode != 0
    assert str(source) in result.stderr
    assert sorted(p.name for p in tmp_path.iterdir()) == ["broken.docx"]


def test_timeout_kills_libreoffice_and_keeps_existing_output(sample, tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    source = workspace / "report.docx"
    source.write_bytes(sample.read_bytes())
    existing = workspace / "report.pdf"
    existing.write_bytes(b"earlier run")
    result = docgen_pdf(source, "--pdf", existing, "--timeout", "1")
    assert result.returncode != 0
    assert "did not finish within 1 seconds" in result.stderr
    assert existing.read_bytes() == b"earlier run"
    assert sorted(p.name for p in workspace.iterdir()) == ["report.docx", "report.pdf"]
    assert soffice_processes() == []
    assert docgen_temporary_directories() == []


def test_clean_workspace_after_success(sample, tmp_path):
    source = tmp_path / "report.docx"
    source.write_bytes(sample.read_bytes())
    result = docgen_pdf(source, "--pdf", tmp_path / "report.pdf", "--docx", tmp_path / "final.docx")
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in tmp_path.iterdir()) == ["final.docx", "report.docx", "report.pdf"]
    assert soffice_processes() == []
    assert docgen_temporary_directories() == []


def test_parallel_runs(sample, tmp_path):
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        runs = [pool.submit(docgen_pdf, sample, "--pdf", tmp_path / f"p{n}.pdf") for n in (1, 2)]
        results = [run.result() for run in runs]
    for number, result in enumerate(results, start=1):
        assert result.returncode == 0, result.stderr
        pages = pdf_pages(tmp_path / f"p{number}.pdf")
        entries, _ = pdf_toc(pages)
        assert len(entries) == 40
        assert all(heading_page(pages, entry) == page for entry, page in entries)


# DOCX deliverable (task 4.3)


def test_docx_toc_equals_pdf_toc(rendered):
    _, docx, pages = rendered
    assert docx_toc(docx) == pdf_toc(pages)[0]


def test_docx_pageref_and_properties(rendered):
    _, docx, pages = rendered
    with zipfile.ZipFile(docx) as archive:
        document = archive.read("word/document.xml").decode()
        header = archive.read("word/header1.xml").decode()
    target = heading_page(pages, "Heading 33")
    assert re.search(rf"PAGEREF _RefTarget \\h .*?<w:t[^>]*>{target}</w:t>", document)
    assert ">Service Description<" in header
    assert ">Telenet<" in header


def test_footer_page_field_is_kept(sample, rendered):
    _, docx, _ = rendered
    with zipfile.ZipFile(sample) as before, zipfile.ZipFile(docx) as after:
        footers = [name for name in before.namelist() if name.startswith("word/footer")]
        assert footers
        for name in footers:
            assert after.read(name) == before.read(name)
            assert " PAGE " in after.read(name).decode()


def without_field_results(root):
    """A canonical copy of a story part with every field result removed."""
    root = etree.fromstring(etree.tostring(root))
    for field in docx_fields.scan(root, "part"):
        if field.simple is not None:
            for child in list(field.simple):
                field.simple.remove(child)
        elif field.separate is not None and field.separate.getparent() is field.end.getparent():
            for node in docx_fields.result_runs(field):
                node.getparent().remove(node)
    return etree.tostring(root, method="c14n")


def test_template_is_kept(sample, rendered):
    _, docx, _ = rendered
    with zipfile.ZipFile(sample) as before, zipfile.ZipFile(docx) as after:
        assert before.namelist() == after.namelist()
        for name in (
            "word/styles.xml",
            "docProps/core.xml",
            "docProps/app.xml",
            "docProps/custom.xml",
            "word/settings.xml",
            "word/numbering.xml",
        ):
            if name in before.namelist():
                assert after.read(name) == before.read(name), name
        for name in before.namelist():
            if re.fullmatch(r"word/(header|footer)\d*\.xml", name):
                assert without_field_results(etree.fromstring(after.read(name))) == without_field_results(
                    etree.fromstring(before.read(name))
                ), name
        old = etree.fromstring(before.read("word/document.xml"))
        new = etree.fromstring(after.read("word/document.xml"))
    canonical = lambda root, tag: [etree.tostring(e, method="c14n") for e in root.iter(w(tag))]
    assert canonical(new, "sectPr") == canonical(old, "sectPr")
    assert canonical(new, "sdt") == canonical(old, "sdt")
    assert len(canonical(new, "sdt")) == 1


def test_seq_field_fails_with_docx_but_renders_as_pdf(tmp_path):
    def figure(document):
        caption = document.add_paragraph("Figure ")
        samples.add_field(caption, "SEQ Figure \\* ARABIC", "1")

    source = build(tmp_path / "figures.docx", headings=5, extra=figure)
    result = docgen_pdf(source, "--pdf", tmp_path / "figures.pdf", "--docx", tmp_path / "figures-out.docx")
    assert result.returncode != 0
    assert "SEQ" in result.stderr
    assert sorted(p.name for p in tmp_path.iterdir()) == ["figures.docx"]
    result = docgen_pdf(source, "--pdf", tmp_path / "figures.pdf")
    assert result.returncode == 0, result.stderr
    assert "Figure 1" in "".join(pdf_pages(tmp_path / "figures.pdf"))


def test_unsupported_toc_switch_fails_naming_it(tmp_path):
    source = build(tmp_path / "custom-styles.docx", headings=3, toc_switches='\\h \\t "Title,1"')
    result = docgen_pdf(source, "--pdf", tmp_path / "x.pdf", "--docx", tmp_path / "x.docx")
    assert result.returncode != 0
    assert "\\t" in result.stderr
    assert sorted(p.name for p in tmp_path.iterdir()) == ["custom-styles.docx"]


def test_installed_command():
    result = subprocess.run(["docgen-pdf", "--help"], check=False, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert "--docx" in result.stdout
