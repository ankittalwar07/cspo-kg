#!/usr/bin/env bash
# Download the two public source datasets (MIT license) at the commits used in the paper.
# They are not redistributed in this repository.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

ABCD_COMMIT=6b8700ce67c6b37b062dd7a60abc76d7ef832a97
STAR_COMMIT=3058975092cdd09798e4a3a9e4ae135755824545

git clone -q https://github.com/asappresearch/abcd "$TMP/abcd"
git -C "$TMP/abcd" checkout -q "$ABCD_COMMIT"
mkdir -p "$ROOT/data/abcd"
cp "$TMP"/abcd/data/{abcd_v1.1.json.gz,guidelines.json,kb.json,ontology.json} "$TMP/abcd/LICENSE" "$ROOT/data/abcd/"
echo "$ABCD_COMMIT" > "$ROOT/data/abcd/SOURCE_COMMIT"

git clone -q https://github.com/RasaHQ/STAR "$TMP/star"
git -C "$TMP/star" checkout -q "$STAR_COMMIT"
mkdir -p "$ROOT/data/star"
# Only the task and dialogue JSON files are needed.
(cd "$TMP/star" && find dialogues tasks -name '*.json' | sort > "$TMP/star_files.txt")
tar -C "$TMP/star" -czf "$ROOT/data/star/star_tasks_dialogues.tgz" -T "$TMP/star_files.txt"
cp "$TMP/star/LICENSE.txt" "$ROOT/data/star/"
echo "$STAR_COMMIT" > "$ROOT/data/star/SOURCE_COMMIT"
echo "Data ready in $ROOT/data"
