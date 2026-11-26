# document-rendering Specification

## Purpose

Turn a DOCX produced by the document generator into the customer deliverables,
a PDF and a DOCX, with the tables of contents and fields brought up to date,
because the generator itself cannot compute them.

## Requirements

### Requirement: Rendering command
The image SHALL provide `docgen-pdf <input.docx> --pdf <output.pdf> [--docx <output.docx>]`.
It SHALL read the input DOCX, which it never modifies, and write the requested
outputs. It SHALL exit 0 only when every requested output was written.

#### Scenario: PDF only
- **WHEN** `docgen-pdf report.docx --pdf report.pdf` runs
- **THEN** it writes `report.pdf`, leaves `report.docx` unchanged and exits 0

#### Scenario: Both deliverables
- **WHEN** `docgen-pdf draft.docx --pdf out/report.pdf --docx out/report.docx` runs
- **THEN** it writes both outputs and exits 0

### Requirement: Indexes and fields updated before output
Before writing any output, `docgen-pdf` SHALL update every index of the
document, such as the table of contents, and every field. It SHALL then
update the indexes again, so that page numbers stay correct when the update
itself changes the length of the index.

#### Scenario: Stale table of contents
- **WHEN** the input DOCX has a table of contents field with no entries, as python-docx writes it
- **THEN** the PDF contains a table of contents that lists every heading at the levels the field names, for example 1 to 3, with the page on which it appears in the PDF

#### Scenario: Table of contents grows by a page
- **WHEN** the updated table of contents is one page longer than the stale one
- **THEN** every page number in the PDF's table of contents matches the page of its heading in the PDF

#### Scenario: Document property field
- **WHEN** a header contains a field that shows a document property set by the generator
- **THEN** the PDF shows the property's value in that header

### Requirement: DOCX deliverable matches the PDF
A DOCX output SHALL be the input DOCX with only these parts replaced by the
values of the PDF from the same run:
- the table of contents entries;
- page reference field results;
- document property field results.

Fields that Word recomputes on layout or opening (page, page count, date,
time) SHALL be left to Word. With a DOCX output, any other field type SHALL
fail the run, naming the field type.

#### Scenario: Same table of contents in both deliverables
- **WHEN** `docgen-pdf` writes a PDF and a DOCX from one input
- **THEN** the table of contents entries and page numbers of the DOCX equal those of the PDF

#### Scenario: Page number in the footer
- **WHEN** the input has a page number field in its footer and a DOCX output is requested
- **THEN** the DOCX keeps that field, which Word computes for each page

#### Scenario: Unsupported field with a DOCX output
- **WHEN** the input contains a sequence field, such as a figure number, and a DOCX output is requested
- **THEN** `docgen-pdf` exits non-zero naming the field type, and writes no output

#### Scenario: Unsupported field with a PDF only
- **WHEN** the same input is rendered with a PDF output only
- **THEN** the PDF is written with the field updated by LibreOffice

### Requirement: DOCX deliverable keeps the template
The DOCX output SHALL keep, from the input DOCX: the style definitions, the
section page setup, the header and footer content, the core and custom
document properties, and the content controls. Only index entries, field
results and the bookmarks that index entries link to MAY differ.

#### Scenario: Corporate template preserved
- **WHEN** a DOCX built on a corporate Word template is rendered with a DOCX output
- **THEN** the output's styles, page setup, headers, footers, document properties and content controls equal the input's

### Requirement: Isolated runs
Each run SHALL use its own LibreOffice user profile outside the workspace,
and SHALL remove it when it ends. Runs SHALL NOT interfere with each other.
A run SHALL NOT create files in the workspace other than its requested
outputs.

#### Scenario: Parallel runs
- **WHEN** two `docgen-pdf` runs start at the same time in one container, for example from `make -j2`
- **THEN** both succeed with correct outputs

#### Scenario: Clean workspace
- **WHEN** a run finishes, successfully or not
- **THEN** the workspace contains no new files other than the requested outputs, and no LibreOffice profile or lock file

### Requirement: All-or-nothing outputs
`docgen-pdf` SHALL write each output to its final path only when the output
is complete. On failure it SHALL exit non-zero with a message naming the
cause, and leave no partial output.

#### Scenario: Corrupt input
- **WHEN** the input is not a readable DOCX
- **THEN** `docgen-pdf` exits non-zero naming the input, and no output file is created

#### Scenario: Existing output on failure
- **WHEN** an output path already holds a file from an earlier run and the current run fails
- **THEN** that file is unchanged

### Requirement: Bounded run time
`docgen-pdf` SHALL stop a run that exceeds its timeout. The timeout SHALL have
a default and be overridable per run. When it stops a run, it SHALL terminate
every LibreOffice process it started.

#### Scenario: Conversion hangs
- **WHEN** LibreOffice does not finish before the timeout
- **THEN** `docgen-pdf` exits non-zero reporting the timeout, no LibreOffice process of that run remains, and no output is written
