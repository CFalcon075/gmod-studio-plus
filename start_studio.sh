#!/bin/sh
# Starts GMod Studio Plus on Linux. The first start sets up its own Python packages in .venv.
cd "$(dirname "$0")" || exit 1

stop() {
    echo "$1"
    exit 1
}

[ -f requirements.txt ] || stop "The other files of the program are missing here. Please unpack the whole ZIP file first."
if [ ! -x .venv/bin/python ]; then
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || stop "The program needs Python 3.12 or newer."
    echo "First start: downloading the Python packages, about 226 MB, into this folder."
    # An unfinished folder is removed, so that the next start tries again.
    python3 -m venv .venv || { rm -rf .venv; stop "Python could not make the folder .venv. On Ubuntu and Debian install the package python3-venv first."; }
    .venv/bin/python -m pip install --require-hashes -r requirements.txt || { rm -rf .venv; stop "The packages could not be downloaded. Check the internet connection and start again."; }
fi
exec .venv/bin/python studio_window.py "$@"
