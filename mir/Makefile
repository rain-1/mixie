RATTLE := $(abspath ../../rattle)
ANTT_HOME := $(RATTLE)/antt
export PATH := $(ANTT_HOME)/target/release:$(PATH)

.PHONY: tools check verify test demo

tools:
	cd "$(ANTT_HOME)" && CARGO_PROFILE_RELEASE_LTO=false CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16 CARGO_PROFILE_RELEASE_OPT_LEVEL=1 cargo build --locked -j 4 --release -p antt -p antt-core

check:
	antt check --no-cache src

verify:
	python3 -B verify.py

test:
	python3 -B test.py
	python3 -B test_recursive.py
	python3 -B test_arena.py
	python3 -B test_dependent.py
	python3 -B test_packed.py
	python3 -B test_runtime.py
	python3 -B test_globals.py
	python3 -B test_vectors.py

demo:
	antt nf src/Demo.antt original
	antt nf src/Demo.antt compiler-result
	antt nf src/Demo.antt final-body
	antt nf src/Demo.antt answer
	antt nf src/Examples.antt invert
	antt nf src/Examples.antt reject
	antt nf src/Interpreter.antt exclusive-or

.PHONY: recursive
recursive:
	antt nf src/Recursive.antt residual
	antt nf src/Recursive.antt source
	antt nf src/Recursive.antt optimized
	antt nf src/Recursive.antt denied
	antt nf src/Recursive.antt bad-pointer

.PHONY: arena
arena:
	antt nf src/Labels.antt example
	antt nf src/Scope.antt outer
	antt nf src/Scope.antt inner
	antt nf src/ProjectScope.antt first-binder
	antt nf src/ProjectScope.antt second-binder

.PHONY: dependent
dependent:
	antt nf src/Open.antt accepted
	antt nf src/Indexed.antt on-x
	antt nf src/Indexed.antt on-y
	python3 -B test_dependent.py

.PHONY: packed
packed:
	antt nf src/PackedTests.antt reduced
	antt nf src/ProjectPacked.antt use-x
	antt nf src/ProjectPacked.antt use-y
	python3 -B test_packed.py

.PHONY: runtime
runtime:
	antt nf src/RuntimeTests.antt two
	antt nf src/RuntimeTests.antt three
	antt nf src/ProjectRuntime.antt is-nat
	antt nf src/ProjectRuntime.antt is-bit
	python3 -B test_runtime.py

.PHONY: globals
globals:
	antt nf src/Declarations.antt nat-type
	antt nf src/Declarations.antt bit-type
	antt nf src/ProjectMethods.antt nat-bit
	antt nf src/ProjectMethods.antt bit-nat
	python3 -B test_globals.py

.PHONY: vectors
vectors:
	antt nf src/VectorTests.antt open-tail
	antt nf src/ProjectVectors.antt bit-xs
	antt nf src/ProjectVectors.antt nat-ys
	python3 -B test_vectors.py

.PHONY: direct direct-probe
direct:
	python3 -B test_direct.py

direct-probe:
	python3 -B test_direct.py --probe

.PHONY: words words-bench checker-bench mvp
SOURCE ?= mvp/examples/factorial.word

words:
	python3 -B mvp/compile.py "$(SOURCE)"

words-bench:
	python3 -B mvp/bench.py

checker-bench: direct
	python3 -B mvp/checker.py

mvp: tools
	$(MAKE) checker-bench
	$(MAKE) words-bench

.PHONY: dp
dp: export CHALLENGE := $(CHALLENGE)
dp:
	$(MAKE) -C .. dp-export
	python3 -B dp/bench.py

.PHONY: dp-custom dp-test
dp-custom:
	python3 -B dp/bench.py --custom

dp-test: CHALLENGE :=
dp-test: dp
	python3 -B dp/audit.py

.PHONY: stage-test words-saved
stage-test:
	python3 -B mvp/stage.py

words-saved:
	python3 -B mvp/compile.py "$(SOURCE)" --compiler ../out/stage/compiler.tree

