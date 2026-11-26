"""Building blocks for sample documents: fields, tables of contents and custom properties.

The self-test's reference document and the kit's tests build their DOCX files
with these helpers on top of python-docx, which has no API for fields.
"""

import zipfile

from docx.oxml import OxmlElement
from docx.oxml.ns import qn

CUSTOM_PART = "docProps/custom.xml"
CUSTOM_TYPE = "application/vnd.openxmlformats-officedocument.custom-properties+xml"
CUSTOM_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties"
FMTID = "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}"


def _run(paragraph, child):
    run = OxmlElement("w:r")
    run.append(child)
    paragraph._p.append(run)
    return run


def add_field(paragraph, instruction, result=None):
    """Append a complex field to a python-docx paragraph, each part in its own run."""
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    _run(paragraph, begin)
    text = OxmlElement("w:instrText")
    text.set(qn("xml:space"), "preserve")
    text.text = f" {instruction} "
    _run(paragraph, text)
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    _run(paragraph, separate)
    if result is not None:
        shown = OxmlElement("w:t")
        shown.set(qn("xml:space"), "preserve")
        shown.text = result
        _run(paragraph, shown)
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    _run(paragraph, end)


def add_toc(document, levels="1-3", switches="\\h \\z \\u"):
    """Append an empty table of contents field, as python-docx generators usually write it."""
    paragraph = document.add_paragraph()
    add_field(paragraph, f'TOC \\o "{levels}" {switches}')
    return paragraph


def add_bookmark(paragraph, name, identifier):
    """Wrap a python-docx paragraph's content in a bookmark."""
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(identifier))
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(identifier))
    properties = paragraph._p.pPr
    if properties is not None:
        properties.addnext(start)
    else:
        paragraph._p.insert(0, start)
    paragraph._p.append(end)


def set_custom_properties(path, properties):
    """Add text custom properties to a saved DOCX, in place."""
    with zipfile.ZipFile(path) as archive:
        entries = [(info, archive.read(info.filename)) for info in archive.infolist()]
    items = "".join(
        f'<property fmtid="{FMTID}" pid="{number}" name="{_escape(name)}"><vt:lpwstr>{_escape(value)}</vt:lpwstr>'
        "</property>"
        for number, (name, value) in enumerate(properties.items(), start=2)
    )
    custom = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
        f'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">{items}</Properties>'
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for info, data in entries:
            if info.filename == "[Content_Types].xml" and CUSTOM_PART.encode() not in data:
                data = data.replace(
                    b"</Types>",
                    b'<Override PartName="/%s" ContentType="%s"/></Types>'
                    % (CUSTOM_PART.encode(), CUSTOM_TYPE.encode()),
                )
            elif info.filename == "_rels/.rels" and CUSTOM_REL.encode() not in data:
                data = data.replace(
                    b"</Relationships>",
                    b'<Relationship Id="rIdDocgenCustom" Type="%s" Target="%s"/></Relationships>'
                    % (CUSTOM_REL.encode(), CUSTOM_PART.encode()),
                )
            elif info.filename == CUSTOM_PART:
                continue
            archive.writestr(info, data)
        archive.writestr(CUSTOM_PART, custom)


def _escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
