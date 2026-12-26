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
UV_CACHE_DIR ?=
UV_CACHE = $(if $(UV_CACHE_DIR),$(UV_CACHE_DIR),$$($(UV) cache dir))
DOWNLOAD := curl --fail --silent --show-error --location --proto '=https' --retry 4 --retry-max-time 120 --max-time 90
TEST_WORKERS ?= 0
TEST_SELECTION ?= tests
TEST_BASETEMP ?= .tool-cache/tests
TEST_SHARDS := 6
SHARD ?=
SHARD_PLAN := .tool-cache/shard-plan
SHARD_TIMINGS := .tool-cache/shard-timings/timings.json
SHARD_REPORTS := .tool-cache/shard-reports
SHARD_COVERAGE := .tool-cache/shard-coverage
LOCAL_SOURCE_ARTEFACTS ?= .
LOCAL_SOURCE_INPUTS ?= .tool-cache/environment-inputs
LOCAL_SOURCE_OWNER ?= $(ENVIRONMENT_OWNER_SOURCE)

export SPIKE_LOG_TEST_ARTEFACTS := $(abspath $(LOCAL_SOURCE_ARTEFACTS))
export SPIKE_LOG_TEST_LOCAL_INPUTS := $(abspath $(LOCAL_SOURCE_INPUTS))
export SPIKE_LOG_TEST_OWNER_SOURCE := $(abspath $(LOCAL_SOURCE_OWNER))

include .make/quality.mk
include .make/environment.mk
include .make/fixtures.mk
