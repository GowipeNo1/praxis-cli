#!/bin/sh
# Praxis CLI installer.
#   curl -sSL https://storage.googleapis.com/praxis-gw-fbfa3c-downloads/install.sh | sh
#
# Installs the `praxis` command by pip-installing the published wheel. Requires
# Python 3.10+ and pip on PATH. Nothing here runs as root; the wheel goes into the
# user site (or the active virtualenv if one is active).
set -eu

BUCKET_URL="https://storage.googleapis.com/praxis-gw-fbfa3c-downloads"
WHEEL="praxis_cli-0.1.0-py3-none-any.whl"

# Find a Python (3.10+ required by praxis-cli).
PY="$(command -v python3 || command -v python || true)"
if [ -z "$PY" ]; then
  echo "praxis: Python 3.10+ is required but was not found on PATH." >&2
  exit 1
fi

echo "Installing praxis from ${BUCKET_URL}/${WHEEL} ..."
# --upgrade so re-running updates in place; --user unless a venv is active.
if [ -n "${VIRTUAL_ENV:-}" ]; then
  "$PY" -m pip install --upgrade "${BUCKET_URL}/${WHEEL}"
else
  "$PY" -m pip install --user --upgrade "${BUCKET_URL}/${WHEEL}"
fi

echo ""
echo "praxis installed. Verify with:  praxis --help"
echo "If 'praxis' is not found, add your Python user-scripts dir to PATH."
