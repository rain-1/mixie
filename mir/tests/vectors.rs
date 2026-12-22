use super::*;
use antt_proved_kernel::{declare, derive, globals};
use runtime::{datatype, define, export};

pub(super) const VEC: u64 = 14;
const N: u64 = 3;
const B: u64 = 6;

fn vector(m: &mut M, g: &mut G, u: T, nat: T, z: T) -> T {
    let zero = mk0(m, NAT, 0);
    let nil = mk0(m, LIST, 0);
    let params = mk1(m, LIST, 0, u);
    let ix = mk1(m, LIST, 0, nat);
    let indices = mk1(m, LIST, 0, ix);
    let empty_target = mk1(m, LIST, 0, z);
    let empty = mk5(m, LIST, 0, nil, empty_target, zero, nil, nil);
    // External scope is A, n, x. The recursive field does not bind here.
    let prev = mk0(m, BVAR, 1);
    let elem = mk1(m, LIST, 0, prev);
    let tail_index = mk1(m, LIST, 0, prev);
    let tail = mk2(m, LIST, 1, nil, tail_index);
    let fields = mk3(m, LIST, 0, ix, elem, tail);
    let succ = mk1(m, CON, N * PAIR + 1, prev);
    let target = mk1(m, LIST, 0, succ);
    let cons = mk5(m, LIST, 0, fields, target, zero, nil, nil);
    let cs = mk2(m, LIST, 0, empty, cons);
    let raw = mk5(m, LIST, VEC, zero, u, params, indices, cs);
    let row = derive::data(m, raw);
    declare::data(m, g, row);
    globals::store_row(&mut g.pages, globals::key(DATA, VEC), row);
    mk1(m, DATA, VEC * PAIR, nil)
}

fn lam(m: &mut M, n: usize, mut t: T) -> T {
    for _ in 0..n {
        t = mk1(m, LAM, 0, t);
    }
    t
}

fn rec(m: &mut M, id: u64, level: u64) -> T {
    let l = mk0(m, LEVEL, level);
    let ls = mk1(m, LIST, 0, l);
    mk1(m, ELIM, id * PAIR, ls)
}

