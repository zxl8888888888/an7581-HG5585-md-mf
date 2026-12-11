#!/usr/bin/env bash
set -euo pipefail

: "${GITHUB_REPOSITORY:?缺少 GITHUB_REPOSITORY}"

cache_list="$(gh api "repos/$GITHUB_REPOSITORY/actions/caches" --paginate \
  --jq '.actions_caches[] | select(.key | startswith("ccache-firmware-")) | [.key, .id, .created_at] | @tsv')"

[ -n "$cache_list" ] || exit 0

while IFS= read -r cache_id; do
  gh api -X DELETE "repos/$GITHUB_REPOSITORY/actions/caches/$cache_id" >/dev/null
done < <(
  printf '%s\n' "$cache_list" |
    awk -F '\t' '{
      model = $1
      sub(/^ccache-firmware-/, "", model)
      sub(/-[^-]+-[^-]+$/, "", model)
      print model "\t" $3 "\t" $2
    }' |
    sort -t $'\t' -k1,1 -k2,2r |
    awk -F '\t' 'seen[$1]++ { print $3 }'
)
