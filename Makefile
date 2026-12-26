# Use a locally unpacked Chez if present, otherwise the system install.
LOCAL := .tools/chez/usr
BOOT := $(firstword $(wildcard $(LOCAL)/lib/csv*/*/scheme.boot))
SCHEME ?= $(if $(BOOT),$(LOCAL)/bin/chezscheme -b "$(CURDIR)/$(BOOT)",chezscheme)

# The small Scheme experiment has no dependency on a Rattle checkout.
.PHONY: mini-antt mini-cross mini-bench mini-rattle mini-time-nf mini-results
.PHONY: mini-suite mini-public mini-proofs mini-corpus-bench mini-verify
.PHONY: mini-persistent mini-clients mini-client-bench mini-unseen mini-unseen-bench
MINI_ANTT_ROOT ?= $(abspath ../rattle/antt)
MINI_PY = PATH="$(MINI_ANTT_ROOT)/target/release:$$PATH" MINI_ANTT_ROOT="$(MINI_ANTT_ROOT)" SCHEME='$(SCHEME)' python3 -B
MINI_NF_TIMER ?= $(abspath out/mini-antt/timed-antt/target/release/antt)
mini-antt:
	@mkdir -p out/mini-antt
	@$(SCHEME) --script mini-antt/test.ss
	@$(SCHEME) --script mini-antt/replay.ss
	@$(SCHEME) --script mini-antt/lists.ss

mini-suite: mini-antt
	@set -e; for suite in corpus demand fusion open modules proofs; do \
		$(SCHEME) --script mini-antt/$$suite/test.ss; \
	done

mini-public: mini-suite
	@$(SCHEME) --script mini-antt/corpus/emit.ss

mini-proofs: mini-public
	@$(SCHEME) --script mini-antt/fusion/emit.ss
	@PATH="$(MINI_ANTT_ROOT)/target/release:$$PATH" python3 -B mini-antt/cross.py --corpus
	@PATH="$(MINI_ANTT_ROOT)/target/release:$$PATH" MINI_ANTT_ROOT="$(MINI_ANTT_ROOT)" python3 -B mini-antt/proofs/check.py

mini-persistent:
	@$(MINI_PY) mini-antt/modules/store_test.py
	@$(MINI_PY) mini-antt/modules/persistent_test.py

mini-clients: mini-suite
	@$(MINI_PY) mini-antt/clients/laws.py
	@$(MINI_PY) mini-antt/clients/test.py

mini-client-bench: mini-suite
	@$(MINI_PY) mini-antt/clients/bench.py

mini-unseen mini-unseen-bench:
	@mkdir -p out/mini-antt
	@sha256sum -c mini-antt/unseen/SHA256SUMS
	@$(SCHEME) --script mini-antt/unseen/run.ss $(if $(filter mini-unseen-bench,$@),--bench)
	@$(SCHEME) --script mini-antt/unseen/emit.ss
	@$(MINI_PY) mini-antt/unseen/proof.py
	@if [ "$@" = mini-unseen-bench ]; then python3 -B mini-antt/unseen/report.py out/mini-antt; fi

mini-verify: mini-cross mini-proofs mini-persistent mini-clients mini-unseen mini-rattle mini-results
	@set -e; for artifact in answers.tsv compiler.scm generator.scm terms.antt checked.antt \
		corpus.antt list-checks.antt value-le.tsv compiled.rt unseen.antt unseen-answers.tsv; do \
		cmp mini-antt/results/$$artifact out/mini-antt/$$artifact; \
	done
	@echo "PASS regenerated programs, equations and example outputs match the archive"

mini-corpus-bench: mini-public
	@$(SCHEME) --script mini-antt/corpus/bench.ss
	@python3 -B mini-antt/corpus/report.py out/mini-antt

mini-cross: mini-antt
	@PATH="$(MINI_ANTT_ROOT)/target/release:$$PATH" python3 -B mini-antt/cross.py

mini-bench: mini-antt
	@$(SCHEME) --script mini-antt/bench.ss

mini-rattle: mini-antt
	@$(SCHEME) --script mini-antt/rattle.ss
	@python3 -B mini-antt/verify.py

mini-time-nf: mini-antt
	@test -x "$(MINI_NF_TIMER)" || python3 -B mini-antt/time_nf.py "$(MINI_ANTT_ROOT)" out/mini-antt/timed-antt
	@PATH="$(MINI_ANTT_ROOT)/target/release:$$PATH" python3 -B mini-antt/cross.py --timer "$(MINI_NF_TIMER)"

mini-results:
	@python3 -B mini-antt/results.py
	@python3 -B mini-antt/corpus/report.py mini-antt/results
	@python3 -B mini-antt/unseen/report.py mini-antt/results
	@python3 -B mini-antt/clients/bench.py --report mini-antt/results/client-bench.json

.PHONY: demo test repl asm
demo:
	@mkdir -p out
	@$(SCHEME) --script demo.ss
	@$(SCHEME) --script replay.ss

test: demo worlds optimize upgrade pairs domains recursive structural collections challenges arena-test stress extra-test reflect research-test direct-test branches-test sudoku-test self-optimize runtime-test regex-test meta-test transfer-test demand-test derived-test dominance-test windows-test lifetime-test refinement-test mini-antt
	@$(SCHEME) --script test.ss
	@$(SCHEME) --script test-worlds.ss
	@$(SCHEME) --script test-optimize.ss
	@$(SCHEME) --script test-domains.ss
	@$(SCHEME) --script test-recursive.ss
	@$(SCHEME) --script test-structural.ss
	@$(SCHEME) --script test-suffix.ss
	@$(SCHEME) --script test-challenges.ss

repl:
	@$(SCHEME) -q lab.ss

asm: demo
	@$(SCHEME) --script word.ss > out/word.c
	@$(CC) -std=c99 -O2 -S out/word.c -o out/word.s
	@cat out/word.s

.PHONY: worlds explore
worlds:
	@mkdir -p out
	@$(SCHEME) --script save.ss
	@$(SCHEME) --script boot.ss
	@$(SCHEME) --script worlds.ss

explore:
	@$(SCHEME) -q experiments.ss

.PHONY: optimize
optimize:
	@mkdir -p out
	@$(SCHEME) --script optimize.ss
	@$(SCHEME) --script replay-search.ss

.PHONY: upgrade
upgrade:
	@$(SCHEME) --script upgrade.ss

.PHONY: pairs
pairs:
	@mkdir -p out
	@$(SCHEME) --script pair-demo.ss
	@$(SCHEME) --script replay-pairs.ss

.PHONY: domains
domains:
	@mkdir -p out
	@$(SCHEME) --script domain-demo.ss
	@$(SCHEME) --script replay-domains.ss

.PHONY: recursive
recursive:
	@mkdir -p out
	@$(SCHEME) --script recursive-demo.ss
	@$(SCHEME) --script replay-recursive.ss

.PHONY: structural
structural:
	@mkdir -p out
	@$(SCHEME) --script structural-demo.ss
	@$(SCHEME) --script replay-structural.ss

.PHONY: challenges
challenges:
	@mkdir -p out
	@$(SCHEME) --script challenges.ss

.PHONY: collections
collections:
	@mkdir -p out
	@$(SCHEME) --script test-collections.ss
	@$(SCHEME) --script replay-collections.ss

.PHONY: arena
arena:
	@mkdir -p out
	@$(SCHEME) --script challenges/arena.ss

.PHONY: arena-test
arena-test: override export CHALLENGE =
arena-test: arena
	@$(SCHEME) --script test-arena.ss

.PHONY: arena-first
arena-first:
	@sh challenges/history/pinned.sh arena-first

.PHONY: stress
stress:
	@$(SCHEME) --script challenges/stress.ss

.PHONY: reflect
reflect:
	@$(SCHEME) --script reflect.ss

.PHONY: extra extra-test
extra:
	@mkdir -p out
	@SCHEME_CORPUS=extra $(SCHEME) --script challenges/arena.ss
extra-test: override export CHALLENGE =
extra-test: extra
	@$(SCHEME) --script test-extra.ss

.PHONY: report
report:
	@mkdir -p out
	@$(SCHEME) --script challenges/report.ss

.PHONY: research research-test research-repl
research:
	@mkdir -p out
	@$(SCHEME) --script research.ss
	@$(SCHEME) --script replay-research.ss

research-test: research
	@$(SCHEME) --script test-research.ss

research-repl:
	@$(SCHEME) -q research-lab.ss

.PHONY: direct direct-compare direct-test
direct:
	@mkdir -p out
	@$(SCHEME) --script direct.ss
	@$(SCHEME) --script replay-direct.ss

direct-compare:
	@mkdir -p out
	@$(SCHEME) --script direct.ss --compare
	@$(SCHEME) --script replay-direct.ss

direct-test: direct
	@$(SCHEME) --script test-direct.ss

.PHONY: branches branches-test
branches:
	@mkdir -p out
	@$(SCHEME) --script branches.ss
	@$(SCHEME) --script replay-branches.ss
	@$(SCHEME) --script test-branch-native.ss

branches-test: branches
	@$(SCHEME) --script test-branches.ss

.PHONY: sudoku sudoku-x sudoku-bench sudoku-test
sudoku:
	@$(SCHEME) --script sudoku.ss

sudoku-x:
	@$(SCHEME) --script sudoku.ss --diagonal

sudoku-bench:
	@mkdir -p out
	@$(SCHEME) --script sudoku-bench.ss

sudoku-test: sudoku-bench
	@$(SCHEME) --script test-sudoku.ss
	@$(SCHEME) --script replay-sudoku.ss

.PHONY: self-optimize
self-optimize:
	@mkdir -p out
	@$(SCHEME) --script self-optimize.ss > out/self-optimize.txt
	@cat out/self-optimize.txt

.PHONY: runtime runtime-test runtime-repl
runtime:
	@$(SCHEME) --script runtime.ss

runtime-test:
	@mkdir -p out
	@$(SCHEME) --script test-runtime.ss
	@$(SCHEME) --script replay-runtime.ss

runtime-repl:
	@$(SCHEME) -q runtime-lab.ss

.PHONY: regex regex-test regex-repl
regex:
	@mkdir -p out
	@$(SCHEME) --script regex.ss
	@$(SCHEME) --script replay-regex.ss

regex-test: regex
	@$(SCHEME) --script test-regex.ss

regex-repl:
	@$(SCHEME) -q regex-lab.ss

.PHONY: paper-check
paper-check: test report arena-first direct-compare
	@cmp paper/self-optimize.txt out/self-optimize.txt
	@echo "The self-application experiment matches the paper transcript."

.PHONY: meta meta-repl meta-test
meta:
	@mkdir -p out
	@$(SCHEME) --script meta.ss
	@$(SCHEME) --script replay-meta.ss

meta-repl:
	@$(SCHEME) -q meta-lab.ss

meta-test: meta
	@$(SCHEME) --script test-meta.ss

.PHONY: transfer transfer-train transfer-test transfer-fresh
transfer:
	@sh challenges/history/pinned.sh transfer

transfer-fresh:
	@python3 challenges/transfer/experiment.py fresh '$(SCHEME)'

transfer-train:
	@python3 challenges/transfer/generate.py out/transfer
	@$(SCHEME) --script challenges/transfer/score.ss train out/transfer

transfer-test:
	@python3 challenges/transfer/generate.py out/transfer
	@$(SCHEME) --script test-transfer.ss

.PHONY: demand-test
demand-test:
	@$(SCHEME) --script test-demand.ss

.PHONY: tiers tiers-test
tiers: export TIER := $(TIER)
tiers: export COHORT := $(COHORT)
tiers: export CHALLENGE := $(CHALLENGE)
tiers:
	@mkdir -p out/tiers
	@$(SCHEME) --script challenges/tiers/run.ss

tiers-test:
	@$(MAKE) -s -f challenges/tiers/Makefile tiers TIER= COHORT= CHALLENGE=
	@$(SCHEME) --script challenges/tiers/test.ss
	@cmp challenges/tiers/baseline.scm out/tiers/results.scm
	@cmp challenges/tiers/SCORES.md out/tiers/SCORES.md
	@cmp reports/tiers/REPORT.md out/tiers/REPORT.md
	@echo "All 220 rows and the tier report reproduced."

.PHONY: derived-test
derived-test:
	@$(SCHEME) --script test-derived.ss

.PHONY: dominance dominance-test reports
dominance:
	@mkdir -p out/dominance
	@$(SCHEME) --script dominance/sources.ss
	@$(SCHEME) --script dominance/search.ss
	@$(SCHEME) --script dominance/report.ss
	@echo "Read out/dominance/REPORT.md and out/dominance/plans.scm"

dominance-test: dominance
	@cmp reports/dominance/plans.scm out/dominance/plans.scm
	@cmp reports/dominance/REPORT.md out/dominance/REPORT.md
	@echo "Isolated plans and measurements reproduced."

.PHONY: windows windows-test
windows:
	@mkdir -p out/windows
	@$(SCHEME) --script dominance/sources.ss out/windows/sources.scm
	@$(SCHEME) --script windows/search.ss
	@$(SCHEME) --script windows/report.ss
	@$(SCHEME) --script windows/integrated.ss
	@echo "Read out/windows/REPORT.md and out/windows/plans.scm"

windows-test: windows
	@cmp reports/windows/plans.scm out/windows/plans.scm
	@cmp reports/windows/REPORT.md out/windows/REPORT.md
	@echo "Window plans, controls and measurements reproduced."

.PHONY: lifetime lifetime-test
lifetime:
	@mkdir -p out/lifetime
	@$(SCHEME) --script dominance/sources.ss out/lifetime/sources.scm
	@$(SCHEME) --script lifetime/search.ss
	@$(SCHEME) --script lifetime/report.ss
	@echo "Read out/lifetime/REPORT.md, out/lifetime/plans.scm and out/lifetime/results.scm"

lifetime-test: lifetime
	@cmp reports/lifetime/plans.scm out/lifetime/plans.scm
	@cmp reports/lifetime/results.scm out/lifetime/results.scm
	@cmp reports/lifetime/REPORT.md out/lifetime/REPORT.md
	@echo "Lifetime plans, controls and measurements reproduced."

.PHONY: refinement refinement-test
refinement:
	@mkdir -p out/refinement
	@sha256sum --check --quiet refinement/frozen.sha256
	@$(SCHEME) --script refinement/export.ss
	@$(SCHEME) --script refinement/search.ss
	@$(SCHEME) --script refinement/report.ss
	@echo "Read out/refinement/REPORT.md, out/refinement/verified.scm and out/refinement/self.scm"

refinement-test: refinement
	@cmp reports/refinement/verified.scm out/refinement/verified.scm
	@cmp reports/refinement/self.scm out/refinement/self.scm
	@cmp reports/refinement/REPORT.md out/refinement/REPORT.md
	@echo "Counterexamples, self-compiled search and all comparisons reproduced."

reports:
	@$(MAKE) -s tiers TIER= COHORT= CHALLENGE=
	@$(MAKE) -s dominance
	@$(MAKE) -s windows
	@$(MAKE) -s lifetime
	@$(MAKE) -s refinement
	@echo "Read out/tiers/REPORT.md, out/tiers/SCORES.md, out/dominance/REPORT.md, out/windows/REPORT.md, out/lifetime/REPORT.md and out/refinement/REPORT.md"

.PHONY: dp dp-export
dp:
	@$(MAKE) -C mir dp

dp-export:
	@mkdir -p out/dp
	@$(SCHEME) --script mir/dp/export.ss > out/dp/tasks.jsonl

.PHONY: dp-file dp-test
dp-file: export DP_SOURCE := $(DP_SOURCE)
dp-file:
	@mkdir -p out/dp
	@$(SCHEME) --script mir/dp/export.ss --file > out/dp/custom.json
	@$(MAKE) -C mir dp-custom

dp-test:
	@$(MAKE) -C mir dp-test