.PHONY: bootstrap-test
bootstrap-test:
	python3 -B mvp/bootstrap.py

.PHONY: bootstrap
bootstrap:
	python3 -B mvp/bootstrap.py --source "$(SOURCE)"

.PHONY: refine-test
refine-test:
	python3 -B mvp/bootstrap.py --replay

.PHONY: projections-test
projections-test:
	python3 -B mvp/projections.py

.PHONY: recurrence recurrence-test
recurrence: SOURCE := dp/examples/stock-cooldown.rec
recurrence:
	python3 -B dp/recurrence.py "$(SOURCE)"

recurrence-test:
	$(MAKE) -C .. dp-export
	python3 -B dp/test_recurrence.py

.PHONY: analysis-test
analysis-test:
	python3 -B mvp/analysis.py

.PHONY: transfer-test
transfer-test:
	python3 -B mvp/transfer.py

.PHONY: search-test
search-test:
	python3 -B mvp/search.py

.PHONY: rewrite-test
rewrite-test:
	python3 -B mvp/rewrite.py

.PHONY: unified-test
unified-test:
	python3 -B mvp/unified.py

.PHONY: native-test
native-test:
	python3 -B native/build.py

.PHONY: native-verify
native-verify: native-test
	python3 -B native/recheck.py

.PHONY: packed-native-test packed-native-verify
packed-native-test:
	python3 -B native/build.py --packed

packed-native-verify: packed-native-test
	python3 -B native/recheck.py --packed

.PHONY: reflect-test
reflect-test:
	python3 -B mvp/reflect.py

.PHONY: abstract-test
abstract-test:
	python3 -B mvp/abstract.py

.PHONY: abstract
abstract: SOURCE := mvp/abstract/join.word
abstract: BUDGET ?= 3
abstract:
	python3 -B mvp/abstract.py --source "$(SOURCE)" --budget "$(BUDGET)"

.PHONY: mir-front
mir-front: SOURCE := mvp/abstract/join.mir
mir-front: BUDGET ?= 3
mir-front:
	python3 -B mvp/abstract.py --mir "$(SOURCE)" --budget "$(BUDGET)"

.PHONY: stack-test specialize analyzer-native-test analyzer-native-verify
stack-test:
	python3 -B mvp/stack.py

.PHONY: challenge-source challenge-slices challenge-tools challenge-tests
challenge-tools:
	@test -f ../out/stack/importer/mixie.so && test -f ../out/stack/analyzer/mixie.so || $(MAKE) stack-test

challenge-slices: challenge-tools
	python3 -B sol/challenges/spaced/check.py --mixie
	python3 -B sol/challenges/frog/prove.py --mixie

challenge-tests: export PYTHONPATH := $(abspath mvp):$(abspath sol/challenges)
challenge-tests:
	python3 -B -m unittest discover -s sol/challenges
	python3 -B -m unittest discover -s sol/challenges/slices
	python3 -B sol/challenges/slices/test_wide.py

challenge-source: challenge-tools
	@set -e; for name in climbing strides delannoy; do \
		python3 -B sol/challenges/check.py "$$name"; \
	done

specialize: SOURCE := mvp/abstract/relocated.mir
specialize: BUDGET ?= 3
specialize:
	python3 -B mvp/stack.py --source "$(SOURCE)" --budget "$(BUDGET)"

analyzer-native-test: stack-test
	@test -d "$(RATTLE)/rattle/build/mounts" || bash "$(RATTLE)/rattle/bootstrap/mounts/generate.sh"
	python3 -B native/analyzer.py

analyzer-native-verify: analyzer-native-test execution-test
	python3 -B native/recheck.py --analyzer
	python3 -B sol/relocated-arena/check.py
	python3 -B sol/relocated-arena/mutations.py
	python3 -B sol/native-optimizer/verify-image.py

.PHONY: execution-test specialize-verify
execution-test: stack-test
	python3 -B mvp/execution.py

