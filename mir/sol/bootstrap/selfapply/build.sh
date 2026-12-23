set -eu
mixdir=$(cd "$(dirname "$0")/../../../.." && pwd)
output=$1
cd "$mixdir/../rattle/rattle"
source bootstrap/steps.sh
args=()
for crate in $(crates library/std);do
 arg="$(name "$crate")=$(root "$crate")"
 for d in $(dependencies "$crate");do arg="$arg,$(name "$d")";done
 args+=("$arg")
done
"${RATTLE_BIN:-$mixdir/.tools/rattle}" build --unproved --crate-name driver --threads 3 --library-crates core,os,access,heap,global,alloc,std --output "$output" "${args[@]}" "analysis=$mixdir/mir/sol/bootstrap/bta/analysis.rt,core" "emitter=$mixdir/mir/sol/bootstrap/emitter/emit.rt,core,analysis" "optimizer=$mixdir/mir/sol/bootstrap/selfapply/optimizer.rt,core,emitter" "driver=$mixdir/mir/sol/bootstrap/selfapply/driver.rt,core,std,optimizer"
