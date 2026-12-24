#!/bin/sh
# Starts GMod Studio Plus on Linux. The first start sets up its own Python packages in .venv.
# .venv/installed.txt is the list of packages that are in there. A new version of the program can need others.
cd "$(dirname "$0")" || exit 1
fresh=

stop() {
    echo "$1"
    exit 1
}

[ -f requirements.txt ] || stop "The other files of the program are missing here. Please unpack the whole ZIP file first."
if [ ! -x .venv/bin/python ]; then
    fresh=1
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || stop "The program needs Python 3.12 or newer."
    echo "First start: downloading the Python packages, about 231 MB, into this folder."
    # An unfinished folder is removed, so that the next start tries again.
    python3 -m venv .venv || { rm -rf .venv; stop "Python could not make the folder .venv. On Ubuntu and Debian install the package python3-venv first."; }
fi
if ! cmp -s requirements.txt .venv/installed.txt; then
    echo "Getting the Python packages ready."
    .venv/bin/python -m pip --version >/dev/null 2>&1 || .venv/bin/python -m ensurepip >/dev/null
    .venv/bin/python -m pip install --require-hashes -r requirements.txt || {
        [ -n "$fresh" ] && rm -rf .venv
        stop "The packages could not be downloaded. Check the internet connection and start again. If that does not help, delete the folder .venv here."
    }
    cp requirements.txt .venv/installed.txt
fi
exec .venv/bin/python studio_window.py "$@"
