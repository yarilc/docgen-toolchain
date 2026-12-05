"""The generated sandbox recipe (operator-kit spec: Generated sandbox recipe, Agent guidance in the recipe).

Run inside the image without network: `make test`. With HULL_REFERENCE_CHECKOUT naming a
hull-core checkout (make test HULL_REFERENCE_CHECKOUT=...), the sandbox's own
validate_recipe checks the output too.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[2]
VERSION = (KIT / "VERSION").read_text().strip()
IMAGE_ID = "0123456789abcdef" * 4
# Keys an image-only recipe may have (hull-core setup/toolchains.py).
ALLOWED = {"schema", "name", "version", "check", "default", "path", "env", "requires", "notes", "images"}


def docgen_recipe(*args):
    return subprocess.run(
        [sys.executable, "-m", "docgen_toolchain.recipe", *args],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
        env=dict(os.environ, PYTHONPATH=str(KIT / "image/lib")),
    )


@pytest.fixture(scope="module")
def recipe():
    result = docgen_recipe("--image-id", IMAGE_ID)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_recipe_names_the_built_image(recipe):
    image = f"localhost/docgen:{VERSION}"
    assert recipe["schema"] == 2
    assert recipe["name"] == "docgen"
    assert recipe["version"] == VERSION
    assert recipe["images"] == [{"local": "sha256:" + IMAGE_ID, "name": image}]
    assert recipe["check"] == ["podman", "run", "--rm", "--network=none", image, "selftest"]
    assert recipe["default"] is False


def test_recipe_has_only_keys_the_sandbox_accepts(recipe):
    assert set(recipe) <= ALLOWED
    assert not {"path", "env", "sources"} & set(recipe)


def test_recipe_within_sandbox_limits(recipe):
    assert 0 < len(recipe["notes"]) <= 10
    for note in recipe["notes"]:
        assert 0 < len(note) <= 300, note
        assert note.isprintable(), note
    assert 0 < len(recipe["check"]) <= 32


def test_notes_give_the_agent_the_command_form(recipe):
    command = f'podman run --rm --network=none -v "$PWD:$PWD" -w "$PWD" localhost/docgen:{VERSION} make <target>'
    assert command in recipe["notes"][0]
    assert any("docgen-pdf" in note for note in recipe["notes"])
    assert any("Nothing can be installed" in note for note in recipe["notes"])


def test_prefixed_id_is_accepted():
    result = docgen_recipe("--image-id", "sha256:" + IMAGE_ID)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["images"][0]["local"] == "sha256:" + IMAGE_ID


@pytest.mark.parametrize("value", ["abc", "sha256:" + "A" * 64, "localhost/docgen:1.0.0", IMAGE_ID[:-1]])
def test_invalid_id_is_refused(value):
    result = docgen_recipe("--image-id", value)
    assert result.returncode != 0
    assert "not a full image ID" in result.stderr
    assert result.stdout == ""


@pytest.mark.skipif(not os.environ.get("HULL_REFERENCE_CHECKOUT"), reason="HULL_REFERENCE_CHECKOUT names no sandbox checkout")
def test_sandbox_validates_the_recipe(recipe):
    sys.path.insert(0, str(Path(os.environ["HULL_REFERENCE_CHECKOUT"]) / "setup"))
    import toolchains

    validated = toolchains.validate_recipe(recipe)
    assert validated["images"] == recipe["images"]
    assert validated["notes"] == recipe["notes"]


def test_installed_command():
    result = subprocess.run(
        ["docgen-recipe", "--image-id", IMAGE_ID], check=False, capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["version"] == VERSION


def test_readme_agent_section_matches_the_notes(recipe):
    readme = (KIT / "README.md").read_text()
    agents = readme[readme.index("## Agents") : readme.index("## Maintainers")]
    command = recipe["notes"][0].split(": ", 1)[1].split(", for example")[0]
    assert command.replace(f"localhost/docgen:{VERSION}", "localhost/docgen:<version>") in agents
    usage = recipe["notes"][2].split(" updates ")[0]
    assert usage.replace("IN.docx", "build/report.docx").replace("OUT.", "out/report.").replace("[", "").replace(
        "]", ""
    ) in agents.replace("\n", " ")
    for field in ("TOC", "PAGEREF", "DOCPROPERTY"):
        assert f"`{field}`" in agents
