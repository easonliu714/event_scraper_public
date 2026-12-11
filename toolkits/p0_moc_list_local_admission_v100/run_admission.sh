#!/usr/bin/env bash
# Offline MOC LIST admission only. Never acquires a grant, Claim or source GET.
set -euo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
sha256sum -c SHA256SUMS.txt >&2
if [[ $# != 5 ]]; then
  echo 'Usage: bash run_admission.sh CHECKOUT ROOT TERMS_FILE TERMS_SHA256 RUN_ID' >&2
  exit 2
fi
checkout=$1; root=$2; terms=$3; terms_sha=$4; run_id=$5
head=e994acbe60acfa7aa544e1d3f7f0b0f5023e98af
source_blob=b78c8d1bbafc57ef4f37f2db1d3f0393b67637af
test_blob=fb6a08c4269c3d9654b3313a1d7f5100133b598b
source=scripts/p30_offline_source_adapters.py
test=tests/p30/test_p30_offline_source_adapters.py
[[ $checkout == /* && $root == /* && $terms == /* ]] || { echo ABSOLUTE_PATH_REQUIRED >&2; exit 2; }
[[ $terms_sha =~ ^[0-9a-f]{64}$ && $terms_sha != $(printf '%064d' 0) ]] || { echo TERMS_PIN_REQUIRED >&2; exit 2; }
[[ $run_id =~ ^moc-list-[A-Za-z0-9_.:-]+$ ]] || { echo MOC_RUN_ID_REQUIRED >&2; exit 2; }
# Strip inherited Git and Python injection variables; do not invoke a fetch or package installer.
clean_git() { env -i PATH="$PATH" HOME="$HOME" GIT_OPTIONAL_LOCKS=0 GIT_TERMINAL_PROMPT=0 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null git -C "$checkout" "$@"; }
[[ $(clean_git rev-parse --show-toplevel) == "$checkout" && $(clean_git rev-parse HEAD) == "$head" ]] || { echo CHECKOUT_HEAD_HOLD >&2; exit 3; }
for path in "$source" "$test"; do
  pin=$source_blob; [[ $path == "$test" ]] && pin=$test_blob
  [[ -f $checkout/$path && ! -L $checkout/$path ]] || { echo CHECKOUT_MEMBER_HOLD >&2; exit 3; }
  [[ $(clean_git rev-parse "HEAD:$path") == "$pin" && $(clean_git hash-object --no-filters "$checkout/$path") == "$pin" ]] || { echo CHECKOUT_BLOB_HOLD >&2; exit 3; }
done
python -I -B -c 'import bs4' || { echo BEAUTIFULSOUP_REQUIRED >&2; exit 3; }
# The pinned CLI independently rechecks checkout, root, terms and inactive grants.
# Stdout is evidence only. Caller must store it outside ROOT, without overwriting evidence.
exec python -I -B "$checkout/$source" --moc-local-admission-root "$root" \
  --admission-checkout "$checkout" --admission-head "$head" \
  --admission-source-blob "$source_blob" --admission-test-blob "$test_blob" \
  --admission-run-id "$run_id" --admission-executor-id owner-termux \
  --moc-terms-file "$terms" --moc-terms-sha "$terms_sha"