pub(super) fn exercise(m: &mut M, cx: T, u: T) {
    let g = &mut G {
        draft: none(),
        stage: 0,
        pages: vec![],
    };
    let nat = datatype(m, g, N, u, true);
    let bit = datatype(m, g, B, u, false);
    let z = mk0(m, CON, N * PAIR);
    let one = mk1(m, CON, N * PAIR + 1, z);
    let two = mk1(m, CON, N * PAIR + 1, one);
    let low = mk0(m, CON, B * PAIR);
    let high = mk0(m, CON, B * PAIR + 1);
    let vec = vector(m, g, u, nat, z);
    let nil = mk0(m, CON, VEC * PAIR);
    let singleton = mk3(m, CON, VEC * PAIR + 1, z, low, nil);
    let pair = mk3(m, CON, VEC * PAIR + 1, one, high, singleton);
    let x = mk0(m, BVAR, 0);
    let y = mk0(m, BVAR, 1);
    let a = mk0(m, BVAR, 2);
    let n = mk0(m, BVAR, 3);
    let r = rec(m, VEC, 0);
    let xs = node(m, APP, 0, &[vec, y, x]);
    let vty = node(m, APP, 0, &[vec, a, y]);
    let mut defs = vec![];
    for copy in [false, true] {
        let param = mk0(m, BVAR, 4);
        let mot = mk3(m, APP, 0, vec, param, y);
        let p = lam(m, 2, if copy { mot } else { nat });
        let action = if copy {
            mk3(m, CON, VEC * PAIR + 1, n, a, x)
        } else {
            mk1(m, CON, N * PAIR + 1, x)
        };
        let step = lam(m, 4, action);
        let prefix = mk5(m, CASES, 0, r, a, p, if copy { nil } else { z }, step);
        let t = mk3(m, APP, 0, prefix, y, x);
        let body = lam(m, 3, t);
        let ty = mk2(m, PI, 0, xs, if copy { vty } else { nat });
        let ty = mk2(m, PI, 0, nat, ty);
        let ty = mk2(m, PI, 0, u, ty);
        let f = define(m, g, cx, if copy { 16 } else { 15 }, ty, body);
        defs.push((f, body));
    }
    let rows = [(DATA, N), (DATA, B), (DATA, VEC), (DEF, 15), (DEF, 16)];
    // λ n xs ys v. v, changing the element type and the neutral
    // length index independently. Keep proposed rows out of the globals.
    let mut trials = vec![];
    for bits in 0..8 {
        let domain = mk3(m, APP, 0, vec, bit, x);
        let other = mk3(m, APP, 0, vec, bit, y);
        let left = mk4(
            m,
            APP,
            0,
            defs[0].0,
            bit,
            a,
            if bits & 4 == 0 { y } else { x },
        );
        let right = mk4(
            m,
            APP,
            0,
            defs[0].0,
            bit,
            n,
            if bits & 1 == 0 { a } else { y },
        );
        let source = mk3(m, APP, 0, vec, if bits & 4 == 0 { bit } else { nat }, left);
        let target = mk3(m, APP, 0, vec, if bits & 2 == 0 { bit } else { nat }, right);
        let ty = mk2(m, PI, 0, source, target);
        let ty = mk2(m, PI, 0, other, ty);
        let ty = mk2(m, PI, 0, domain, ty);
        let ty = mk2(m, PI, 0, nat, ty);
        let body = lam(m, 4, x);
        let row = mk3(m, LIST, 0, ty, body, none());
        trials.push(row);
    }
    if let Some(arg) = std::env::args().nth(2) {
        use std::panic::{AssertUnwindSafe, catch_unwind, resume_unwind};
        let row = trials[arg.parse::<usize>().unwrap()];
        let ok = match catch_unwind(AssertUnwindSafe(|| {
            check::definition(m, g, cx, kid(row, 0), kid(row, 1))
        })) {
            Ok(()) => true,
            Err(e)
                if matches!(
                    e.downcast_ref::<advice::Stop>(),
                    Some(advice::Stop::No(TYPE_MISMATCH))
                ) =>
            {
                false
            }
            Err(e) => resume_unwind(e),
        };
        println!("{ok}");
        return;
    }
    for (i, t) in trials.into_iter().enumerate() {
        let (fields, table) = export(g, t, &rows);
        println!("[\"trial{i}\",{},{fields:?},{table:?},[]]", store::word(t));
    }
    for level in [0, 1, 3] {
        let recursor = rec(m, VEC, level);
        let mut s = scope::scope_of(m, none(), none());
        let inferred = check::infer(m, g, cx, &mut s, recursor);
        scope::end_scope(m, s);
        let mut nf = vec![];
        print_nf(m, g, cx, inferred, 0, &mut nf);
        println!("[\"type\",{level},{nf:?}]");
    }
    let mut roots = vec![("length", defs[0].1), ("rebuild", defs[1].1)];
    for (i, (f, _)) in defs.iter().enumerate() {
        let closed = mk4(m, APP, 0, *f, bit, two, pair);
        let result = mk3(m, APP, 0, vec, bit, two);
        check::definition(m, g, cx, if i == 0 { nat } else { result }, closed);
        roots.push((if i == 0 { "count" } else { "copied" }, closed));
        let shifted = mk3(m, CON, VEC * PAIR + 1, y, low, x);
        let succ = mk1(m, CON, N * PAIR + 1, y);
        let partial = mk4(m, APP, 0, *f, bit, succ, shifted);
        let partial = lam(m, 2, partial);
        let domain = mk3(m, APP, 0, vec, bit, x);
        let target = mk3(m, APP, 0, vec, bit, succ);
        let ty = mk2(m, PI, 0, domain, if i == 0 { nat } else { target });
        let ty = mk2(m, PI, 0, nat, ty);
        check::definition(m, g, cx, ty, partial);
        roots.push((if i == 0 { "countMore" } else { "copyMore" }, partial));
    }
    // A blocked Nat elimination as the scrutinee of a Bit elimination.
    let nr = rec(m, N, 0);
    let br = rec(m, B, 1);
    let p = lam(m, 1, bit);
    let step = lam(m, 2, high);
    let inner = mk5(m, APP, 0, nr, p, low, step, x);
    let q = lam(m, 1, u);
    let outer = mk5(m, APP, 0, br, q, nat, bit, inner);
    let nested = lam(m, 1, outer);
    let ty = mk2(m, PI, 0, nat, u);
    check::definition(m, g, cx, ty, nested);
    roots.push(("nested", nested));
    // The neutral scrutinee itself has an argument and the result
    // of the blocked elimination has a further argument.
    let br = rec(m, B, 0);
    let arrow = mk2(m, PI, 0, nat, nat);
    let pred = lam(m, 1, arrow);
    let id = lam(m, 1, x);
    let zero = lam(m, 1, z);
    let on = app(m, x, z);
    let stuck = mk5(m, APP, 0, br, pred, id, zero, on);
    let applied = app(m, stuck, one);
    let applied = lam(m, 1, applied);
    let domain = mk2(m, PI, 0, nat, bit);
    let ty = mk2(m, PI, 0, domain, nat);
    check::definition(m, g, cx, ty, applied);
    roots.push(("applied", applied));
    // Instantiate A with another vector type and recurse on the outer vector.
    let element = mk3(m, APP, 0, vec, bit, two);
    let matrix = mk3(m, CON, VEC * PAIR + 1, z, pair, nil);
    let copied = mk4(m, APP, 0, defs[1].0, element, one, matrix);
    let ty = mk3(m, APP, 0, vec, element, one);
    check::definition(m, g, cx, ty, copied);
    roots.push(("matrix", copied));
    for (name, t) in roots {
        runtime::emit(m, g, cx, name, t, 0, &rows);
    }
    // Real open closures, capturing both n and xs, with unused intervening slots.
    for (name, gap) in [("captured", 0), ("wide", 64)] {
        let mut s = scope::scope_of(m, none(), none());
        let len = scope::assume(m, cx, &mut s, nat, nat);
        for _ in 0..gap {
            scope::assume(m, cx, &mut s, nat, nat);
        }
        let ty = mk3(m, APP, 0, vec, bit, len);
        scope::assume(m, cx, &mut s, ty, ty);
        let pred = mk0(m, BVAR, gap + 1);
        let t = mk4(m, APP, 0, defs[0].0, bit, pred, x);
        check::check(m, g, cx, &mut s, t, nat);
        let root = close(m, &s.terms, t);
        assert_eq!(tag(root), if gap == 0 { CLO } else { WCLO });
        if gap != 0 {
            assert_eq!(aux(root), 1);
        }
        runtime::emit(m, g, cx, name, root, s.next, &rows);
        scope::end_scope(m, s);
    }
}
