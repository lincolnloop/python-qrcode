# Contributing

This project uses [uv](https://github.com/astral-sh/uv) for dependency management and [just](https://github.com/casey/just) as a command runner.

## Setup

1. Install [`uv`](https://docs.astral.sh/uv/getting-started/installation/).
2. Install [`just`](https://github.com/casey/just#installation).

## Running tests

```bash
# Full test matrix (all supported Python versions and image variants) + coverage
just test

# Quick test run on your current environment (fastest, no coverage)
just test quick

# Specific Python version (all variants: pil, png, none)
just test 3.12

# Specific Python version and variant
just test 3.12 pil
```

Each variant runs in an isolated environment (`pil` installs Pillow; `png` and `none` run without Pillow since the `png` extra installs no dependencies). Coverage is measured on Python 3.12 and later.

## Linting & formatting

Run formatting, linting, and the full test suite together:

```bash
just check
```

Or invoke `ruff` directly:

```bash
uv run ruff check qrcode
uv run ruff format --check qrcode
```

## Documentation

Documentation is built with [Zensical](https://zensical.org/) from `docs/` and `zensical.toml`:

```bash
# Preview locally with live reload
just docs

# Strict production build
just docs-build
```

## Releasing

Releases are managed with `zest.releaser` (included in the `dev` dependency group):

```bash
uv run fullrelease
```

Follow the interactive prompts, pressing Enter at the question about checking out the tag: zest.releaser is set not to upload. Pushing the `v*` tag runs `.github/workflows/release.yml`, which tests, builds and publishes to PyPI by trusted publishing, after approval in the `pypi` environment. The prerelease hook automatically updates the version and date in `doc/qr.1`. Run `just man` after changing the `qr` options; it keeps the version and date.
