"""Fields of a DOCX for docgen-pdf (document-rendering spec, design D7).

The module reads a DOCX package and works on its fields:

- check_supported() refuses, before any rendering, the fields that the DOCX
  deliverable cannot carry;
- prepare_for_libreoffice() writes the copy that LibreOffice renders: every
  DOCPROPERTY result computed from the document's own properties, because
  LibreOffice keeps stale results for custom properties, and a placeholder in
  empty tables of contents, which LibreOffice otherwise drops;
- write_deliverable() writes the DOCX deliverable: the input with only the
  table of contents result, the PAGEREF and DOCPROPERTY results and the
  bookmarks that table of contents entries link to replaced.
"""

import copy
import re
import zipfile

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DC = "http://purl.org/dc/elements/1.1/"
EP = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
CUSTOM = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
VT = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"

DOCUMENT = "word/document.xml"
STORY = re.compile(r"word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml")
# Fields whose results Word computes on layout or opening: left to Word.
LAYOUT_FIELDS = {"PAGE", "NUMPAGES", "SECTIONPAGES", "DATE", "TIME"}
SUPPORTED = {"TOC", "PAGEREF", "DOCPROPERTY"} | LAYOUT_FIELDS
TOC_SWITCHES = {"o", "h", "z", "u"}
TOC_PLACEHOLDER = "Table of contents"
# DOCPROPERTY names of the core and extended properties: (part, namespace, element).
NAMED_PROPERTIES = {
    "title": ("core", DC, "title"),
    "subject": ("core", DC, "subject"),
    "author": ("core", DC, "creator"),
    "keywords": ("core", CP, "keywords"),
    "comments": ("core", DC, "description"),
    "category": ("core", CP, "category"),
    "lastsavedby": ("core", CP, "lastModifiedBy"),
    "revisionnumber": ("core", CP, "revision"),
    "company": ("app", EP, "Company"),
    "manager": ("app", EP, "Manager"),
}
TEXT_TYPES = {"lpwstr", "lpstr", "bstr", "i1", "i2", "i4", "i8", "int", "ui1", "ui2", "ui4", "ui8", "uint", "r4", "r8"}
TEXT_FORMATS = {"MERGEFORMAT", "CHARFORMAT"}
CASE_FORMATS = {
    "UPPER": str.upper,
    "LOWER": str.lower,
    "CAPS": lambda text: " ".join(word[:1].upper() + word[1:] for word in text.split(" ")),
    "FIRSTCAP": lambda text: text[:1].upper() + text[1:],
}
TOKEN = re.compile(r'"([^"]*)"|(\S+)')
# Word's built-in TOC styles indent each level by 220 twips.
TOC_INDENT = 220
DEFAULT_TEXT_WIDTH = 9360


class FieldError(Exception):
    """A document or field that docgen-pdf cannot handle."""


def w(tag):
    return f"{{{W}}}{tag}"


def tokens(instruction):
    """Words of a field instruction; a quoted string is one word without its quotes."""
    return [match.group(1) if match.group(1) is not None else match.group(2) for match in TOKEN.finditer(instruction)]


class Field:
    """One field: complex (fldChar runs) or simple (w:fldSimple)."""

    def __init__(self, part, root, parent, begin=None, simple=None):
        self.part = part
        self.root = root
        self.parent = parent
        self.begin = begin
        self.simple = simple
        self.instruction_parts = []
        self.separate = None
        self.end = None
        # A field that starts before its parent's separator is part of the parent's instruction.
        self.in_instruction = parent is not None and parent.simple is None and parent.separate is None

    @property
    def instruction(self):
        if self.simple is not None:
            return self.simple.get(w("instr"), "")
        return "".join(self.instruction_parts)

    @property
    def type(self):
        words = self.instruction.split()
        return words[0].upper() if words else ""

    def ignored(self):
        """Fields inside another field's instruction or inside a table of contents result."""
        field = self
        while field.parent is not None:
            if field.in_instruction or field.parent.type == "TOC":
                return True
            field = field.parent
        return False


