# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

.PHONY: quality structure import-layers declared-dependencies documented-signatures dead-code text test test-plan test-shard test-coverage docs inventory-generate inventory preflight source-analysis static-security dependency-security secret-scan workflow-security sbom supply-chain

quality:
	$(PYTHON) -m ruff check --no-respect-gitignore src tools tests
	$(PYTHON) -m ruff format --check --no-respect-gitignore src tools tests
	$(PYTHON) -m mypy src tools tests
	$(PYTHON) -m ruff check --select D --no-respect-gitignore src tools tests
	$(MAKE) --no-print-directory structure
	$(MAKE) --no-print-directory text

structure: import-layers declared-dependencies documented-signatures

import-layers:
	PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -c 'from importlinter.cli import lint_imports_command as check; check()' --no-cache --no-logo

declared-dependencies:
	$(PYTHON) -m deptry --no-ansi src

documented-signatures:
	$(PYTHON) -c 'from pydoclint.main import main; main()' --quiet src tools tests

dead-code:
	$(PYTHON) -m vulture src tools || test $$? -eq 3

text: export PRE_COMMIT_HOME ?= $(CURDIR)/.tool-cache/pre-commit
text:
	test ! -L .tool-cache
	$(PYTHON) -m pre_commit run --all-files typos
	$(PYTHON) -m pre_commit run --all-files markdown
	$(PYTHON) -m pre_commit run --all-files yaml
	$(PYTHON) -m pre_commit run --all-files toml

test:
	nice -n 19 $(PYTHON) -m pytest -n $(TEST_WORKERS) --dist=worksteal --basetemp=$(TEST_BASETEMP) --cov=spike_log --cov=tools --cov=tests --cov-branch --cov-fail-under=100 --cov-report=term-missing $(TEST_SELECTION)

test-plan:
	$(PYTHON) tools/ci_test_shards.py plan --count $(TEST_SHARDS) --timings $(SHARD_TIMINGS) --output $(SHARD_PLAN)
	$(PYTHON) tools/ci_test_shards.py verify-matrix --workflow .github/workflows/pre-commit.yml --job test-shard --count $(TEST_SHARDS)

test-shard:
	test -n "$(SHARD)"
	$(PYTHON) tools/ci_test_shards.py verify --plan $(SHARD_PLAN) --count $(TEST_SHARDS)
	mkdir -p $(SHARD_COVERAGE) $(SHARD_REPORTS)
	COVERAGE_FILE=$(CURDIR)/$(SHARD_COVERAGE)/data.shard-$(SHARD) SPIKE_LOG_SHARD_REPORT=$(CURDIR)/$(SHARD_REPORTS)/shard-$(SHARD).json nice -n 19 $(PYTHON) -m pytest -p ci_shard_timings -n $(TEST_WORKERS) --dist=worksteal --basetemp=$(TEST_BASETEMP) --cov=spike_log --cov=tools --cov=tests --cov-branch --cov-report= --cov-fail-under=0 $$(cat $(SHARD_PLAN)/shard-$(SHARD).txt)

test-coverage:
	$(PYTHON) tools/ci_test_shards.py record --plan $(SHARD_PLAN) --reports $(SHARD_REPORTS) --count $(TEST_SHARDS) --previous $(SHARD_PLAN)/timings-used.json --output $(SHARD_TIMINGS)
	COVERAGE_FILE=$(CURDIR)/.tool-cache/coverage/data $(PYTHON) -m coverage combine --keep $(SHARD_COVERAGE)
	COVERAGE_FILE=$(CURDIR)/.tool-cache/coverage/data $(PYTHON) -m coverage report --fail-under=100

docs:
	$(PYTHON) tools/check_documentation.py --root . --json

inventory-generate:
	$(PYTHON) tools/check_repository_inventory.py --root . --mode generate --output capability-inventory.json --json

inventory:
	$(PYTHON) tools/check_repository_inventory.py --root . --mode verify --json

preflight:
	$(PYTHON) tools/preflight.py --root . --profile local-scaffold --json

source-analysis:
	test ! -L .tool-cache
	test ! -L .tool-cache/bandit.json
	$(PYTHON) -I -m bandit --ini /dev/null --ignore-nosec --severity-level all --confidence-level all -r src tools -f json -o .tool-cache/bandit.json

static-security: source-analysis

dependency-security:
	$(PYTHON) tools/check_dependency_alignment.py --root . --json

secret-scan:
	test ! -e .gitleaksignore
	test ! -L .gitleaksignore
	.tool-cache/native/gitleaks/gitleaks dir --redact --no-banner --log-level error --ignore-gitleaks-allow --gitleaks-ignore-path /dev/null --config gitleaks.toml .

workflow-security:
	$(PYTHON) -I -c 'import sys;sys.path.insert(0,"tools");from local_scaffold.actionlint_view import main;sys.exit(main())'
	.venv/bin/zizmor --no-config --no-ignores --strict-collection --persona auditor --offline .github/workflows/*.yml

sbom:
	test ! -L .tool-cache
	test ! -L .tool-cache/sbom.json
	.venv/bin/cyclonedx-py environment --output-reproducible --output-format JSON --output-file .tool-cache/sbom.json $(PYTHON)

supply-chain:
	$(PYTHON) tools/check_source_provenance.py --root . --json
	$(PYTHON) tools/check_workflow_policy.py --root . --json
	$(PYTHON) tools/check_dependency_alignment.py --root . --json

PROVENANCE_INPUTS ?= .tool-cache/provenance-inputs
PROVENANCE_OUTPUT ?= .tool-cache/dependency-provenance.prospective.json
PROVENANCE_REFERENCE ?= dependency-provenance.json
PROVENANCE_ARTIFACTS ?=
PROVENANCE_OWNER_SOURCE ?=
PROVENANCE_SOURCE_ROOTS = $(if $(strip $(PROVENANCE_ARTIFACTS)),--artefacts "$(PROVENANCE_ARTIFACTS)") $(if $(strip $(PROVENANCE_OWNER_SOURCE)),--owner-source "$(PROVENANCE_OWNER_SOURCE)")
PROVENANCE_CAPTURE_SECONDS ?=

.PHONY: provenance-generate provenance-verify

provenance-generate:
	$(PYTHON) tools/reproduce_dependency_provenance.py --root . --inputs "$(PROVENANCE_INPUTS)" $(PROVENANCE_SOURCE_ROOTS) --mode generate --output "$(PROVENANCE_OUTPUT)" --json

provenance-verify:
	$(PYTHON) tools/reproduce_dependency_provenance.py --root . --inputs "$(PROVENANCE_INPUTS)" $(PROVENANCE_SOURCE_ROOTS) --reference "$(PROVENANCE_REFERENCE)" --json

.PHONY: prepare-provenance-inputs

prepare-provenance-inputs:
	$(PYTHON) tools/reproduce_dependency_provenance.py --root . --inputs "$(PROVENANCE_INPUTS)" $(PROVENANCE_SOURCE_ROOTS) --mode capture $(if $(strip $(PROVENANCE_CAPTURE_SECONDS)),--capture-seconds "$(PROVENANCE_CAPTURE_SECONDS)") --json
