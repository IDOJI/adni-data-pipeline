#!/bin/bash
# Launch the installed viewer from Finder or any working directory.
set -eu
cd "$(dirname "$0")/../.."
python="$PWD/.venv/bin/python"
if ! test -x "$python" || ! "$python" -c 'import streamlit, rich' 2>/dev/null; then
    printf '%s\n' 'Install the Step 0 environment and optional Step 3 interface first.' \
        'From RS-fMRI+T1, run .venv/bin/python -m pip install -r support/gui/requirements.txt' \
        'For uv environments, run uv pip install --python .venv/bin/python -r support/gui/requirements.txt' >&2
    exit 1
fi
exec "$python" -m streamlit run "$PWD/support/gui/00_31_pipeline_manager.py" \
    --server.address=127.0.0.1 --browser.serverAddress=127.0.0.1 \
    --server.headless="${STREAMLIT_SERVER_HEADLESS:-false}" --server.showEmailPrompt=false \
    --browser.gatherUsageStats=false --server.fileWatcherType=none \
    --server.enableXsrfProtection=true --server.enableCORS=true --server.enableStaticServing=false \
    --client.toolbarMode=minimal --theme.base=light --theme.primaryColor='#066860' \
    --theme.backgroundColor='#F5F7F9' --theme.secondaryBackgroundColor='#FFFFFF' \
    --theme.textColor='#172A39'
