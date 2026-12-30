#!/bin/sh
# Download the migration code and the installation from the same Eva main revision.
set -eu
umask 077

usage() {
    cat <<'EOF'
Usage: sh migrate-from-hermes.sh [--dry-run | --yes] [options]

Install Eva over a clean Hermes Git checkout, retaining its data and a rollback copy.
Without --yes, the migration prompts after showing the plan.

  --hermes-home PATH     Existing data root (default $HERMES_HOME or ~/.hermes)
  --old-install PATH     Existing checkout (default DATA_ROOT/hermes-agent)
  --backup-dir PATH      Dedicated directory for private migration backups
  --no-start-services    Leave the old services stopped after installation
  --skip-browser         Skip the Chromium install
  --skip-computer-use    Skip computer-use tools
  --include-desktop      Also build the native desktop app
  --verbose              Show installation stages
EOF
}

fail() { printf '%s\n' "$*" >&2; exit 1; }
# Keep advanced local-source, force and process-kill overrides out of this entry point.
value=no
for arg do
    if [ "$value" = yes ]; then
        case "$arg" in ''|-*) fail "Expected a path, got '$arg'." ;; esac
        value=no
        continue
    fi
    case "$arg" in
        --help|-h) usage; exit 0 ;;
        --hermes-home|--old-install|--backup-dir) value=yes ;;
        --dry-run|--yes|--no-start-services|--include-desktop|--skip-browser|--skip-computer-use|--verbose) ;;
        *) usage >&2; fail "Unknown option '$arg'." ;;
    esac
done
[ "$value" = no ] || fail "Missing path."
for tool in git bash curl; do
    command -v "$tool" >/dev/null || fail "Install $tool before migrating."
done
python=
for candidate in python3.14 python3 python3.13 python3.12 python3.11; do
    if "$candidate" -IS -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
        python=$candidate
        break
    fi
done
[ -n "$python" ] || fail "Install Python 3.11 or newer first. BSD needs Python 3.14 for Eva."

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES
unset GIT_COMMON_DIR GIT_PREFIX GIT_SUPER_PREFIX GIT_NAMESPACE
repo=https://github.com/AkitaLabsInc/eva.git
tmp=$(mktemp -d "${TMPDIR:-/tmp}/eva-migrate.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
# Resolve in the same clean directory used by clone, outside any existing project.
[ "$(git -C "$tmp" ls-remote --get-url "$repo")" = "$repo" ] ||
    fail "Git must resolve Eva to $repo. Check Git's URL rewrite rules."
git -C "$tmp" clone --depth 1 --single-branch --branch main "$repo" source
"$python" -ISBu "$tmp/source/scripts/replace-hermes-with-eva.py" --source "$tmp/source" --branch main "$@"
