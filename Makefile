# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

PYTHON := .venv/bin/python
BASE_PYTHON ?= python
ENVIRONMENT_DIR ?= .venv
ENVIRONMENT_INPUTS ?= .tool-cache/environment-inputs
ENVIRONMENT_OWNER_SOURCE ?=
ENVIRONMENT_INPUT_BYTES ?= 201326592
UV := .tool-cache/bootstrap-uv/uv
UV_WHEEL := uv-0.14.0-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl
UV_SHA256 := e930174cfb1365088be3adfe0c11fc34bf7416696210a38d696fc028c9b0d001
UNPACK_UV := -B -I -c 'import pathlib,shutil,sys,zipfile; destination=pathlib.Path(sys.argv[2]); archive=zipfile.ZipFile(sys.argv[1]); names=[n for n in archive.namelist() if n.endswith("/scripts/uv")]; assert len(names)==1; source=archive.open(names[0]); target=destination.open("xb"); shutil.copyfileobj(source,target); target.close(); source.close(); archive.close(); destination.chmod(0o755)'
UV_CACHE_DIR ?=
UV_CACHE = $(if $(UV_CACHE_DIR),$(UV_CACHE_DIR),$$($(UV) cache dir))
DOWNLOAD := curl --fail --silent --show-error --location --proto '=https' --retry 4 --retry-connrefused --retry-max-time 120 --max-time 90
TEST_WORKERS ?= 0
TEST_SELECTION ?= tests
TEST_BASETEMP ?= .tool-cache/tests
TEST_SHARDS := 6
SHARD ?=
SHARD_PLAN := .tool-cache/shard-plan
SHARD_TIMINGS := .tool-cache/shard-timings/timings.json
SHARD_REPORTS := .tool-cache/shard-reports
SHARD_COVERAGE := .tool-cache/shard-coverage
INTERPRETER ?=
INTERPRETER_ENVIRONMENT ?= .tool-cache/interpreter-environment
INTERPRETER_INPUTS ?= .tool-cache/interpreter-inputs
INTERPRETER_SELECTION ?= tests/domain
FUZZ_ENGINE := .tool-cache/atheris/atheris-3.1.0
FUZZ_TARGETS ?= container-schema dvs-columns header-digest index-digest logical-records manifest-binding selection slice-plan wire
FUZZ_SECONDS ?= 60
FUZZ_OPTIONS ?=
LOCAL_SOURCE_ARTEFACTS ?= .
LOCAL_SOURCE_INPUTS ?= .tool-cache/environment-inputs
LOCAL_SOURCE_OWNER ?= $(ENVIRONMENT_OWNER_SOURCE)

export SPIKE_LOG_TEST_ARTEFACTS := $(abspath $(LOCAL_SOURCE_ARTEFACTS))
export SPIKE_LOG_TEST_LOCAL_INPUTS := $(abspath $(LOCAL_SOURCE_INPUTS))
export SPIKE_LOG_TEST_OWNER_SOURCE := $(abspath $(LOCAL_SOURCE_OWNER))

include .make/quality.mk
include .make/environment.mk
include .make/fixtures.mk
