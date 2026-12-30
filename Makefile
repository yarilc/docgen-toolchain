# Maintainer targets. Operators run build.sh or build.ps1 directly (README.md).

VERSION := $(shell cat VERSION)
IMAGE := localhost/docgen:$(VERSION)
PODMAN ?= podman
# A hull checkout whose validate_recipe checks the generated recipe (optional).
HULL_REFERENCE_CHECKOUT ?=
# The kit mounted read-only at its own path in a network-less container of the image.
IN_IMAGE = $(PODMAN) run --rm --network=none -e PYTHONDONTWRITEBYTECODE=1 \
	-v "$(CURDIR):$(CURDIR):ro" -w "$(CURDIR)" \
	$(if $(HULL_REFERENCE_CHECKOUT),-v "$(HULL_REFERENCE_CHECKOUT):$(HULL_REFERENCE_CHECKOUT):ro" -e HULL_REFERENCE_CHECKOUT="$(HULL_REFERENCE_CHECKOUT)") \
	$(IMAGE)

.PHONY: image test test-host test-windows lint lock

# Build the image and write its sandbox recipe, as an operator would.
image:
	./build.sh

# Run the in-image test suites offline; tests/host needs Podman and test_reference_copy needs git on the host.
test:
	$(IN_IMAGE) pytest -q -p no:cacheprovider --ignore=tests/host --ignore=tests/test_reference_copy.py tests

# Build checks that need Podman on the host; several minutes (two builds without cache).
test-host:
	python3 -m unittest discover -s tests/host -v

# Logic tests of build.ps1 with a fake podman.exe; needs PowerShell 7 (pwsh) on the host.
test-windows:
	pwsh -NoProfile -File tests/windows/build_ps1_tests.ps1

# Lint the shell scripts on the host and the Python code in the image.
lint:
	shellcheck build.sh tools/*.sh
	$(IN_IMAGE) ruff check --no-cache image tests tools
	$(IN_IMAGE) ruff format --check --no-cache image tests tools

# Regenerate image/requirements.lock from image/requirements.in (needs network).
lock:
	tools/lock.sh
