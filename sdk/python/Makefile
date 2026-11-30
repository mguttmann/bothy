# SPDX-License-Identifier: Apache-2.0
#
# Generated core of the Python SDK (component contract "Generated client":
# docs/spec/23-quality.md section 3). The root target `make api-clients` (gate G4,
# docs/spec/06-api.md 15) calls `generate-check`. The generator openapi-python-client is
# pinned in the dev group of pyproject.toml and locked in uv.lock (docs/DECISIONS.md
# M2-23/2). Lint, format, types and tests: root `make lint`, `make fmt-check`,
# `make typecheck` and `make test`.

SHELL := bash
.SHELLFLAGS := -euo pipefail -c
.DEFAULT_GOAL := generate-check
MAKEFLAGS += --no-builtin-rules --no-print-directory

# Overridable, so that the drift test can run on a copy of the spec and of this directory.
SPEC ?= ../../docs/api/openapi.yaml
TOOLS ?= ../../tools
UV ?= uv
OUT := src/bothy_sdk/generated

.PHONY: generate generate-check

generate: ## Regenerate the core in $(OUT) from $(SPEC) (never edit it by hand)
	@# The dash rewrite below may only touch text of the generator's templates: a spec that
	@# carries an en or em dash itself (in an enum value, for example) is refused here.
	@if LC_ALL=C grep -n -e $$'\xe2\x80\x93' -e $$'\xe2\x80\x94' "$(SPEC)" >&2; then \
	  echo "generate: $(SPEC) contains an en or em dash; use a hyphen" >&2; exit 1; fi
	@# The generator reports the responses it cannot type (06 14) on every run; its output is
	@# shown only when it fails. test_g4_every_operation_is_generated catches a skipped operation.
	@# The generator replaces only the files it writes; emptying the directory first makes a
	@# checked-in file it does not produce show up as drift (`removed:`, red team M2-23).
	rm -rf $(OUT)
	@log=$$(mktemp "$${TMPDIR:-/tmp}/bothy-sdk-python-generate.XXXXXX") || exit 1; \
	if ! $(UV) run --project . --locked --quiet openapi-python-client generate --path "$(SPEC)" \
	  --meta none --overwrite --config openapi-python-client.yaml --output-path $(OUT) >"$$log" 2>&1; then \
	  cat "$$log" >&2; rm -f "$$log"; exit 1; fi; \
	rm -f "$$log"
	@# The templates of the pinned generator write em dashes, which the text-rules hook rejects;
	@# a deterministic rewrite to a hyphen is the last step (docs/DECISIONS.md M2-23/5). The
	@# check above keeps it to template text.
	find $(OUT) -name '*.py' -exec perl -CSD -pi -e 's/[\x{2013}\x{2014}]/-/g' {} +
	@# The templates put the UUID of `idempotency_key` into the header as it is, which httpx
	@# refuses (header values are text); a deterministic rewrite sends its text form.
	find $(OUT) -name '*.py' -exec perl -pi -e 's/^(\s*headers\["Idempotency-Key"\] = )idempotency_key$$/$${1}str(idempotency_key)/' {} +

generate-check: ## G4: a fresh generation equals the checked-in core, which compiles and type checks
	@# The check never writes the working tree (an abort, or a test running at the same time,
	@# would meet a half-written core): it copies the checked-in core into a temporary git
	@# directory in the same layout, generates there and lets codegen_check.py compare. Only
	@# `generate` replaces $(OUT).
	@tmp=$$(mktemp -d "$${TMPDIR:-/tmp}/bothy-sdk-python-check.XXXXXX") || exit 1; \
	trap 'rm -rf "$$tmp"' EXIT; \
	env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE git init -q "$$tmp"; \
	mkdir -p "$$tmp/$(OUT)"; \
	tar -C $(OUT) --exclude=__pycache__ -cf - . | tar -C "$$tmp/$(OUT)" -xf -; \
	if ! $(UV) run --project "$(TOOLS)" --locked --quiet python "$(TOOLS)/ci/codegen_check.py" \
	  --dir "$$tmp" -- $(MAKE) -C "$(CURDIR)" generate OUT="$$tmp/$(OUT)"; then \
	  echo "generate-check: run \`make -C sdk/python generate\` and commit the result" >&2; exit 1; fi
	$(UV) run --project . --locked --quiet python -m compileall -q src/bothy_sdk
	$(UV) run --project . --locked --quiet mypy
