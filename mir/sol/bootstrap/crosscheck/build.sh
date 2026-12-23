set -eu
mixdir=$(cd "$(dirname "$0")/../../../.." && pwd)
output=$1
cd "$mixdir/../rattle/rattle"
source bootstrap/steps.sh
args=()
for crate in $(crates compiler/mir);do
 arg="$(name "$crate")=$(root "$crate")"
 for d in $(dependencies "$crate");do arg="$arg,$(name "$d")";done
 args+=("$arg")
done
"${RATTLE_BIN:-$mixdir/.tools/rattle}" build --unproved --crate-name inspect --threads 3 --library-crates core,os,access,heap,global,alloc,std --output "$output" "${args[@]}" "inspect=$mixdir/mir/sol/bootstrap/crosscheck/inspect.rt,core,std,base,encoding,mir"
