# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SPIKE-LOG — source and configuration provenance

.PHONY: prepare-test-fixtures prepare-test-wheels prepare-interpreter-fixture prepare-major-interpreter-fixture prepare-test-inputs
.PHONY: prepare-provenance-identity-fixture prepare-released-source prepare-fuzz-engine

# The newest release. A test compares the public names with it. Both lines move after each release.
RELEASED_VERSION := 0.1.1
RELEASED_COMMIT := 25d2d7f09134bde3c0cbab3f5264d645284d584b

prepare-test-fixtures:
	test ! -L .tool-cache
	test ! -L .tool-cache/native-fixtures
	test ! -L .tool-cache/native-fixtures/strace-6.8-0ubuntu2
	test ! -L .tool-cache/native-fixtures/strace-6.8-0ubuntu2/strace_6.8-0ubuntu2_amd64.deb
	test ! -L .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted
	test ! -L .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted/usr
	test ! -L .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted/usr/bin
	test ! -L .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted/usr/bin/strace
	test ! -L .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted/usr/share
	test ! -L .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted/usr/share/doc
	test ! -L .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted/usr/share/doc/strace
	test ! -L .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted/usr/share/doc/strace/copyright
	mkdir -p .tool-cache/native-fixtures/strace-6.8-0ubuntu2
	if test ! -e .tool-cache/native-fixtures/strace-6.8-0ubuntu2/strace_6.8-0ubuntu2_amd64.deb; then $(DOWNLOAD) --max-filesize 584172 --output .tool-cache/native-fixtures/strace-6.8-0ubuntu2/strace_6.8-0ubuntu2_amd64.deb https://archive.ubuntu.com/ubuntu/pool/main/s/strace/strace_6.8-0ubuntu2_amd64.deb; fi
	printf '%s  %s\n' d588810ae26b06fee6678dc81e5b54f6efcde8e718e4589adb4d11d254b9820b .tool-cache/native-fixtures/strace-6.8-0ubuntu2/strace_6.8-0ubuntu2_amd64.deb | sha256sum --check --status
	if test ! -e .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted; then dpkg-deb --extract .tool-cache/native-fixtures/strace-6.8-0ubuntu2/strace_6.8-0ubuntu2_amd64.deb .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted; fi
	printf '%s  %s\n' 28f957c227012de0b18d1bd7fff2d396cb693ea60ed8013be68de071e84b5001 .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted/usr/bin/strace | sha256sum --check --status
	printf '%s  %s\n' 40e4ca01654c733c06fabee65168da4c177117b1bd084f3a752bc8a989736e04 .tool-cache/native-fixtures/strace-6.8-0ubuntu2/extracted/usr/share/doc/strace/copyright | sha256sum --check --status

prepare-test-wheels:
	test ! -L .tool-cache
	test ! -L .tool-cache/wheelhouse
	test ! -L .tool-cache/wheelhouse/packaging-26.4-py3-none-any.whl
	test ! -L .tool-cache/wheelhouse/coverage-7.18.1-cp313-cp313-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl
	test ! -L .tool-cache/wheelhouse/pyyaml-6.0.5-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl
	mkdir -p .tool-cache/wheelhouse
	if test ! -e .tool-cache/wheelhouse/packaging-26.4-py3-none-any.whl; then $(DOWNLOAD) --max-filesize 140049 --output .tool-cache/wheelhouse/packaging-26.4-py3-none-any.whl https://files.pythonhosted.org/packages/ba/7b/5504f91c9c2733f693d7759e50ede5d27119d4da7e5836c46d3b5ff81d56/packaging-26.4-py3-none-any.whl; fi
	printf '%s  %s\n' 81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2 .tool-cache/wheelhouse/packaging-26.4-py3-none-any.whl | sha256sum --check --status
	if test ! -e .tool-cache/wheelhouse/coverage-7.18.1-cp313-cp313-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl; then $(DOWNLOAD) --max-filesize 265689 --output .tool-cache/wheelhouse/coverage-7.18.1-cp313-cp313-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl https://files.pythonhosted.org/packages/2b/9e/3a9ca115461fdad123d1a0673eb79b2dd50dcd6503938fe71bcd9e483184/coverage-7.18.1-cp313-cp313-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl; fi
	printf '%s  %s\n' bc797797d9b49b89fe0bfa9dc6bf4b4cfdcb4744c65745d8dfdd3a22c139c367 .tool-cache/wheelhouse/coverage-7.18.1-cp313-cp313-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl | sha256sum --check --status
	if test ! -e .tool-cache/wheelhouse/pyyaml-6.0.5-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl; then $(DOWNLOAD) --max-filesize 839453 --output .tool-cache/wheelhouse/pyyaml-6.0.5-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl https://files.pythonhosted.org/packages/6d/02/123fb71a562339d0d384f474ebd0020cf4abb4520716ba5e68b52aa69a43/pyyaml-6.0.5-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl; fi
	printf '%s  %s\n' 7ff4001d34d9ff63ad938638843db68848258d6c7f5d3590b2fd95ace847002e .tool-cache/wheelhouse/pyyaml-6.0.5-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl | sha256sum --check --status

