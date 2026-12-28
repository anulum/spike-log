# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

.PHONY: quality structure import-layers declared-dependencies documented-signatures dead-code text test test-plan test-shard test-coverage interpreter-tests docs inventory-generate inventory preflight source-analysis static-security dependency-security lock-advisories secret-scan code-rules link-check fuzz workflow-security sbom supply-chain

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

# The option pythonpath leaves src out, so the tests import the installed package. The comparison
# of the public names reads source text alone and stays with the other tests.
interpreter-tests:
	test -n "$(INTERPRETER)"
	"$(INTERPRETER_ENVIRONMENT)/bin/python" -B -I -c 'import subprocess,sys; asked=subprocess.run([sys.argv[1],"-B","-I","-c","import sys; print(sys.version)"],capture_output=True,check=True,text=True).stdout.strip(); assert asked==sys.version, (asked,sys.version)' "$(INTERPRETER)"
	nice -n 19 "$(INTERPRETER_ENVIRONMENT)/bin/python" -m pytest -n $(TEST_WORKERS) --dist=worksteal --basetemp=.tool-cache/tests-interpreter -o pythonpath=tools --ignore=tests/domain/test_public_api_changes.py $(INTERPRETER_SELECTION)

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

lock-advisories:
	test ! -L .tool-cache
	test ! -L .tool-cache/osv
	mkdir -p .tool-cache/osv
	if test ! -e .tool-cache/osv/osv-scanner-2.8.1; then $(DOWNLOAD) --max-time 180 --max-filesize 62931104 --output .tool-cache/osv/osv-scanner-2.8.1 https://github.com/google/osv-scanner/releases/download/v2.8.1/osv-scanner_linux_amd64; fi
	printf '%s  %s\n' 57f5f728d1d2e5fe74c38e9e900d3ce707316b206360cfc3a798eb997d183b1f .tool-cache/osv/osv-scanner-2.8.1 | sha256sum --check --status
	chmod u+x .tool-cache/osv/osv-scanner-2.8.1
	printf 'urllib3==1.26.4\n' > .tool-cache/osv/known-fault.txt
	.tool-cache/osv/osv-scanner-2.8.1 scan source --config=/dev/null --no-resolve --all-vulns --lockfile requirements.txt:.tool-cache/osv/known-fault.txt > .tool-cache/osv/known-fault.log 2>&1; test $$? -eq 1
	grep -q GHSA- .tool-cache/osv/known-fault.log
	.tool-cache/osv/osv-scanner-2.8.1 scan source --config=/dev/null --no-resolve --all-vulns --lockfile requirements.txt:requirements-dev.txt --lockfile requirements.txt:requirements-runtime.txt --lockfile requirements.txt:requirements-interpreters.txt

secret-scan:
	test ! -e .gitleaksignore
	test ! -L .gitleaksignore
	.tool-cache/native/gitleaks/gitleaks dir --redact --no-banner --log-level error --ignore-gitleaks-allow --gitleaks-ignore-path /dev/null --config gitleaks.toml .

code-rules:
	test ! -L .tool-cache
	bash tools/semgrep_check.sh

link-check:
	test ! -L .tool-cache
	test ! -L .tool-cache/lychee
	mkdir -p .tool-cache/lychee
	if test ! -e .tool-cache/lychee/lychee-0.24.2.tar.gz; then $(DOWNLOAD) --max-filesize 7626970 --output .tool-cache/lychee/lychee-0.24.2.tar.gz https://github.com/lycheeverse/lychee/releases/download/lychee-v0.24.2/lychee-x86_64-unknown-linux-gnu.tar.gz; fi
	printf '%s  %s\n' 1f4e0ef7f6554a6ed33dd7ac144fb2e1bbed98598e7af973042fc5cd43951c9a .tool-cache/lychee/lychee-0.24.2.tar.gz | sha256sum --check --status
	tar --extract --gzip --file .tool-cache/lychee/lychee-0.24.2.tar.gz --directory .tool-cache/lychee --strip-components=1 lychee-x86_64-unknown-linux-gnu/lychee
	printf '%s  %s\n' 87e6e75195df5753f08c53b5c0a13694b8328edd8df009914ae9e29b5000162d .tool-cache/lychee/lychee | sha256sum --check --status
	.tool-cache/lychee/lychee --config lychee.toml --no-progress -- $$(git ls-files '*.md')

fuzz: prepare-fuzz-engine
	test ! -L .tool-cache/fuzz
	set -e; for target in $(FUZZ_TARGETS); do printf 'fuzz target %s\n' "$$target"; PYTHONPATH=src:tools:$(FUZZ_ENGINE) $(PYTHON) -m tests.fuzz.engine "$$target" .tool-cache/fuzz -max_total_time=$(FUZZ_SECONDS) -timeout=60 -rss_limit_mb=1024 $(FUZZ_OPTIONS); done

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