def scan(root, part):
    """Every field of one story part, in document order."""
    fields, stack = [], []
    for element in root.iter(w("fldChar"), w("instrText"), w("fldSimple")):
        if element.tag == w("fldSimple"):
            fields.append(Field(part, root, stack[-1] if stack else None, simple=element))
        elif element.tag == w("instrText"):
            if stack and stack[-1].separate is None:
                stack[-1].instruction_parts.append(element.text or "")
        else:
            kind = element.get(w("fldCharType"))
            run = element.getparent()
            if kind == "begin":
                field = Field(part, root, stack[-1] if stack else None, begin=run)
                fields.append(field)
                stack.append(field)
            elif kind == "separate" and stack:
                stack[-1].separate = run
            elif kind == "end" and stack:
                stack.pop().end = run
    if stack:
        raise FieldError("{}: a {} field has no end".format(part, stack[-1].type or "field"))
    return fields


def split_field_runs(root):
    """Give every fldChar and instrText a run of its own, keeping the run properties."""
    for run in list(root.iter(w("r"))):
        content = [child for child in run if child.tag != w("rPr")]
        if len(content) < 2 or not any(child.tag in (w("fldChar"), w("instrText")) for child in content):
            continue
        properties = run.find(w("rPr"))
        for child in content:
            piece = etree.Element(w("r"), dict(run.attrib))
            if properties is not None:
                piece.append(copy.deepcopy(properties))
            piece.append(child)
            run.addprevious(piece)
        run.getparent().remove(run)


def make_run(properties, *children):
    run = etree.Element(w("r"))
    if properties is not None:
        run.append(copy.deepcopy(properties))
    for child in children:
        run.append(child)
    return run


def text_element(text):
    element = etree.Element(w("t"))
    element.text = text
    element.set(f"{{{XML_NS}}}space", "preserve")
    return element


def field_char(kind):
    element = etree.Element(w("fldChar"))
    element.set(w("fldCharType"), kind)
    return element


def instruction_element(text):
    element = etree.Element(w("instrText"))
    element.set(f"{{{XML_NS}}}space", "preserve")
    element.text = text
    return element


def result_runs(field):
    """The runs of a complex field's result, when it lies in one container."""
    if field.separate is None:
        return []
    runs, node = [], field.separate.getnext()
    while node is not None and node is not field.end:
        runs.append(node)
        node = node.getnext()
    return runs


def has_result_text(field):
    """Whether the field's result shows any text, across paragraphs if needed."""
    if field.simple is not None:
        return any(node.text and node.text.strip() for node in field.simple.iter(w("t")))
    if field.separate is None:
        return False
    inside = False
    for element in field.root.iter():
        if element is field.separate:
            inside = True
        elif element is field.end:
            return False
        elif inside and element.tag == w("t") and element.text and element.text.strip():
            return True
    return False


def set_result(field, text):
    """Replace a field's result with one run of text, keeping the result's run properties."""
    if field.simple is not None:
        first = field.simple.find(w("r"))
        properties = first.find(w("rPr")) if first is not None else None
        for child in list(field.simple):
            if child.tag != w("fldData"):
                field.simple.remove(child)
        field.simple.append(make_run(properties, text_element(text)))
        return
    container = field.end.getparent()
    if field.begin.getparent() is not container or (
        field.separate is not None and field.separate.getparent() is not container
    ):
        raise FieldError(f"{field.part}: a {field.type} field spans more than one paragraph")
    properties = field.begin.find(w("rPr"))
    for node in result_runs(field):
        if node.tag == w("r") and node.find(w("t")) is not None:
            properties = node.find(w("rPr"))
            break
    if field.separate is None:
        field.separate = make_run(field.begin.find(w("rPr")), field_char("separate"))
        field.end.addprevious(field.separate)
    for node in result_runs(field):
        container.remove(node)
    field.end.addprevious(make_run(properties, text_element(text)))


class Package:
    """A DOCX package with its story parts parsed."""

    def __init__(self, path):
        self.path = str(path)
        try:
            with zipfile.ZipFile(path) as archive:
                self.infos = archive.infolist()
                self.data = {info.filename: archive.read(info.filename) for info in self.infos}
        except (zipfile.BadZipFile, OSError, KeyError, EOFError) as error:
            raise FieldError(f"{path} is not a readable DOCX: {error}") from None
        if DOCUMENT not in self.data or "[Content_Types].xml" not in self.data:
            raise FieldError(f"{path} is not a readable DOCX: it has no {DOCUMENT}")
        self.parts = {}
        self.modified = set()
        for name in self.data:
            if STORY.fullmatch(name):
                self.parts[name] = self.parse(name)

    def parse(self, name):
        parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
        try:
            return etree.fromstring(self.data[name], parser)
        except etree.XMLSyntaxError as error:
            raise FieldError(f"{self.path} is not a readable DOCX: {name}: {error}") from None

    def optional(self, name):
        return self.parse(name) if name in self.data else None

    def fields(self):
        found = []
        for name, root in self.parts.items():
            found.extend(scan(root, name))
        return found

    def relationship_target(self, kind):
        rels = self.optional("_rels/.rels")
        if rels is None:
            return None
        for rel in rels.iter(f"{{{REL}}}Relationship"):
            if rel.get("Type", "").endswith("/" + kind):
                return rel.get("Target", "").lstrip("/")
        return None

    def write(self, destination):
        with zipfile.ZipFile(destination, "w") as archive:
            for info in self.infos:
                data = self.data[info.filename]
                if info.filename in self.modified:
                    data = etree.tostring(
                        self.parts[info.filename], xml_declaration=True, encoding="UTF-8", standalone=True
                    )
                archive.writestr(info, data)

    def normalize_field_runs(self):
        for name, root in self.parts.items():
            split_field_runs(root)
            self.modified.add(name)


