// Exercise the pinned proved store. Only T values created by this harness
// enter the reader. No numeric words are converted back to handles.
use antt_proved_kernel::{check, cof, eval, level, prelude::*, scope};
use antt_proved_store as store;
mod runtime;
mod vectors;
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default)]
struct Snapshot {
    seen: BTreeSet<u64>,
    fields: BTreeMap<u64, u64>,
}

impl Snapshot {
    fn visit(&mut self, t: T) {
        let w = store::word(t);
        if !self.seen.insert(w) || w & 0xa000 == 0 {
            return;
        }
        let base = w >> 16;
        // SAFETY: this is the read set of raw::{aux,len,kid} for a live
        // immutable node. Skip p[1] on SHORT, where it is not an aux
        // field. Read exactly len(t) initialized child slots. Short
        // nodes may be aligned to only four bytes. Never read a link.
        for slot in (if w & 0x2000 != 0 { 1 } else { 2 })..3 + len(t) {
            let at = base + 8 * slot as u64;
            let v = unsafe { (at as *const u64).read_unaligned() };
            assert!(self.fields.insert(at, v).is_none());
            match slot {
                1 => assert_eq!(v, aux(t)),
                2 => assert_eq!(v as u32 as usize, len(t)),
                _ => {
                    let child = kid(t, slot - 3);
                    assert_eq!(v, store::word(child));
                    self.visit(child);
                }
            }
        }
    }
}

// Use the upstream head reducer at each position. The traversal and
// postfix serialization are test code. These examples need no eta rules.
fn print_nf(m: &mut M, g: &G, cx: T, v: T, depth: u64, out: &mut Vec<u64>) {
    let v = eval::whnf(m, g, cx, v);
    match former(v) {
        ELIM => {
            let v = expose(m, v);
            out.extend([
                if aux(v) == vectors::VEC * PAIR {
                    86
                } else {
                    85
                },
                aux(v),
                aux(kid(kid(v, 0), 0)),
            ]);
        }
        DATA => out.extend([83, aux(v)]),
        CON => {
            let v = expose(m, v);
            if len(v) == 3 {
                for i in 0..3 {
                    print_nf(m, g, cx, kid(v, i), depth, out);
                }
                out.extend([47, aux(v)]);
            } else if len(v) == 1 {
                print_nf(m, g, cx, kid(v, 0), depth, out);
                out.extend([46, aux(v)]);
            } else {
                assert_eq!(len(v), 0);
                out.extend([45, aux(v)]);
            }
        }
        FVAR => out.extend([2, aux(v)]),
        UNIV => out.extend([80, aux(kid(kid(v, 0), 0))]),
        PI | LAM => {
            let pi = former(v) == PI;
            let dom = if pi { part(m, v, 0) } else { level::zero(m) };
            if pi {
                print_nf(m, g, cx, dom, depth, out);
            }
            let x = fvar(m, depth, dom);
            let b = inst(m, v, usize::from(pi), x);
            print_nf(m, g, cx, b, depth + 1, out);
            out.push(former(v) as u64);
        }
        APP | CASES => {
            let v = expose(m, v);
            print_nf(m, g, cx, kid(v, 0), depth, out);
            for j in 1..len(v) {
                print_nf(m, g, cx, kid(v, j), depth, out);
                out.push(24);
            }
        }
        tag => panic!("unexpected normal head {tag}"),
    }
}

fn report(m: &mut M, g: &G, cx: T, name: &str, t: T) {
    let mut snap = Snapshot::default();
    snap.visit(t);
    let mut nf = vec![];
    let v = at_levels(m, none(), t);
    print_nf(m, g, cx, v, 0, &mut nf);
    let fields: Vec<_> = snap.fields.into_iter().map(|(a, b)| [a, b]).collect();
    println!("[{name:?},{},{fields:?},{nf:?}]", store::word(t));
}

