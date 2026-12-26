"""Optional attribution probe. Only run this in a fresh scratch workspace."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"stageantt"))
from run import JUDGE, build, check, clone, require


def replace(path, changes):
    text = path.read_text()
    for before, after in changes:
        require(text.count(before) == 1, f"source drift in {path}")
        text = text.replace(before, after)
    path.write_text(text)


def probes(source, work):
    dest = clone(source, work)
    replace(dest/"crates/antt-core/src/direct.rs", [
        ("let mut whole = door.exchange", "let started = Instant::now(); let mut whole = door.exchange"),
        ("drop(beside);", 'drop(beside); eprintln!("ITEM {} {} {} {}", who+BUILT_IN, tag, started.elapsed().as_nanos(), name);'),
    ])
    item = build(dest, "items", (dest/JUDGE/"run.rs").read_text())

    def change(stem, *reps):
        replace(dest/JUDGE/(stem+".rs"), reps)

    # Calls have exact item IDs. For closures, use their defining term
    # when available. Shared subterms can have more than one owner.
    change("shape",("if row.body == Tm(0) {\n            limit", """if !self.lowered.seen.contains(&row.id) {
                self.lowered.seen.insert(row.id);
                let mut work = vec![row.body];
                let outer = self.g.item(row.id).outer.load(std::sync::atomic::Ordering::Relaxed);
                while let Some(t) = work.pop() {
                    if t.0 != 0 && self.lowered.owners.insert(t.0, outer).is_none() {
                        work.extend(self.terms.kids(t).map(|p| p.0));
                    }
                }
            }
            if row.body == Tm(0) {
                limit"""))
    change("code",("pub struct Lowered {","""pub struct Lowered {
        pub(crate) owners: std::collections::HashMap<u32,u32>,
        pub(crate) seen: std::collections::HashSet<u32>,
        pub(crate) counts: Vec<u64>,
        pub(crate) marks: Vec<u32>,
        pub(crate) refs: Vec<u32>,"""),
    ("entries: Exact::new(),", """owners: Default::default(), seen: Default::default(), counts: vec![], marks: vec![], refs: vec![],
                entries: Exact::new(),"""),
    ("pub fn reset(&mut self) {","""pub fn reset(&mut self) {
            for (i,c) in self.counts.iter().enumerate() { if *c > 100 {eprintln!("COUNT {} {}",self.refs[i],c);} }
            self.seen.clear(); self.owners.clear();"""),
    ("self.m.lowered.roots.push((0, 0));","""let who = match what {
                    Entry::Body => self.m.g.item(id).outer.load(std::sync::atomic::Ordering::Relaxed),
                    _ => *self.m.lowered.owners.get(&id).unwrap_or(&0),
                };
                self.m.lowered.refs.push(who);
                self.m.lowered.counts.push(0);
                self.m.lowered.roots.push((0, 0));"""),
    ("let code = self.put_code(&out);","""let code = self.put_code(&out);
            self.lowered.marks.resize(code+out.len(),root as u32);"""))
    src=(source/JUDGE/"run.rs").read_text().replace("let pc = At(at, text.at(at).get());","""let pc = At(at, text.at(at).get());
                if at>=5 { let ix = self.lowered.marks[at] as usize; self.lowered.counts[ix] += 1; }""")
    return item, build(dest, "counts", src)


def profile(source, work, caches):
    work.mkdir(parents=True)
    require(not work.is_relative_to(source), "choose a scratch directory outside AnTT")
    os.environ.update(CARGO_TARGET_DIR=str(work/"target"), CARGO_PROFILE_RELEASE_LTO="off",
                      CARGO_PROFILE_RELEASE_CODEGEN_UNITS="16")
    item, steps = probes(source, work)
    collect(work, item, steps, caches)


def collect(work, item, steps, caches):
    results = {}
    for cache in caches:
        name = cache.parent.name
        times = check(item, cache)
        profiled = check(steps, cache)
        require(times.stdout == profiled.stdout == check("antt-core", cache).stdout,
                "changed diagnostic result")
        (work/f"{name}.items").write_text(times.stderr)
        (work/f"{name}.counts").write_text(profiled.stderr)
        elapsed = Counter()
        for line in times.stderr.splitlines():
            if line.startswith("ITEM "):
                _, _, _, nanos, label = line.split()
                elapsed[label] += int(nanos)
        lines = profiled.stderr.splitlines()
        names = {l.split()[1]: l.split()[-1] for l in lines if l.startswith("ITEM ")}
        counts = Counter()
        for line in lines:
            if line.startswith("COUNT "):
                _, i, n = line.split()
                counts[names.get(i, "unknown")] += int(n)
        results[name] = dict(top_ns=elapsed.most_common(10), steps=counts.most_common(25),
                             attributed=sum(counts.values()))
    (work/"profile.json").write_text(json.dumps(results, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--antt", type=Path, default=HERE.parents[4]/"rattle/antt")
    args = parser.parse_args()
    profile(args.antt.resolve(), args.output.resolve(),
            [args.work.resolve()/f"{name}/cache" for name in ("table-stock", "table-staged")])