specialize-verify: specialize
	python3 -B mvp/execution.py --custom

.PHONY: bitcount
bitcount:
	python3 -B mvp/bitcount.py

.PHONY: stairs
stairs:
	python3 -B mvp/stairs.py

.PHONY: combined
combined:
	python3 -B mvp/combined.py

.PHONY: ten
ten:
	python3 -B mvp/ten.py $(if $(CASE),--case "$(CASE)")

.PHONY: ten-dp
ten-dp:
	python3 -B mvp/ten.py --dp $(if $(CASE),--case "$(CASE)")

.PHONY: audit
audit:
	python3 -B mvp/audit.py

.PHONY: ten-check
ten-check:
	python3 -B mvp/ten.py --check $(if $(CASE),--case "$(CASE)")

.PHONY: ten-examples
ten-examples:
	python3 -B mvp/ten.py --write-examples

.PHONY: doctor reproduce
doctor:
	python3 -B mvp/doctor.py

# Run each stage in order even when make was invoked with -j.
reproduce: tools
	$(MAKE) doctor
	$(MAKE) ten-check CASE=
	$(MAKE) ten CASE=
	$(MAKE) ten-dp CASE=
	$(MAKE) passes
	$(MAKE) verify
	$(MAKE) audit

.PHONY: passes
passes:
	python3 -B mvp/passes.py

.PHONY: paths-pipeline
paths-pipeline:
	cd .. && python3 -B mir/sol/paths-pipeline/check.py

.PHONY: source-ports nonadjacent-slice nonadjacent-theorem
source-ports:
	python3 -B -m unittest discover -s sol/ports -p test_work.py
	python3 -B sol/ports/check.py
	python3 -B sol/ports/grid_test.py
	python3 -B sol/ports/array_test.py
	python3 -B sol/ports/guards/check.py

nonadjacent-slice:
	python3 -B sol/nonadjacent-oracle/check.py
	python3 -B sol/nonadjacent-proof/check.py

nonadjacent-theorem:
	python3 -B sol/nonadjacent-source/prove.py

.PHONY: dp-producers expanded-self expanded-projections checker-trace
dp-producers:
	python3 -B sol/window-producer/check.py
	python3 -B sol/row-producer/check.py

expanded-self:
	python3 -B sol/expanded/check.py

expanded-projections:
	python3 -B sol/expanded-projections/check.py

checker-trace:
	python3 -B sol/checker-proof/check.py

.PHONY: next-check
# Reuse the generated artifacts from analyzer-native-verify.
next-check:
	python3 -B sol/next/audit/check.py --clients --proofs
	python3 -B sol/next/profile/check.py --runs 1
	python3 -B sol/next/discovery/check.py

.PHONY: source-bootstrap
source-bootstrap:
	python3 -B sol/bootstrap/abi/check.py
	python3 -B sol/bootstrap/semantics/check.py
	python3 -B sol/bootstrap/linked/check.py
	python3 -B sol/bootstrap/inventory/check.py
	python3 -B sol/bootstrap/inventory/report.py
	python3 -B sol/bootstrap/projection/check.py
	python3 -B sol/bootstrap/crosscheck/check.py --projection

.PHONY: source-specializer
source-specializer: source-bootstrap
	python3 -B sol/bootstrap/bta/check.py
	python3 -B sol/bootstrap/facts/check.py
	python3 -B sol/bootstrap/emitter/check.py
	python3 -B sol/bootstrap/residual/check.py
	python3 -B sol/bootstrap/validation/check.py
	python3 -B sol/bootstrap/specialize/check.py
	python3 -B sol/bootstrap/lowering/check.py
	python3 -B sol/bootstrap/unseen/check.py
	python3 -B sol/bootstrap/certificate/check.py