# Classification


def toc_switches(instruction):
    """The switches of a TOC instruction: {'o': (first, last), 'h': True, ...}."""
    words = tokens(instruction)[1:]
    switches, position = {}, 0
    while position < len(words):
        word = words[position]
        if not word.startswith("\\") or len(word) < 2:
            raise FieldError(f"the TOC argument {word!r} is not supported")
        name = word[1:].lower()
        if name not in TOC_SWITCHES:
            raise FieldError(f"the TOC switch {word} is not supported with --docx")
        if name == "o":
            value = "1-9"
            if position + 1 < len(words) and not words[position + 1].startswith("\\"):
                value = words[position + 1]
                position += 1
            match = re.fullmatch(r"([1-9])-([1-9])", value)
            if not match or int(match.group(1)) > int(match.group(2)):
                raise FieldError(f"the TOC switch \\o {value!r} is not a level range")
            switches["o"] = (int(match.group(1)), int(match.group(2)))
        else:
            switches[name] = True
        position += 1
    if "o" not in switches:
        raise FieldError("a TOC field without the \\o switch is not supported with --docx")
    return switches


def check_supported(package):
    """Refuse the fields the DOCX deliverable cannot carry (spec: unsupported field with a DOCX output)."""
    for field in package.fields():
        if field.ignored():
            continue
        kind = field.type
        if kind not in SUPPORTED:
            raise FieldError(
                "--docx does not support {} fields (in {}); render a PDF only, or remove the field".format(
                    kind or "empty", field.part
                )
            )
        if kind == "TOC":
            if field.part != DOCUMENT or field.simple is not None:
                raise FieldError("a TOC field is supported with --docx only as a complex field in the document body")
            toc_switches(field.instruction)
        elif kind == "PAGEREF":
            pageref_target(field)
        elif kind == "DOCPROPERTY":
            property_request(field)


# Document properties


def property_request(field):
    """(name, case function or None) of a DOCPROPERTY field."""
    words = tokens(field.instruction)[1:]
    if not words:
        raise FieldError(f"{field.part}: a DOCPROPERTY field names no property")
    name, case, position = words[0], None, 1
    while position < len(words):
        if words[position] == "\\*" and position + 1 < len(words):
            fmt = words[position + 1].upper()
            if fmt in CASE_FORMATS:
                case = CASE_FORMATS[fmt]
            elif fmt not in TEXT_FORMATS:
                raise FieldError(f"the DOCPROPERTY format \\* {words[position + 1]} is not supported")
            position += 2
        else:
            raise FieldError(f"the DOCPROPERTY switch {words[position]} is not supported")
    return name, case


def document_properties(package):
    """Property values by lowercase DOCPROPERTY name."""
    values = {}
    sources = {
        "core": package.relationship_target("core-properties") or "docProps/core.xml",
        "app": package.relationship_target("extended-properties") or "docProps/app.xml",
    }
    roots = {key: package.optional(name) for key, name in sources.items()}
    for key, (part, namespace, element) in NAMED_PROPERTIES.items():
        root = roots[part]
        found = root.find(f"{{{namespace}}}{element}") if root is not None else None
        values[key] = (found.text or "") if found is not None else ""
    custom = package.optional(package.relationship_target("custom-properties") or "docProps/custom.xml")
    if custom is not None:
        for item in custom.iter(f"{{{CUSTOM}}}property"):
            value = next(iter(item), None)
            name = item.get("name", "").lower()
            if value is None:
                continue
            kind = etree.QName(value).localname
            if kind == "bool":
                values[name] = "Y" if (value.text or "").strip().lower() in ("1", "true") else "N"
            elif kind in TEXT_TYPES:
                values[name] = value.text or ""
            else:
                values[name] = FieldError(
                    "the document property {!r} has the type {}, which DOCPROPERTY fields do not support".format(
                        item.get("name"), kind
                    )
                )
    return values


