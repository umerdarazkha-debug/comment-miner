#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
F=tests/fixtures
M="python3 scripts/mine.py"
OUT="$(mktemp -d)"
fail=0
eq() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: got '$2' want '$3'"; fail=1; fi; }

$M --input $F/generic.csv --out "$OUT/g" --now 2026-11-26 >/dev/null || { echo "FAIL run"; exit 1; }
J="$OUT/g/clusters.json"
eq stats-input "$(jq .stats.input $J)" 26
eq stats-kept "$(jq .stats.kept $J)" 17
eq stats-excluded "$(jq .stats.excluded $J)" 9
eq reason-emoji "$(jq '.stats.excluded_by_reason["emoji-only"]' $J)" 3
eq reason-duplicate "$(jq '.stats.excluded_by_reason["duplicate"]' $J)" 1
eq reason-spam "$(jq '[.stats.excluded_by_reason | to_entries[] | select(.key|startswith("spam")) | .value] | add' $J)" 5

# cluster sizes and order (count desc, then latest date desc)
eq q-count "$(jq '.question_clusters | length' $J)" 3
eq q1 "$(jq -r '.question_clusters[0] | "\(.id) \(.terms[0]) \(.count)"' $J)" "Q1 microphone 4"
eq q2 "$(jq -r '.question_clusters[1] | "\(.id) \(.terms[0]) \(.count)"' $J)" "Q2 caption 3"
eq q3 "$(jq -r '.question_clusters[2] | "\(.id) \(.terms[0]) \(.count)"' $J)" "Q3 tutorial 3"
eq q1-recent "$(jq '.question_clusters[0].recent_14d' $J)" 3
eq q1-latest "$(jq -r '.question_clusters[0].latest' $J)" 2026-11-24
eq o1 "$(jq -r '.objection_clusters[0] | "\(.id) \(.terms[0]) \(.count)"' $J)" "O1 cost 2"
eq unclustered-q "$(jq .stats.unclustered_questions $J)" 2

# the duplicate must not inflate the microphone cluster; spam and emoji must not appear in any cluster
eq no-spam-in-clusters "$(jq '[.question_clusters[], .objection_clusters[] | .examples[].text | select(test("giveaway|sub4sub|crypto|whatsapp"))] | length' $J)" 0
eq no-emoji-in-clusters "$(jq '[.question_clusters[], .objection_clusters[] | .examples[].text | select(test("🔥|😂"))] | length' $J)" 0
ex=$(cat "$OUT/g/excluded.csv")
grep -qF "spam:self-promo" <<<"$ex" && grep -qF "sub4sub" <<<"$ex" && echo "ok   spam-listed" || { echo "FAIL spam-listed"; fail=1; }
grep -qF "emoji-only" <<<"$ex" && grep -qF "🔥🔥🔥" <<<"$ex" && echo "ok   emoji-listed" || { echo "FAIL emoji-listed"; fail=1; }
eq reason-url "$(jq '.stats.excluded_by_reason["spam:url"]' $J)" 1
eq reason-selfpromo "$(jq '.stats.excluded_by_reason["spam:self-promo"]' $J)" 4
# negative: praise is kept but never clustered as a question
grep -qF "Best channel ever" "$OUT/g/comments-clean.csv" && echo "ok   praise-kept" || { echo "FAIL praise-kept"; fail=1; }
eq praise-not-clustered "$(jq '[.question_clusters[].examples[].text | select(test("Best channel"))] | length' $J)" 0

# other input shapes normalise the same way
$M --input $F/yt_threads.json --out "$OUT/y" --now 2026-11-26 >/dev/null
eq yt-kept "$(jq .stats.kept $OUT/y/clusters.json)" 3
eq yt-excluded "$(jq .stats.excluded $OUT/y/clusters.json)" 2
eq yt-cluster "$(jq -r '.question_clusters[0] | "\(.terms[0]) \(.count)"' $OUT/y/clusters.json)" "microphone 2"
eq yt-video "$(jq -r '.question_clusters[0].videos[0]' $OUT/y/clusters.json)" vid_demo1
eq yt-html-stripped "$(grep -c '<br>' $OUT/y/comments-clean.csv)" 0

$M --input $F/ig_graph.json --out "$OUT/i" --now 2026-11-26 >/dev/null
eq ig-kept "$(jq .stats.kept $OUT/i/clusters.json)" 3
eq ig-cluster "$(jq -r '.question_clusters[0] | "\(.terms[0]) \(.count)"' $OUT/i/clusters.json)" "app caption 2"

$M --input $F/ig_download.json --out "$OUT/d" --now 2026-11-26 >/dev/null
eq igd-kept "$(jq .stats.kept $OUT/d/clusters.json)" 2
eq igd-cluster "$(jq -r '.question_clusters[0] | "\(.terms[0]) \(.count)"' $OUT/d/clusters.json)" "tutorial 2"

# several inputs at once (folder)
$M --input $F --out "$OUT/all" --now 2026-11-26 >/dev/null
eq all-input "$(jq .stats.input $OUT/all/clusters.json)" 42

# copy-paste by many authors, caught only by the cross-author rule
$M --input $F/copypaste.csv --out "$OUT/c" --now 2026-11-26 >/dev/null
eq cp-excluded "$(jq '.stats.excluded_by_reason["spam:copy-paste-many-authors"]' $OUT/c/clusters.json)" 3
eq cp-kept "$(jq .stats.kept $OUT/c/clusters.json)" 1

# negative: no usable file fails
echo "foo,bar" > "$OUT/bad.csv"
$M --input "$OUT/bad.csv" --out "$OUT/b" >/dev/null 2>&1 && { echo "FAIL bad input accepted"; fail=1; } || echo "ok   bad-input-rejected"

[ $fail -eq 0 ] && echo "ALL PASS" || { echo "FAILED"; exit 1; }