.PHONY: source-selfapply source-verified-plan source-checker
source-selfapply:
	python3 -B sol/bootstrap/selfapply/compile.py
	python3 -B sol/bootstrap/selfapply/stages.py
	python3 -B sol/bootstrap/selfapply/check.py
	@if test -f ../out/sw3/stage-manifest.json; then \
		python3 -B sol/bootstrap/binding/check.py; \
	else \
		python3 -B sol/bootstrap/binding/check.py --record; \
	fi
	python3 -B sol/bootstrap/first/check.py

# Requires the independent rustc snapshots from the direct target.
source-verified-plan: source-selfapply
	mkdir -p ../out/typed3
	python3 -B sol/bootstrap/typed/export.py ../out/typed3/graph.json
	python3 -B sol/bootstrap/typed/check.py ../out/typed3/graph.json
	PYTHONPATH=sol/bootstrap/selfapply python3 -B sol/bootstrap/bridge/control.py --emitter generated --graph ../out/typed3/graph.json --output ../out/sw3/edits.json
	python3 -B sol/bootstrap/edgeproof/check.py ../out/sw3/edits.json

source-checker: source-verified-plan
	python3 -B sol/bootstrap/linker/build.py

.PHONY: source-bounds
source-bounds: source-selfapply
	python3 -B sol/bootstrap/bounds/check.py ../out/sw3
	python3 -B sol/bootstrap/bounds/prove.py

.PHONY: source-futamura
source-futamura:
	python3 -B sol/bootstrap/freeze/test_freeze.py
	python3 -B sol/bootstrap/futamura/run.py
	python3 -B sol/bootstrap/limits4/check.py
	python3 -B sol/bootstrap/composition/check.py

# Opt-in experiments. Keep the candidate checker out of the regular toolchain.
STAGE_ANTT_WORK ?= $(abspath ../out/stageantt)
.PHONY: source-stage-antt bench-stage-antt
source-stage-antt:
	python3 -B sol/bootstrap/stageantt/run.py --antt "$(ANTT_HOME)" "$(STAGE_ANTT_WORK)/suite"
	python3 -B sol/bootstrap/stageantt/run.py --antt "$(ANTT_HOME)" --program sol/bootstrap/stageantt/Third.antt "$(STAGE_ANTT_WORK)/third"
	python3 -B sol/bootstrap/stageantt/test_native.py "$(STAGE_ANTT_WORK)"

bench-stage-antt:
	python3 -B sol/bootstrap/stageantt/bench.py "$(STAGE_ANTT_WORK)/suite" "$(STAGE_ANTT_WORK)/timing"

# Compile parser and offset specializations once, then use them from proof clients.
REUSE_WORK ?= $(abspath ../out/antt-reuse)
REUSE_STORE ?= $(REUSE_WORK)/store
REUSE := sol/bootstrap/reuse
REUSE_TIMING_FLAGS ?=
.PHONY: source-reuse-antt bench-reuse-antt screen-reuse-antt profile-reuse-antt
.PHONY: crates-reuse-antt bench-crates-reuse-antt check-reuse-results
source-reuse-antt:
	python3 -B $(REUSE)/prepare.py "$(REUSE_WORK)/clients" --store "$(REUSE_STORE)"
	python3 -B $(REUSE)/controls.py "$(REUSE_WORK)/clients" "$(REUSE_WORK)/controls" --store "$(REUSE_STORE)"

bench-reuse-antt:
	python3 -B $(REUSE)/measure.py "$(REUSE_WORK)/clients" "$(REUSE_WORK)/timing" $(REUSE_TIMING_FLAGS)

crates-reuse-antt:
	python3 -B $(REUSE)/crates.py "$(REUSE_WORK)/clients" "$(REUSE_WORK)/crates" --store "$(REUSE_STORE)"

bench-crates-reuse-antt:
	python3 -B $(REUSE)/measure.py "$(REUSE_WORK)/crates" "$(REUSE_WORK)/crate-timing" $(REUSE_TIMING_FLAGS)

check-reuse-results:
	python3 -B $(REUSE)/results.py

screen-reuse-antt:
	python3 -B $(REUSE)/screen.py "$(REUSE_WORK)/clients" "$(REUSE_WORK)/screen"