fn captures(m: &mut M, ty: T) {
    let mut env = empty(m, none());
    for name in 0..70 {
        bind(&mut env, fvar(m, name, ty));
    }
    for (mode, indices) in [
        ("mask", vec![0, 3, 63]),
        ("sparse", vec![69, 1, 63, 64]),
        ("dense", (0..70).collect()),
    ] {
        let kids: Vec<_> = indices.iter().map(|&i| mk0(m, BVAR, i)).collect();
        let body = node(m, APP, 0, &kids);
        let closure = close(m, &env, body);
        match mode {
            "mask" => assert_eq!(tag(closure), CLO),
            "sparse" => assert_eq!((tag(closure), aux(closure)), (WCLO, 1)),
            _ => assert_eq!((tag(closure), aux(closure)), (WCLO, 0)),
        }
        let mut snap = Snapshot::default();
        snap.visit(closure);
        let fields: Vec<_> = snap.fields.into_iter().map(|(a, b)| [a, b]).collect();
        let levels: Vec<_> = [0, 1, 2, 3, 62, 63, 64, 69, 70]
            .into_iter()
            .map(|i| {
                let v = captured(closure, i);
                [i as u64, if is_none(v) { u64::MAX } else { aux(v) }]
            })
            .collect();
        println!("[{mode:?},{},{fields:?},{levels:?}]", store::word(closure));
    }
    leave(m, env);
}

fn cases(lasting: bool) {
    // SAFETY: all handles stay inside this call and no reset occurs.
    let (h, memo) = unsafe { store::new(lasting, advice::CELLED, 16 << 20) };
    let adv = advice::Advice {
        most: u64::MAX,
        until: u64::MAX,
        ..Default::default()
    };
    let m = &mut M { h, memo, adv };
    let g = &G {
        draft: none(),
        stage: 0,
        pages: vec![],
    };
    let cx = cof::outermost(m);
    let u = level::zero(m);
    if std::env::args().nth(1).as_deref() == Some("vectors") {
        return vectors::exercise(m, cx, u);
    }
    if std::env::args().nth(1).as_deref() == Some("runtime") {
        return runtime::exercise(m, cx, u);
    }
    if !lasting && std::env::args().nth(1).as_deref() == Some("captures") {
        return captures(m, u);
    }
    let higher = level::succ(m, u);
    let x = mk0(m, BVAR, 0);
    let y = mk0(m, BVAR, 1);
    let z = mk0(m, BVAR, 2);
    let id = mk1(m, LAM, 0, x);
    let arr = mk2(m, PI, 0, u, u);
    let annotated = mk2(m, THE, 0, arr, id);
    for b in 0..=1 {
        let result = mk0(m, BVAR, 3 - b);
        let redex = app(m, annotated, result);
        let mut goal = redex;
        for dom in [y, y, u, u] {
            goal = mk2(m, PI, 0, dom, goal);
        }
        let mut term = mk0(m, BVAR, 1 - b);
        for _ in 0..4 {
            term = mk1(m, LAM, 0, term);
        }
        let mut s = scope::scope_of(m, none(), none());
        check::sort_of(m, g, cx, &mut s, goal);
        let ty = at_levels(m, none(), goal);
        check::check(m, g, cx, &mut s, term, ty);
        scope::end_scope(m, s);
        report(m, g, cx, if b == 0 { "goalA" } else { "goalB" }, goal);
        report(m, g, cx, if b == 0 { "bodyX" } else { "bodyY" }, term);
    }
    let take = mk1(m, LAM, 0, y);
    let first = mk1(m, LAM, 0, take);
    let partial = app(m, first, u);
    let flat = app(m, partial, higher);
    assert_eq!(len(flat), 3);
    report(m, g, cx, "flat", flat);
    let local = mk3(m, LET, 0, higher, u, x);
    report(m, g, cx, "local", local);
    let redex = app(m, id, x);
    let f = app(m, z, redex);
    let mut neutral = app(m, f, y);
    for _ in 0..3 {
        neutral = mk1(m, LAM, 0, neutral);
    }
    report(m, g, cx, "neutral", neutral);
    let under = app(m, first, x);
    let capture = mk1(m, LAM, 0, under);
    report(m, g, cx, "capture", capture);
}

fn main() {
    if std::env::args().len() == 1 {
        cases(true);
    }
    cases(false);
}
