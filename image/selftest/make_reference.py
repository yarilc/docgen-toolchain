"""The self-test's reference document (design D8).

    python make_reference.py OUTPUT.docx

A fixed DOCX built with python-docx: 60 headings at levels 1 to 3, a table of
contents that grows past one page, a header with two DOCPROPERTY fields (a
core and a custom property), a footer with a PAGE field, a bullet list and a
table. Its text uses only Arial, Calibri, Times New Roman, Courier New and
Cambria, so the PDF must embed only their metric-compatible substitutes and
the symbol font of the bullets. Two runs build documents with the same text,
styles and fields.
"""

import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from docgen_toolchain import samples

TITLE = "docgen reference document"
CUSTOMER = "Reference Customer"
HEADING_FONTS = {1: "Cambria", 2: "Calibri", 3: "Arial"}
BODY_FONTS = ("Times New Roman", "Arial", "Courier New", "Calibri")
TOPICS = (
    "Service scope",
    "Service hours",
    "Incident management",
    "Problem management",
    "Change management",
    "Service levels",
    "Reporting",
    "Escalation",
    "Security",
    "Continuity",
    "Responsibilities",
    "Commercial terms",
)
SENTENCE = (
    "The provider operates the service described in this section according to the agreed procedures, "
    "measures the results every month and reports any deviation to the customer without delay. "
)
THEME_ATTRIBUTES = ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme")


def set_font(properties, name):
    """Give an rPr element explicit fonts and no theme fonts, which would take precedence."""
    fonts = properties.find(qn("w:rFonts"))
    if fonts is None:
        fonts = properties.makeelement(qn("w:rFonts"), {})
        properties.insert(0, fonts)
    for attribute in THEME_ATTRIBUTES:
        fonts.attrib.pop(qn(attribute), None)
    for attribute in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(attribute), name)


def style_font(document, style_name, name, size=None):
    style = document.styles[style_name]
    set_font(style.element.get_or_add_rPr(), name)
    if size:
        style.font.size = Pt(size)


def build(path):
    document = Document()
    defaults = document.styles.element.find(qn("w:docDefaults"))
    set_font(defaults.find(qn("w:rPrDefault")).find(qn("w:rPr")), "Times New Roman")
    for style_name in ("Normal", "Header", "Footer", "Title", "List Bullet"):
        style_font(document, style_name, "Times New Roman")
    for level, name in HEADING_FONTS.items():
        style_font(document, f"Heading {level}", name, size=(16, 13, 11)[level - 1])
    document.core_properties.title = TITLE
    section = document.sections[0]
    header = section.header.paragraphs[0]
    header.add_run("Self-test: ")
    samples.add_field(header, "DOCPROPERTY Title \\* MERGEFORMAT", "title")
    header.add_run(" for ")
    samples.add_field(header, 'DOCPROPERTY "Customer Name" \\* MERGEFORMAT', "customer")
    footer = section.footer.paragraphs[0]
    footer.add_run("Page ")
    samples.add_field(footer, "PAGE", "1")
    document.add_paragraph(TITLE, style="Title")
    document.add_paragraph("Contents")
    samples.add_toc(document)
    body = 0
    for chapter, topic in enumerate(TOPICS, start=1):
        document.add_heading(f"{chapter} {topic}", level=1)
        for part in (1, 2):
            document.add_heading(f"{chapter}.{part} {topic} part {part}", level=2)
            document.add_heading(f"{chapter}.{part}.1 {topic} details {part}", level=3)
            for _ in range(2):
                paragraph = document.add_paragraph()
                run = paragraph.add_run(SENTENCE * 3)
                set_font(run._r.get_or_add_rPr(), BODY_FONTS[body % len(BODY_FONTS)])
                body += 1
        if chapter == 1:
            for item in ("Monitoring", "Maintenance", "Support"):
                document.add_paragraph(item, style="List Bullet")
            table = document.add_table(rows=3, cols=2)
            for row, (name, value) in enumerate((("Priority", "Restoration"), ("P1", "4 hours"), ("P2", "8 hours"))):
                table.cell(row, 0).text = name
                table.cell(row, 1).text = value
    document.save(path)
    samples.set_custom_properties(path, {"Customer Name": CUSTOMER})
    return path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: make_reference.py OUTPUT.docx")
    build(sys.argv[1])