profile-reuse-antt:
	python3 -B $(REUSE)/hot.py --antt "$(ANTT_HOME)" "$(REUSE_WORK)/clients" "$(REUSE_WORK)/profile"

.PHONY: source-law
source-law: source-futamura
	@set -e; run="../out/sw4/$$(cat ../out/sw4/latest.txt)"; \
	for check in bind5/check bind5/test_check validate5/check adverse5/check \
	             graphlaw5/check templatelaw5/check law5/check checked5/replay compose5/check; do \
	    echo "Checking $$check against $$run"; \
	    python3 -B "sol/bootstrap/$$check.py" "$$run"; \
	done

.PHONY: source-refinement
source-refinement: source-law
	python3 -B sol/bootstrap/producer6/prove.py

.PHONY: source-producer
source-producer: source-law
	python3 -B sol/bootstrap/producer7/correspondence.py
	PYTHONPATH=../out/sw7/deps python3 -B sol/bootstrap/producer7/check.py
	PYTHONPATH=../out/sw7/deps python3 -B sol/bootstrap/producer7/mutations.py
	python3 -B sol/bootstrap/producer7/kernel.py

# The pinned producer image bound to a checked instruction table.
INSTRTABLE := sol/bootstrap/instrtable
# Typed transitions and exact arithmetic over that table.
MIRSEM := sol/bootstrap/mirsem
# The memory of record behind those transitions, with its separation laws.
HEAP := sol/bootstrap/heap
# Exact behavior of the linked core routines, and composition across calls.
CORECALLS := sol/bootstrap/corecalls
# Checked segment certificates and the proof that replaying one is sound.
SEGCERT := sol/bootstrap/segcert

.PHONY: check-instrtable source-instrtable check-mirsem source-mirsem check-heap source-heap check-corecalls source-corecalls check-segcert source-segcert
check-instrtable:
	python3 -B $(INSTRTABLE)/witness.py --check
	antt check --no-cache $(INSTRTABLE)/src

source-instrtable:
	python3 -B $(INSTRTABLE)/check.py
	python3 -B $(INSTRTABLE)/controls.py

check-mirsem:
	antt check --no-cache $(MIRSEM)/src

source-mirsem:
	python3 -B $(MIRSEM)/check.py
	python3 -B $(MIRSEM)/differential.py
	python3 -B $(MIRSEM)/edges.py
	python3 -B $(MIRSEM)/controls.py

check-heap:
	antt check --no-cache $(HEAP)/src

source-heap:
	python3 -B $(HEAP)/check.py
	python3 -B $(HEAP)/executions.py
	python3 -B $(HEAP)/controls.py

check-corecalls:
	antt check --no-cache $(CORECALLS)/src

source-corecalls:
	python3 -B $(CORECALLS)/check.py
	python3 -B $(CORECALLS)/differential.py
	python3 -B $(CORECALLS)/controls.py

check-segcert:
	antt check --no-cache $(SEGCERT)/src

source-segcert:
	python3 -B $(SEGCERT)/check.py
	python3 -B $(SEGCERT)/differential.py
	python3 -B $(SEGCERT)/controls.py

.PHONY: source-wave8 source-wave9 source-wave10
source-wave8: source-instrtable source-mirsem source-heap source-corecalls source-segcert
	python3 -B sol/bootstrap/theorem8/replay.py

