#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
#
# Setup script of the cloud environment (docs/spec/28-cloud-agents.md 18.2). Paste the whole file
# into the field "Setup script". It runs once as root before the client starts, does not see the
# environment variables and needs no secret.
#
# It also denies the provider's server that starts and messages sessions for the whole machine. That
# is an extra and nothing counts on it: for an account whose organization sets its own managed
# settings the client ignores this file. The rule that counts is the one in the launch folder.
set -eu

# Older versions take no settings from the environment, which is how the token is passed.
version="$(git --version | sed -E 's/^git version ([0-9]+)\.([0-9]+).*/\1 \2/')"
read -r major minor <<< "$version"
if [ "$major" -lt 2 ] || { [ "$major" -eq 2 ] && [ "$minor" -lt 31 ]; }; then
  echo "The order needs git 2.31 or later, found: $(git --version)" >&2
  exit 1
fi
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || {
  echo "The order needs Python 3.11 or later." >&2
  exit 1
}

folder="${BOTHY_SETUP_ROOT:-}/etc/claude-code/managed-settings.d"
mkdir -p "$folder"
cat > "$folder/50-bothy.json" <<'JSON'
{
  "permissions": {
    "deny": ["mcp__claude-code-remote", "mcp__claude-code-remote__*"]
  }
}
JSON
chmod 644 "$folder/50-bothy.json"
echo "bothy: the environment is ready"