def property_value(field, values):
    name, case = property_request(field)
    value = values.get(name.lower())
    if value is None:
        raise FieldError(f"the DOCPROPERTY field names {name!r}, which is not a property of the document")
    if isinstance(value, FieldError):
        raise value
    return case(value) if case else value


def fill_document_properties(package):
    values = document_properties(package)
    for field in package.fields():
        if not field.ignored() and field.type == "DOCPROPERTY":
            set_result(field, property_value(field, values))
            package.modified.add(field.part)


# LibreOffice input


def prepare_for_libreoffice(package, destination):
    """Write the copy LibreOffice renders: DOCPROPERTY results and non-empty TOC results."""
    package.normalize_field_runs()
    fill_document_properties(package)
    for field in package.fields():
        if field.ignored() or field.type != "TOC" or field.simple is not None:
            continue
        if has_result_text(field):
            continue
        if field.separate is None:
            field.separate = make_run(field.begin.find(w("rPr")), field_char("separate"))
            field.end.addprevious(field.separate)
        field.separate.addnext(make_run(None, text_element(TOC_PLACEHOLDER)))
        package.modified.add(field.part)
    package.write(destination)


# DOCX deliverable


def pageref_target(field):
    words = tokens(field.instruction)[1:]
    if not words or words[0].startswith("\\"):
        raise FieldError(f"{field.part}: a PAGEREF field names no bookmark")
    position = 1
    while position < len(words):
        word = words[position]
        if word.lower() == "\\h":
            position += 1
        elif word == "\\*" and position + 1 < len(words) and words[position + 1].upper() in TEXT_FORMATS:
            position += 2
        else:
            raise FieldError(f"the PAGEREF switch {word} is not supported with --docx")
    return words[0]


class Styles:
    """Paragraph style facts from word/styles.xml."""

    def __init__(self, package):
        self.root = package.optional("word/styles.xml")
        self.by_id, self.default = {}, None
        if self.root is None:
            return
        for style in self.root.iter(w("style")):
            if style.get(w("type")) != "paragraph":
                continue
            self.by_id[style.get(w("styleId"))] = style
            if style.get(w("default")) in ("1", "true", "on"):
                self.default = style.get(w("styleId"))

    def chain(self, style_id):
        seen = set()
        while style_id and style_id in self.by_id and style_id not in seen:
            seen.add(style_id)
            style = self.by_id[style_id]
            yield style
            based = style.find(w("basedOn"))
            style_id = based.get(w("val")) if based is not None else None

    def outline_level(self, style_id):
        for style in self.chain(style_id or self.default):
            level = style.find("{}/{}".format(w("pPr"), w("outlineLvl")))
            if level is not None:
                value = int(level.get(w("val"), "9"))
                return value + 1 if value < 9 else None
        return None

    def toc_style(self, level):
        """The styleId of Word's built-in 'toc N' style, when the document defines it."""
        for style_id, style in self.by_id.items():
            name = style.find(w("name"))
            if name is not None and name.get(w("val"), "").lower() == f"toc {level}":
                return style_id
        return None

    def has_right_tab(self, style_id):
        for style in self.chain(style_id):
            for tab in style.iterfind("{}/{}/{}".format(w("pPr"), w("tabs"), w("tab"))):
                if tab.get(w("val")) in ("right", "end"):
                    return True
        return False


def paragraph_text(paragraph):
    return "".join(node.text or "" for node in paragraph.iter(w("t")))


def normalized(text):
    return " ".join(text.split())


def headings(body, styles, levels, use_outline):
    """Top-level body paragraphs that a TOC with these switches lists: (paragraph, level, text)."""
    first, last = levels
    found = []
    for paragraph in body.iterchildren(w("p")):
        properties = paragraph.find(w("pPr"))
        level = None
        if use_outline and properties is not None and properties.find(w("outlineLvl")) is not None:
            value = int(properties.find(w("outlineLvl")).get(w("val"), "9"))
            level = value + 1 if value < 9 else None
        if level is None:
            style = properties.find(w("pStyle")) if properties is not None else None
            level = styles.outline_level(style.get(w("val")) if style is not None else None)
        text = paragraph_text(paragraph)
        if level is not None and first <= level <= last and text.strip():
            found.append((paragraph, level, text))
    return found