source-wave9:
	python3 -B sol/bootstrap/profile9/summarize.py sol/bootstrap/profile9/*.jsonl
	python3 -B sol/bootstrap/holdout9/corpus/replay.py development
	python3 -B sol/bootstrap/holdout9/corpus/replay.py negative-controls
	python3 -B sol/bootstrap/holdout9/corpus/test_replay.py

source-wave10:
	python3 -B sol/bootstrap/trust10/fixtures.py

# RIV-191 and RIV-192. The production checker and artifacts stay untouched.
DERIVE := sol/bootstrap/derive
DERIVE_WORK ?= $(abspath ../out/antt-derive)
DERIVE_RESULTS ?= $(DERIVE)/results
.PHONY: check-derive-results test-derive-antt source-derive-antt bench-derive-antt
check-derive-results:
	python3 -B $(DERIVE)/check_archive.py "$(DERIVE_RESULTS)"
	python3 -B $(DERIVE)/test_archive.py "$(DERIVE_RESULTS)"
	python3 -B $(DERIVE)/test_economics.py
	python3 -B $(DERIVE)/profile/test_report.py
	python3 -B $(DERIVE)/independent/summarize.py
	python3 -B $(DERIVE)/independent/summarize.py $(DERIVE)/independent/review.jsonl
	python3 -B $(DERIVE)/economics.py "$(DERIVE_RESULTS)" | cmp - "$(DERIVE_RESULTS)/economics.json"

test-derive-antt: check-derive-results
	PYTHONPATH=$(REUSE):$(DERIVE) python3 -B -m unittest -v test_parser_batch test_offsets
	python3 -B $(DERIVE)/folds/check.py
	python3 -B $(DERIVE)/challenge/check.py

source-derive-antt:
	python3 -B $(DERIVE)/prepare_clients.py "$(DERIVE_WORK)/clients"
	python3 -B $(DERIVE)/controls.py "$(DERIVE_WORK)/clients"

bench-derive-antt:
	python3 -B $(DERIVE)/trials.py "$(DERIVE_WORK)/clients" "$(DERIVE_WORK)/results"
	python3 -B $(DERIVE)/check_archive.py "$(DERIVE_WORK)/results"
	python3 -B $(DERIVE)/economics.py "$(DERIVE_WORK)/results" > "$(DERIVE_WORK)/results/economics.json"

# RIV-193. Source receipts are independent from full kernel replay.
MODULAR := sol/bootstrap/modular
MODULAR_WORK ?= $(abspath ../out/antt-modular)
.PHONY: check-modular-results test-modular-antt trace-modular-antt
check-modular-results:
	cd $(MODULAR)/joint && python3 -B -m unittest -v test_joint test_cold
	python3 -B $(MODULAR)/joint/cold_cost.py
	python3 -B $(MODULAR)/lookup/verify.py
	cd $(MODULAR)/coverage && python3 -B -m unittest -v test_paired
	python3 -B $(MODULAR)/archive.py
	python3 -B $(MODULAR)/replication/summarize.py $(MODULAR)/replication/samples.jsonl
	cd $(MODULAR) && python3 -B -m unittest -v test_artifacts test_planner test_report test_validate

test-modular-antt: check-modular-results
	cd $(MODULAR) && python3 -B -m unittest -v test_policy
	python3 -B $(MODULAR)/recovery/replay.py

trace-modular-antt:
	python3 -B $(MODULAR)/trace.py "$(MODULAR_WORK)/build" "$(MODULAR_WORK)/trace.jsonl"
	python3 -B $(MODULAR)/validate.py "$(MODULAR_WORK)/trace.jsonl"
	python3 -B $(MODULAR)/report.py "$(MODULAR_WORK)/trace.jsonl" > "$(MODULAR_WORK)/summary.json"

# RIV-218/219. Requires pinned Rattle and AnTT tools. Use fresh scratch paths.
.PHONY: test-modular-coverage
test-modular-coverage:
	python3 -B $(MODULAR)/coverage/diagnose.py "$(MODULAR_WORK)/diagnose"
	cmp $(MODULAR)/coverage/diagnosis.json "$(MODULAR_WORK)/diagnose/diagnosis.json"
	python3 -B $(MODULAR)/coverage/expand.py "$(MODULAR_WORK)/expand"
	cmp $(MODULAR)/coverage/expanded.json "$(MODULAR_WORK)/expand/expanded.json"
	python3 -B sol/bootstrap/instrtable/schema_gen.py --check

# RIV-223. Rebuild and verify the exact Producer7 + four round-trip pair.
.PHONY: verify-modular-pair
verify-modular-pair:
	@set -e; mkdir -p "$(MODULAR_WORK)"; \
		run=$$(mktemp -d "$(MODULAR_WORK)/cold.XXXXXXXX"); \
		echo "Fresh pair under $$run"; \
		python3 -B $(MODULAR)/joint/cold.py "$$run/pair"

# RIV-224 and RIV-217. These commands do not change the default verifier.
SCALE := $(MODULAR)/scale
SCALE_WORK ?= $(abspath ../out/antt-scale)
.PHONY: verify-antt-scale check-scale-results test-antt-scale bench-antt-scale

verify-antt-scale:
	@set -e; mkdir -p "$(SCALE_WORK)"; \
		run=$$(mktemp -d "$(SCALE_WORK)/stock.XXXXXXXX"); \
		echo "Joint proof reports under $$run/check/cold"; \
		python3 -B $(SCALE)/workload.py "$$run/check" a cold

check-scale-results:
	cd $(SCALE) && python3 -B -m unittest -v test_roots test_deep test_guard test_costs test_evidence test_scale
	python3 -B $(SCALE)/verify_scale.py

test-antt-scale: check-scale-results
	cd $(SCALE) && python3 -B -m unittest -v test_stage
	$(MAKE) verify-antt-scale

bench-antt-scale:
	@set -e; mkdir -p "$(SCALE_WORK)"; \
		run=$$(mktemp -d "$(SCALE_WORK)/bench.XXXXXXXX"); \
		echo "Scale observations under $$run/results"; \
		python3 -B $(SCALE)/bench.py "$$run/results"

# RIV-233. Only checked objects survive between invocations. Always replay both kernels.
INCREMENTAL := $(MODULAR)/incremental
INCREMENTAL_STORE ?= $(abspath ../out/antt-incremental)
INCREMENTAL_SOURCES ?= $(abspath sol/bootstrap)
.PHONY: verify-antt-incremental check-incremental-results test-antt-incremental bench-antt-incremental

verify-antt-incremental:
	python3 -B $(INCREMENTAL)/live.py --sources "$(INCREMENTAL_SOURCES)" --store "$(INCREMENTAL_STORE)"

INCREMENTAL_TESTS := $(filter-out $(INCREMENTAL)/test_refusal.py,$(wildcard $(INCREMENTAL)/test_*.py))
check-incremental-results:
	cd sol/bootstrap && PYTHONPATH=modular/incremental:modular/scale:reuse \
		python3 -B -m unittest -v $(addprefix modular.incremental.,$(basename $(notdir $(INCREMENTAL_TESTS))))
	python3 -B $(INCREMENTAL)/check_results.py

test-antt-incremental: check-incremental-results
	@set -e; run=$$(mktemp -d); \
		echo "Incremental joint reports under $$run"; \
		python3 -B $(INCREMENTAL)/live.py --store "$$run/state" --work "$$run/cold"; \
		python3 -B $(INCREMENTAL)/live.py --store "$$run/state" --work "$$run/restart"; \
		(cd $(INCREMENTAL) && OANTT_RACE_FIXTURES="$$run/cold/cache" OANTT_REFUSAL_STORE="$$run/state" \
		PYTHONPATH=../.. python3 -B -m unittest -v test_race test_refusal); \
		python3 -B $(INCREMENTAL)/edit_case/check.py $(INCREMENTAL)/live.py "$$run/state" "$$run/edit"; \
		python3 -B $(INCREMENTAL)/edit_case/transitive.py "$$run/state" "$$run/transitive"; \
		python3 -B $(INCREMENTAL)/damage/check.py $(INCREMENTAL)/verify.py "$$run/damage" --seed "$$run/state"; \
		python3 -B $(INCREMENTAL)/rollback/exercise.py $(INCREMENTAL)/verify.py "$$run/rollback" --seed "$$run/state"

bench-antt-incremental:
	@set -e; run=$$(mktemp -d); \
		echo "Incremental observations under $$run/results"; \
		python3 -B $(INCREMENTAL)/bench.py "$$run/results"; \
		python3 -B $(INCREMENTAL)/check_results.py "$$run/results/trace.jsonl" > "$$run/results/summary.json"

# RIV-250. Experimental direct generation for reviewed InstrTable inputs.
PROBES := $(MODULAR)/probes
PROBE_WORK ?= $(abspath ../out/antt-probes)
PROBE_EVENT ?= cold
.PHONY: verify-antt-direct check-probe-results test-antt-probes bench-antt-probes
verify-antt-direct:
	@set -e; mkdir -p "$(PROBE_WORK)"; \
		run=$$(mktemp -d "$(PROBE_WORK)/verify.XXXXXXXX"); \
		echo "Joint proof report under $$run/build"; \
		python3 -B $(INCREMENTAL)/verify.py "$$run/build" "$(PROBE_WORK)/state" direct "$(PROBE_EVENT)"

check-probe-results:
	cd sol/bootstrap && PYTHONPATH=modular/scale:derive:reuse python3 -B -m unittest -v \
		modular.probes.test_report modular.probes.test_evidence modular.probes.test_shapes modular.probes.test_source
	cd sol/bootstrap && python3 -B -m modular.probes.check
	python3 -B $(PROBES)/ceiling/measure.py
	python3 -B $(MODULAR)/replication/summarize.py $(PROBES)/noncodec/samples.jsonl

test-antt-probes: check-probe-results
	PYTHONPATH=$(REUSE):$(DERIVE) python3 -B -m unittest -v test_direct_take test_direct_offsets
	@set -e; mkdir -p "$(PROBE_WORK)"; \
		run=$$(mktemp -d "$(PROBE_WORK)/test.XXXXXXXX"); \
		echo "Probe controls under $$run"; \
		python3 -B $(PROBES)/review.py "$$run/review" > "$$run/review.json"; \
		cmp $(PROBES)/review.json "$$run/review.json"; \
		python3 -B $(PROBES)/differential/run.py sol/bootstrap "$$run/differential" > "$$run/diff.jsonl"; \
		cmp $(PROBES)/differential/results.jsonl "$$run/diff.jsonl"; \
		python3 -B $(PROBES)/laws/run.py sol/bootstrap "$$run/laws" --width 8 > "$$run/laws.jsonl"; \
		python3 -B $(PROBES)/rollback/run.py $(MODULAR) "$$run/rollback" > "$$run/rollback.jsonl"

bench-antt-probes:
	@set -e; mkdir -p "$(PROBE_WORK)"; \
		run=$$(mktemp -d "$(PROBE_WORK)/bench.XXXXXXXX"); \
		echo "Four-way observations under $$run/data"; \
		python3 -B $(PROBES)/run.py "$$run/data"; \
		(cd sol/bootstrap && python3 -B -m modular.probes.check "$$run/data/trace.jsonl") > "$$run/summary.json"; \
		python3 -B $(PROBES)/graph/verify.py "$$run/data" > "$$run/graphs.json"

# RIV-267. Self-application is opt-in. Always start with isolated projects.
SELFMIX := $(MODULAR)/selfmix
SELFMIX_WORK ?= $(abspath ../out/antt-selfmix)
.PHONY: demo-antt-selfmix verify-antt-selfmix test-antt-selfmix
demo-antt-selfmix:
	@set -e; run=$$(mktemp -d); \
		echo "Standalone generator example under $$run/build"; \
		python3 -B $(SELFMIX)/driver.py "$$run/build" --example

verify-antt-selfmix:
	@set -e; mkdir -p "$(SELFMIX_WORK)"; \
		run=$$(mktemp -d "$(SELFMIX_WORK)/verify.XXXXXXXX"); \
		echo "Fresh images and proof reports under $$run/build"; \
		python3 -B $(SELFMIX)/driver.py "$$run/build"

test-antt-selfmix: verify-antt-selfmix
	cd $(SELFMIX) && python3 -B -m unittest -v test_selfmix