# A hosted checkout holds one commit. Git compares the received objects with the commit's digest.
prepare-released-source:
	git cat-file -e "$(RELEASED_COMMIT)^{commit}" 2>/dev/null || git fetch --no-tags --depth 1 https://github.com/anulum/spike-log "$(RELEASED_COMMIT)"
	git cat-file -e "$(RELEASED_COMMIT):src/spike_log/__init__.py"

# The wheel also holds libraries for native code, which stay in it.
prepare-fuzz-engine:
	test ! -L .tool-cache
	test ! -L .tool-cache/atheris
	test ! -L .tool-cache/atheris/atheris-3.1.0-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl
	test ! -L $(FUZZ_ENGINE)
	mkdir -p .tool-cache/atheris
	if test ! -e .tool-cache/atheris/atheris-3.1.0-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl; then $(DOWNLOAD) --max-filesize 36800563 --output .tool-cache/atheris/atheris-3.1.0-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl https://files.pythonhosted.org/packages/4e/18/e19718c384fd7d801d0da7485407daef9af6194b6d8c8818175bec5efec6/atheris-3.1.0-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl; fi
	printf '%s  %s\n' f8a9f51ce8369026e8eb7b7174835e8c4c85a1a6db5d9add36c15100779d2a39 .tool-cache/atheris/atheris-3.1.0-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl | sha256sum --check --status
	if test ! -e $(FUZZ_ENGINE); then $(PYTHON) -I -c 'import sys,zipfile; archive=zipfile.ZipFile(sys.argv[1]); archive.extractall(sys.argv[2],[name for name in archive.namelist() if name.startswith("atheris")]); archive.close()' .tool-cache/atheris/atheris-3.1.0-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl $(FUZZ_ENGINE); fi
	printf '%s  %s\n' 3565df58b2efbd60a45df66c5b8974e11da017b3c217cd5d7b0a7d582770a0b1 $(FUZZ_ENGINE)/atheris/native.cpython-313-x86_64-linux-gnu.so | sha256sum --check --status
	printf '%s  %s\n' 61706332c67ed91d85989c16149ff8a3e678c8f3ce7bad8e3766db42eb656235 $(FUZZ_ENGINE)/atheris/core_with_libfuzzer.cpython-313-x86_64-linux-gnu.so | sha256sum --check --status