def matches(entry_text, heading_text):
    """A TOC entry shows the heading, possibly after its number and a tab."""
    return normalized(entry_text) == normalized(heading_text) or (
        normalized(entry_text.split("\t")[-1]) == normalized(heading_text)
    )


def text_width(body, paragraph):
    """Text width in twips of the section that holds the paragraph."""
    section = None
    top = paragraph
    while top.getparent() is not body:
        top = top.getparent()
    for node in top.itersiblings():
        found = node.find("{}/{}".format(w("pPr"), w("sectPr"))) if node.tag == w("p") else None
        if found is not None:
            section = found
            break
    if section is None:
        section = body.find(w("sectPr"))
    try:
        size = section.find(w("pgSz"))
        margins = section.find(w("pgMar"))
        return int(size.get(w("w"))) - int(margins.get(w("left"))) - int(margins.get(w("right")))
    except (AttributeError, TypeError, ValueError):
        return DEFAULT_TEXT_WIDTH


class Bookmarks:
    """Bookmark names and ids across the story parts, and new _Toc bookmarks."""

    def __init__(self, package):
        self.names, self.next_id = set(), 0
        for root in package.parts.values():
            for mark in root.iter(w("bookmarkStart")):
                self.names.add(mark.get(w("name")))
                try:
                    self.next_id = max(self.next_id, int(mark.get(w("id"), "0")) + 1)
                except ValueError:
                    pass
        self.counter = 100000000

    def heading_mark(self, paragraph):
        for mark in paragraph.iterchildren(w("bookmarkStart")):
            if (mark.get(w("name")) or "").startswith("_Toc"):
                return mark.get(w("name"))
        while f"_Toc{self.counter}" in self.names:
            self.counter += 1
        name = f"_Toc{self.counter}"
        self.names.add(name)
        start = etree.Element(w("bookmarkStart"))
        start.set(w("id"), str(self.next_id))
        start.set(w("name"), name)
        end = etree.Element(w("bookmarkEnd"))
        end.set(w("id"), str(self.next_id))
        self.next_id += 1
        properties = paragraph.find(w("pPr"))
        if properties is not None:
            properties.addnext(start)
        else:
            paragraph.insert(0, start)
        paragraph.append(end)
        return name


def entry_properties(styles, level, width, section):
    properties = etree.Element(w("pPr"))
    style_id = styles.toc_style(level)
    if style_id:
        etree.SubElement(properties, w("pStyle")).set(w("val"), style_id)
    if not (style_id and styles.has_right_tab(style_id)):
        tabs = etree.SubElement(properties, w("tabs"))
        tab = etree.SubElement(tabs, w("tab"))
        tab.set(w("val"), "right")
        tab.set(w("leader"), "dot")
        tab.set(w("pos"), str(width))
    if not style_id:
        indent = etree.SubElement(properties, w("ind"))
        indent.set(w("left"), str((level - 1) * TOC_INDENT))
    if section is not None:
        properties.append(section)
    return properties


def entry_content(text, page, mark, switches):
    """The runs of one entry: text, tab and a PAGEREF field, in a hyperlink with \\h."""
    plain = etree.Element(w("rPr"))
    etree.SubElement(plain, w("noProof"))
    hidden = copy.deepcopy(plain)
    if switches.get("z"):
        etree.SubElement(hidden, w("webHidden"))
    runs = []
    for position, piece in enumerate(text.split("\t")):
        if position:
            runs.append(make_run(plain, etree.Element(w("tab"))))
        if piece:
            runs.append(make_run(plain, text_element(piece)))
    runs.append(make_run(hidden, etree.Element(w("tab"))))
    runs.append(make_run(hidden, field_char("begin")))
    runs.append(make_run(hidden, instruction_element(f" PAGEREF {mark} \\h ")))
    runs.append(make_run(hidden, field_char("separate")))
    runs.append(make_run(hidden, text_element(page)))
    runs.append(make_run(hidden, field_char("end")))
    if not switches.get("h"):
        return runs
    link = etree.Element(w("hyperlink"))
    link.set(w("anchor"), mark)
    link.set(w("history"), "1")
    for run in runs:
        link.append(run)
    return [link]


def paragraph_of(node):
    while node is not None and node.tag != w("p"):
        node = node.getparent()
    return node


