#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
bad_files=$(git ls-files --cached 2>/dev/null | grep -E '(^|/)\.env($|\.)|\.pem$|\.key$|service-account.*\.json$|application_default_credentials\.json$' | grep -vE '(^|/)\.env\.example$' || true)
if [ -n "$bad_files" ]; then echo "Secret files are tracked:"; echo "$bad_files"; exit 1; fi
echo "Secret check passed"