prepare-provenance-identity-fixture:
	test ! -L .tool-cache
	test ! -L .tool-cache/wheelhouse
	test ! -L .tool-cache/wheelhouse/packageurl_python-0.17.5-py3-none-any.whl
	mkdir -p .tool-cache/wheelhouse
	if test ! -e .tool-cache/wheelhouse/packageurl_python-0.17.5-py3-none-any.whl; then $(DOWNLOAD) --max-filesize 30544 --output .tool-cache/wheelhouse/packageurl_python-0.17.5-py3-none-any.whl https://files.pythonhosted.org/packages/be/78/9dbb7d2ef240d20caf6f79c0f66866737c9d0959601fd783ff635d1d019d/packageurl_python-0.17.5-py3-none-any.whl; fi
	printf '%s  %s\n' f0e55452ab37b5c192c443de1458e3f3b4d8ac27f747df6e8c48adeab081d321 .tool-cache/wheelhouse/packageurl_python-0.17.5-py3-none-any.whl | sha256sum --check --status

prepare-interpreter-fixture:
	test ! -L .tool-cache
	test ! -L .tool-cache/native-fixtures
	test ! -L .tool-cache/native-fixtures/cpython-3.13.15
	test ! -L .tool-cache/native-fixtures/cpython-3.13.15/cpython-3.13.15+20260929-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz
	test ! -L .tool-cache/native-fixtures/cpython-3.13.15/extracted
	test ! -L .tool-cache/native-fixtures/cpython-3.13.15/extracted/python
	test ! -L .tool-cache/native-fixtures/cpython-3.13.15/extracted/python/bin
	test ! -L .tool-cache/native-fixtures/cpython-3.13.15/extracted/python/bin/python3.13
	test ! -L .tool-cache/native-fixtures/cpython-3.13.15/guard-environment-uv
	test ! -L .tool-cache/native-fixtures/cpython-3.13.15/guard-environment-uv/bin
	test ! -L .tool-cache/native-fixtures/cpython-3.13.15/guard-environment-uv/bin/python || test "$$(readlink -f .tool-cache/native-fixtures/cpython-3.13.15/guard-environment-uv/bin/python)" = "$$(readlink -f .tool-cache/native-fixtures/cpython-3.13.15/extracted/python/bin/python3.13)"
	test ! -L .tool-cache/native-fixtures/cpython-3.13.15/installer-cache
	$(MAKE) --no-print-directory prepare-uv
	$(MAKE) prepare-test-wheels
	mkdir -p .tool-cache/native-fixtures/cpython-3.13.15
	if test ! -e .tool-cache/native-fixtures/cpython-3.13.15/cpython-3.13.15+20260929-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz; then $(DOWNLOAD) --max-filesize 35004265 --output .tool-cache/native-fixtures/cpython-3.13.15/cpython-3.13.15+20260929-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz https://github.com/astral-sh/python-build-standalone/releases/download/20260929/cpython-3.13.15%2B20260929-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz; fi
	printf '%s  %s\n' c552deaf9ed0e678dee4ccc760d6dcd7cab33f1bd43e8037123b4a4db8508e14 .tool-cache/native-fixtures/cpython-3.13.15/cpython-3.13.15+20260929-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz | sha256sum --check --status
	if test ! -e .tool-cache/native-fixtures/cpython-3.13.15/extracted; then $(PYTHON) -I -c 'import pathlib,tarfile; root=pathlib.Path(".tool-cache/native-fixtures/cpython-3.13.15"); target=root/"extracted"; target.mkdir(); archive=tarfile.open(root/"cpython-3.13.15+20260929-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"); archive.extractall(target,filter="data"); archive.close()'; fi
	printf '%s  %s\n' bb4d05c1f88e8568985e8704afe1822e82700a54bad9317c05c8eb96d3186701 .tool-cache/native-fixtures/cpython-3.13.15/extracted/python/bin/python3.13 | sha256sum --check --status
	printf '%s  %s\n' 81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2 .tool-cache/wheelhouse/packaging-26.4-py3-none-any.whl | sha256sum --check --status
	printf '%s  %s\n' bc797797d9b49b89fe0bfa9dc6bf4b4cfdcb4744c65745d8dfdd3a22c139c367 .tool-cache/wheelhouse/coverage-7.18.1-cp313-cp313-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl | sha256sum --check --status
	if test ! -e .tool-cache/native-fixtures/cpython-3.13.15/guard-environment-uv; then $(UV) --no-config venv --python .tool-cache/native-fixtures/cpython-3.13.15/extracted/python/bin/python3.13 --no-python-downloads --link-mode hardlink .tool-cache/native-fixtures/cpython-3.13.15/guard-environment-uv && $(UV) --no-config pip install --python .tool-cache/native-fixtures/cpython-3.13.15/guard-environment-uv/bin/python --no-index --no-deps --link-mode hardlink --cache-dir "$(UV_CACHE)" .tool-cache/wheelhouse/packaging-26.4-py3-none-any.whl .tool-cache/wheelhouse/coverage-7.18.1-cp313-cp313-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl; fi
	printf '%s  %s\n' bb4d05c1f88e8568985e8704afe1822e82700a54bad9317c05c8eb96d3186701 .tool-cache/native-fixtures/cpython-3.13.15/guard-environment-uv/bin/python | sha256sum --check --status
	.tool-cache/native-fixtures/cpython-3.13.15/guard-environment-uv/bin/python -I -c 'import hashlib,importlib.metadata,json,platform; expected={"packaging":("26.4","f2fe7a3440ed0e67f703ec9cf0275c9f9b27be0eae3844258606caa7b0c56d62"),"coverage":("7.18.1","bd6c50e7099a64c0dae6544d623f9614e7cdb3a192bff649bdf7f25542c550f6")}; observed=list(importlib.metadata.distributions()); actual={d.metadata["Name"]:(d.version,hashlib.sha256(d.read_text("METADATA").encode()).hexdigest()) for d in observed}; assert platform.python_version()=="3.13.15" and actual==expected and len(observed)==2; print(json.dumps({"actual_python":platform.python_version(),"qualified_fixture_producers":actual},sort_keys=True))'

