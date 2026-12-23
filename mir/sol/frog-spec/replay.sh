#!/usr/bin/env bash
# Run from the Mixie root.
set -euo pipefail

project="$PWD/mir/sol/frog-spec"
tools="$PWD/../rattle/antt/target/release"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export ANTT_CACHE_DIR="$work/cache"
TIMEFORMAT='elapsed %3R s'

time "$tools/antt" check -j 3 "$project/src"

claims=(
    Energy.scheme-gap Energy.witness Energy.lower-bound Energy.optimal
    Checks.sample-energy Checks.sample-cost Checks.tied-routes
    Checks.wrong-sample Checks.wrong-recurrence-refuted
)
shows=()
for claim in "${claims[@]}"; do
    shows+=(--show "FrogSpec.$claim")
done
time "$tools/antt-core" --kernel both --allow-native-ext nat,char,string -j 3 \
    "${shows[@]}" "$ANTT_CACHE_DIR" > "$work/core.log"
awk -v expected="${#claims[@]}" '
    /^kernel: |^checked: |^passed$/ { print }
    /^-- it rests on / {
        split(previous, name, "\"")
        print name[2], $0
        count++
        if ($0 !~ /; axioms: none$/) bad++
    }
    { previous = $0 }
    END { if (count != expected || bad) exit 1 }
' "$work/core.log"

# Ask AnTT to certify the expected sample result for the mutant.
python3 - "$project" "$work/negative" <<'PY'
import json
from pathlib import Path
from shutil import copytree
import sys

project, negative = map(Path, sys.argv[1:])
copytree(project / "src", negative / "src")
config = json.loads((project / "antt-project.json").read_text())
config["mounts"] = {name: str(project / path) for name, path in config["mounts"].items()}
(negative / "antt-project.json").write_text(json.dumps(config))
with (negative / "src/Checks.antt").open("a") as source:
    source.write("""
pub wrong-sample-is-30 : wrong-energy sample ≡ 30
wrong-sample-is-30 = refl
""")
PY
if time "$tools/antt" check -j 3 "$work/negative/src/Checks.antt" > "$work/negative.log" 2>&1; then
    echo "The mutant was accepted" >&2
    exit 1
else
    status=$?
    cat "$work/negative.log"
    test "$status" -eq 1
    grep -Fq 'TypeMismatch: in `wrong-sample-is-30`' "$work/negative.log"
    grep -Fq ', 1 rejected, 0 with holes;' "$work/negative.log"
fi

chez=(chezscheme)
for boot in "$PWD"/.tools/chez/usr/lib/csv*/*/scheme.boot; do
    if [[ -f "$boot" ]]; then
        chez=("$PWD/.tools/chez/usr/bin/chezscheme" -b "$boot")
        break
    fi
done
time scheme_results=$("${chez[@]}" --script mir/ten/reference.ss \
    '((frog-energy "challenges/arena/decisions.scm" #f))' <<'SCHEME'
(frog-energy)
(frog-energy 7)
(frog-energy 10 30 40 20)
(frog-energy 7 7 7)
SCHEME
)
test "$scheme_results" = $'0\n0\n30\n0'
printf 'Original Scheme results (empty, singleton, sample, tie):\n%s\n' "$scheme_results"