def rewrite_toc(field, entries, body, styles, bookmarks):
    switches = toc_switches(field.instruction)
    listed = headings(body, styles, switches["o"], switches.get("u", False))
    if len(listed) != len(entries):
        raise FieldError(
            f"the table of contents has {len(entries)} entries in LibreOffice, but the document has "
            f"{len(listed)} headings at levels {switches['o'][0]}-{switches['o'][1]}"
        )
    for number, ((level, text, _page), (_paragraph, heading_level, heading_text)) in enumerate(
        zip(entries, listed), start=1
    ):
        if level != heading_level or not matches(text, heading_text):
            raise FieldError(
                f"table of contents entry {number}, {text!r} at level {level}, does not match the heading "
                f"{heading_text!r} at level {heading_level}"
            )
    first, last = paragraph_of(field.begin), paragraph_of(field.end)
    if (
        field.begin.getparent() is not first
        or field.end.getparent() is not last
        or first.getparent() is not last.getparent()
        or (field.separate is not None and field.separate.getparent() is not first)
    ):
        raise FieldError(
            "the TOC field's structure is not supported: its begin, separator and end must be runs "
            "of paragraphs in the same container"
        )
    if field.separate is None:
        field.separate = make_run(field.begin.find(w("rPr")), field_char("separate"))
        last_instruction = field.begin
        node = field.begin.getnext()
        while node is not None and node is not field.end and node.find(w("instrText")) is not None:
            last_instruction = node
            node = node.getnext()
        last_instruction.addnext(field.separate)
    # The trailing part of the end paragraph: the end run and what follows it.
    if first is last:
        tail = []
        node = field.end
        while node is not None:
            tail.append(node)
            node = node.getnext()
    node = field.separate.getnext()
    while node is not None and (first is not last or node is not field.end):
        following = node.getnext()
        first.remove(node)
        node = following
    if first is not last:
        between = first.getnext()
        while between is not None and between is not last:
            following = between.getnext()
            between.getparent().remove(between)
            between = following
        node = last.find(w("pPr"))
        node = node.getnext() if node is not None else (last[0] if len(last) else None)
        while node is not None and node is not field.end:
            following = node.getnext()
            last.remove(node)
            node = following
    else:
        for node in tail:
            first.remove(node)
    if not entries:
        if first is last:
            for node in tail:
                first.append(node)
        return
    width = text_width(body, first)
    marks = [bookmarks.heading_mark(paragraph) for paragraph, _, _ in listed]
    old = first.find(w("pPr"))
    section = old.find(w("sectPr")) if old is not None else None
    if old is not None:
        first.remove(old)
    previous = first
    for index, ((level, text, page), mark) in enumerate(zip(entries, marks)):
        if index == 0:
            paragraph = first
            paragraph.insert(0, entry_properties(styles, level, width, None))
        else:
            paragraph = etree.Element(w("p"))
            paragraph.append(entry_properties(styles, level, width, None))
            previous.addnext(paragraph)
        for item in entry_content(text, page, mark, switches):
            paragraph.append(item)
        previous = paragraph
    if first is last:
        for node in tail:
            previous.append(node)
    if section is not None:
        # The section break stays on the paragraph that ended the section.
        target = previous.find(w("pPr"))
        target.append(section)


def write_deliverable(package, layout, destination):
    """Write the DOCX deliverable from the input package and LibreOffice's layout report."""
    package.normalize_field_runs()
    root = package.parts[DOCUMENT]
    body = root.find(w("body"))
    styles = Styles(package)
    bookmarks = Bookmarks(package)
    tocs = [field for field in scan(root, DOCUMENT) if not field.ignored() and field.type == "TOC"]
    if len(tocs) != len(layout["tocs"]):
        raise FieldError(
            f"the document has {len(tocs)} TOC fields, but LibreOffice built {len(layout['tocs'])} tables of contents"
        )
    for field, entries in zip(tocs, layout["tocs"]):
        rewrite_toc(field, entries, body, styles, bookmarks)
    values = document_properties(package)
    for field in package.fields():
        if field.ignored():
            continue
        if field.type == "DOCPROPERTY":
            set_result(field, property_value(field, values))
        elif field.type == "PAGEREF":
            mark = pageref_target(field)
            if mark not in layout["bookmarks"]:
                raise FieldError(f"LibreOffice reports no page for the bookmark {mark!r} of a PAGEREF field")
            set_result(field, str(layout["bookmarks"][mark]))
    package.modified.update(package.parts)
    package.write(destination)
