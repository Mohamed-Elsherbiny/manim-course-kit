#!/bin/sh
# Start Studio from a trusted source checkout on macOS.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
    echo "Install uv from https://docs.astral.sh/uv/ and reopen Course Studio."
    read -r answer
    exit 1
fi
echo "Preparing Course Studio. The first launch downloads Python dependencies."
uv run --locked --no-dev --extra factory --extra classroom course-kit studio --edit || {
    echo "Studio could not start. Check the message above. Press Return to close."
    read -r answer
    exit 1
}
