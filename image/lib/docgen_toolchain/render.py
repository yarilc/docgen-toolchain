"""docgen-pdf: render a DOCX to a PDF, and optionally a DOCX, with indexes and fields updated.

    docgen-pdf INPUT.docx --pdf OUTPUT.pdf [--docx OUTPUT.docx] [--timeout SECONDS]

The input is never modified. LibreOffice runs with a private profile in a
temporary directory outside the workspace, in its own process group, and is
killed with that group when the run exceeds the timeout. Outputs are written to
temporary files beside their final paths and renamed only when every requested
output is complete (document-rendering spec).
"""

import argparse
import ctypes
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from docgen_toolchain import docx_fields

WORKER = Path(__file__).resolve().parents[1] / "uno_worker.py"
SYSTEM_PYTHON = "/usr/bin/python3"
DEFAULT_TIMEOUT = 120.0
PR_SET_CHILD_SUBREAPER = 36
GRACE = 5.0


class RenderError(Exception):
    """A run that cannot produce its outputs; the message names the cause."""


def become_subreaper():
    """Adopt LibreOffice processes orphaned by a killed worker, so they can be reaped."""
    try:
        ctypes.CDLL(None, use_errno=True).prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0)
    except (OSError, AttributeError):
        pass


def reap_children():
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if pid == 0:
            return


def group_alive(group):
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stop_group(process):
    """Terminate, then kill, the worker's process group, and reap what it leaves."""
    group = process.pid
    for sig, wait in ((signal.SIGTERM, GRACE), (signal.SIGKILL, GRACE)):
        try:
            os.killpg(group, sig)
        except ProcessLookupError:
            break
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            reap_children()
            if not group_alive(group):
                break
            time.sleep(0.1)
        if not group_alive(group):
            break
    try:
        process.wait(timeout=GRACE)
    except subprocess.TimeoutExpired:
        pass
    reap_children()


def run_libreoffice(source, work, timeout):
    """Run the UNO worker on source; return the PDF path and the layout report."""
    pdf, report, log = work / "out.pdf", work / "layout.json", work / "soffice.log"
    command = [
        SYSTEM_PYTHON,
        str(WORKER),
        "--input",
        str(source),
        "--pdf",
        str(pdf),
        "--json",
        str(report),
        "--profile",
        str(work / "profile"),
        "--pipe",
        "docgen-" + uuid.uuid4().hex,
        "--log",
        str(log),
    ]
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
        cwd=str(work),
        text=True,
    )
    try:
        _, errors = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_group(process)
        raise RenderError(f"LibreOffice did not finish within {timeout:g} seconds (use --timeout to allow more)")
    finally:
        if process.poll() is None:
            stop_group(process)
    # LibreOffice has exited; anything left in the group is stopped and reaped too.
    if group_alive(process.pid):
        stop_group(process)
    reap_children()
    if process.returncode != 0 or not pdf.is_file() or not report.is_file():
        detail = (errors or "").strip().splitlines()
        raise RenderError("LibreOffice failed to render the document" + (": " + detail[-1] if detail else ""))
    with open(report, encoding="utf-8") as stream:
        return pdf, json.load(stream)


def staged(final, created):
    """A new temporary file beside final; its directory is created if missing."""
    parent = final.parent
    missing = []
    while not parent.exists():
        missing.append(parent)
        parent = parent.parent
    for directory in reversed(missing):
        directory.mkdir()
        created.append(directory)
    descriptor, name = tempfile.mkstemp(prefix="." + final.name + ".", suffix=".docgen-tmp", dir=final.parent)
    umask = os.umask(0)
    os.umask(umask)
    os.fchmod(descriptor, 0o666 & ~umask)
    os.close(descriptor)
    return Path(name)


def check_paths(source, outputs):
    if not source.is_file():
        raise RenderError(f"{source} does not exist or is not a file")
    resolved = {source.resolve()}
    for output in outputs:
        if output.resolve() in resolved:
            raise RenderError(f"{output} is used twice; the input and each output need their own path")
        if output.is_dir():
            raise RenderError(f"{output} is a directory")
        resolved.add(output.resolve())


def render(source, pdf, docx=None, timeout=DEFAULT_TIMEOUT):
    outputs = [pdf] + ([docx] if docx else [])
    check_paths(source, outputs)
    try:
        if docx:
            docx_fields.check_supported(docx_fields.Package(source))
        work = Path(tempfile.mkdtemp(prefix="docgen-pdf-"))
    except docx_fields.FieldError as error:
        raise RenderError(str(error)) from None
    staging, created = [], []
    try:
        libreoffice_input = work / "input.docx"
        try:
            docx_fields.prepare_for_libreoffice(docx_fields.Package(source), libreoffice_input)
        except docx_fields.FieldError as error:
            raise RenderError(str(error)) from None
        rendered, layout = run_libreoffice(libreoffice_input, work, timeout)
        pdf_stage = staged(pdf, created)
        staging.append((pdf_stage, pdf))
        shutil.copyfile(rendered, pdf_stage)
        if docx:
            docx_stage = staged(docx, created)
            staging.append((docx_stage, docx))
            try:
                docx_fields.write_deliverable(docx_fields.Package(source), layout, docx_stage)
            except docx_fields.FieldError as error:
                raise RenderError(str(error)) from None
        for stage, final in staging:
            os.replace(stage, final)
        staging.clear()
        created.clear()
    finally:
        for stage, _ in staging:
            stage.unlink(missing_ok=True)
        for directory in reversed(created):
            try:
                directory.rmdir()
            except OSError:
                pass
        shutil.rmtree(work, ignore_errors=True)


def positive_seconds(text):
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number of seconds: {text!r}") from None
    if not 0 < value <= 86400:
        raise argparse.ArgumentTypeError("the timeout must be between 0 and 86400 seconds")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="docgen-pdf",
        description="Update the tables of contents and fields of a DOCX with LibreOffice, and write a PDF and "
        "optionally a DOCX with the same results. The input is never modified.",
    )
    parser.add_argument("input", type=Path, help="the DOCX to render")
    parser.add_argument("--pdf", type=Path, required=True, help="the PDF to write")
    parser.add_argument("--docx", type=Path, help="also write a DOCX with the updated table of contents and fields")
    parser.add_argument(
        "--timeout",
        type=positive_seconds,
        default=DEFAULT_TIMEOUT,
        help="stop LibreOffice after this many seconds (default: %(default)g)",
    )
    args = parser.parse_args(argv)
    become_subreaper()
    try:
        render(args.input, args.pdf, args.docx, args.timeout)
    except RenderError as error:
        print("docgen-pdf: error: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