prepare-major-interpreter-fixture:
	test ! -L .tool-cache
	test ! -L .tool-cache/native-fixtures
	test ! -L .tool-cache/native-fixtures/cpython-3.14.7
	test ! -L .tool-cache/native-fixtures/cpython-3.14.7/cpython-3.14.7+20260901-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz
	test ! -L .tool-cache/native-fixtures/cpython-3.14.7/extracted
	test ! -L .tool-cache/native-fixtures/cpython-3.14.7/extracted/python
	test ! -L .tool-cache/native-fixtures/cpython-3.14.7/extracted/python/bin
	test ! -L .tool-cache/native-fixtures/cpython-3.14.7/extracted/python/bin/python3.14
	test ! -L .tool-cache/native-fixtures/cpython-3.14.7/guard-environment-uv
	test ! -L .tool-cache/native-fixtures/cpython-3.14.7/guard-environment-uv/bin
	test ! -L .tool-cache/native-fixtures/cpython-3.14.7/guard-environment-uv/bin/python || test "$$(readlink -f .tool-cache/native-fixtures/cpython-3.14.7/guard-environment-uv/bin/python)" = "$$(readlink -f .tool-cache/native-fixtures/cpython-3.14.7/extracted/python/bin/python3.14)"
	test ! -L .tool-cache/native-fixtures/cpython-3.14.7/installer-cache
	test ! -L .tool-cache/wheelhouse
	test ! -L .tool-cache/wheelhouse/coverage-7.18.1-cp314-cp314-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl
	$(MAKE) --no-print-directory prepare-uv
	$(MAKE) prepare-test-wheels
	if test ! -e .tool-cache/wheelhouse/coverage-7.18.1-cp314-cp314-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl; then $(DOWNLOAD) --max-filesize 266651 --output .tool-cache/wheelhouse/coverage-7.18.1-cp314-cp314-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl https://files.pythonhosted.org/packages/c9/e6/f12b59d8abef97a75b9c142a2f0ec1d76965e84a98ff74cb9eff6f1e2315/coverage-7.18.1-cp314-cp314-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl; fi
	mkdir -p .tool-cache/native-fixtures/cpython-3.14.7
	if test ! -e .tool-cache/native-fixtures/cpython-3.14.7/cpython-3.14.7+20260901-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz; then $(DOWNLOAD) --max-filesize 35945651 --output .tool-cache/native-fixtures/cpython-3.14.7/cpython-3.14.7+20260901-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz https://github.com/astral-sh/python-build-standalone/releases/download/20260901/cpython-3.14.7%2B20260901-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz; fi
	printf '%s  %s\n' 3959f92825141e04adf44982d3a83ee57af0877e893b0796e04c1468749d9b04 .tool-cache/native-fixtures/cpython-3.14.7/cpython-3.14.7+20260901-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz | sha256sum --check --status
	if test ! -e .tool-cache/native-fixtures/cpython-3.14.7/extracted; then $(PYTHON) -I -c 'import pathlib,tarfile; root=pathlib.Path(".tool-cache/native-fixtures/cpython-3.14.7"); target=root/"extracted"; target.mkdir(); archive=tarfile.open(root/"cpython-3.14.7+20260901-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"); archive.extractall(target,filter="data"); archive.close()'; fi
	printf '%s  %s\n' 241bf774a81580bb760adf960b48df7e6b23b1de026c9c912d4ca6be1a08241e .tool-cache/native-fixtures/cpython-3.14.7/extracted/python/bin/python3.14 | sha256sum --check --status
	printf '%s  %s\n' 81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2 .tool-cache/wheelhouse/packaging-26.4-py3-none-any.whl | sha256sum --check --status
	printf '%s  %s\n' 163e0836e1f2539060f78aea4053597990cefb2a86ce98eb800704de3f7be80a .tool-cache/wheelhouse/coverage-7.18.1-cp314-cp314-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl | sha256sum --check --status
	if test ! -e .tool-cache/native-fixtures/cpython-3.14.7/guard-environment-uv; then $(UV) --no-config venv --python .tool-cache/native-fixtures/cpython-3.14.7/extracted/python/bin/python3.14 --no-python-downloads --link-mode hardlink .tool-cache/native-fixtures/cpython-3.14.7/guard-environment-uv && $(UV) --no-config pip install --python .tool-cache/native-fixtures/cpython-3.14.7/guard-environment-uv/bin/python --no-index --no-deps --link-mode hardlink --cache-dir "$(UV_CACHE)" .tool-cache/wheelhouse/packaging-26.4-py3-none-any.whl .tool-cache/wheelhouse/coverage-7.18.1-cp314-cp314-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl; fi
	printf '%s  %s\n' 241bf774a81580bb760adf960b48df7e6b23b1de026c9c912d4ca6be1a08241e .tool-cache/native-fixtures/cpython-3.14.7/guard-environment-uv/bin/python | sha256sum --check --status
	.tool-cache/native-fixtures/cpython-3.14.7/guard-environment-uv/bin/python -I -c 'import hashlib,importlib.metadata,json,platform; expected={"packaging":("26.4","f2fe7a3440ed0e67f703ec9cf0275c9f9b27be0eae3844258606caa7b0c56d62"),"coverage":("7.18.1","bd6c50e7099a64c0dae6544d623f9614e7cdb3a192bff649bdf7f25542c550f6")}; observed=list(importlib.metadata.distributions()); actual={d.metadata["Name"]:(d.version,hashlib.sha256(d.read_text("METADATA").encode()).hexdigest()) for d in observed}; assert platform.python_version()=="3.14.7" and actual==expected and len(observed)==2; print(json.dumps({"actual_python":platform.python_version(),"qualified_fixture_producers":actual},sort_keys=True))'

prepare-test-inputs:
	$(MAKE) prepare-provenance-inputs
	$(MAKE) prepare-provenance-identity-fixture
	$(MAKE) prepare-native
	$(MAKE) prepare-codeql
	$(MAKE) prepare-test-fixtures
	$(MAKE) prepare-released-source
	$(MAKE) prepare-fuzz-engine
	$(MAKE) prepare-interpreter-fixture
	$(MAKE) prepare-major-interpreter-fixture
	$(MAKE) produce-audit
