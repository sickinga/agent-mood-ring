#!/bin/bash
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1 && python3 --version; then
    python3 install.py "$@"
    result=$?
else
    echo "Install Python 3 from https://www.python.org/downloads/macos/ and run this again."
    result=1
fi
read -r -p "Press Return to close."
exit "$result"
