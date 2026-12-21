# Justfile for python-qrcode
# Modern development commands using uv

# Default recipe - show available commands
default:
	@just --list

# Run tests
# Usage:
#   just test                                  -> run all test matrices + coverage
#   just test quick                            -> quick test with current Python (no coverage)
#   just test [3.11|3.12|...]                  -> run specific python version (all variants)
#   just test [3.11|...] [pil|png|none]        -> run specific python and variant
test *ARGS='':
	#!/usr/bin/env bash
	set -euo pipefail

	ARGS=( {{ ARGS }} )

	if [ ${#ARGS[@]} -eq 0 ]; then
		# No args: run all
		echo "Running all test environments..."
		just _test-matrix
		just _coverage-report
	elif [ ${#ARGS[@]} -eq 1 ]; then
		ARG="${ARGS[0]}"
		if [ "$ARG" = "quick" ]; then
			 uv run --quiet --group dev pytest -q
		elif [[ "$ARG" =~ ^3\.[0-9]+$ ]]; then
			 # Run all variants for this python version
			 just _test-env "$ARG" pil
			 just _test-env "$ARG" png
			 just _test-env "$ARG" none
		else
			 echo "Unknown argument: $ARG"
			 exit 1
		fi
	elif [ ${#ARGS[@]} -eq 2 ]; then
		just _test-env "${ARGS[0]}" "${ARGS[1]}"
	else
		echo "Usage: just test [quick | PYTHON_VER | PYTHON_VER VARIANT]"
		exit 1
	fi

# Run all test environments (internal)
_test-matrix:
	#!/usr/bin/env bash
	set -e
	echo "Cleaning old coverage files..."
	rm -rf .coverage* htmlcov
	for py in 3.11 3.12 3.13 3.14 3.15; do
		just _test-env $py pil
		just _test-env $py png
		just _test-env $py none
	done

# Run a specific test environment (internal)
_test-env PYTHON VARIANT:
	#!/usr/bin/env bash
	set -euo pipefail

	# Isolated, so the only image library installed is the variant's own.
	RUN=(uv run --quiet --isolated --python {{ PYTHON }} --no-default-groups --group test)
	case "{{ VARIANT }}" in
		pil|png) RUN+=(--extra "{{ VARIANT }}") ;;
		none) ;;
		*) echo "Unknown variant: {{ VARIANT }}"; exit 1 ;;
	esac

	printf "Testing: Python %-5s - %-5s " "{{ PYTHON }}" "{{ VARIANT }}"
	case "{{ PYTHON }}" in
		# Coverage is several times slower here; newer versions measure it.
		3.10|3.11) "${RUN[@]}" pytest -q ;;
		*) COVERAGE_CORE=sysmon "${RUN[@]}" coverage run -m pytest -q ;;
	esac
	echo "✓"

# Generate coverage report (internal)
_coverage-report:
	@uv run --quiet --group dev coverage combine --quiet .coverage* 2>/dev/null || true
	@echo ""
	@echo "Test coverage:"
	@uv run --quiet --group dev coverage report -m
	@uv run --quiet --group dev coverage html
	@echo "Coverage report saved to htmlcov/index.html"

# Run all checks (format, lint, tests)
check:
	@echo "Running all checks..."
	@echo "→ Formatting..."
	@uv run --quiet ruff format --check qrcode
	@echo "→ Linting..."
	@uv run --quiet ruff check qrcode
	@echo "→ Testing..."
	@just test

# Regenerate the qr(1) man page from the qr script's options
man:
	uv run --quiet python doc/make_manpage.py

# Serve documentation locally with live reload
docs:
	uv run --group docs zensical serve

# Build documentation in strict mode
docs-build:
	uv run --group docs zensical build --clean --strict

# Time making QR Codes and drawing them with each image factory
bench:
	uv run --quiet python -m benchmarks.speed

# Compare pure PNG encoding time, output size and peak memory across compression levels
bench-png:
	uv run --quiet python -m benchmarks.pure_png
