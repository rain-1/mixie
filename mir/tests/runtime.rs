use super::*;
use antt_proved_kernel::{conv, declare, derive, globals};

const NAT_ID: u64 = 3;
const BIT_ID: u64 = 6;

pub(super) fn datatype(m: &mut M, g: &mut G, id: u64, u: T, recursive: bool) -> T {
    let zero = mk0(m, NAT, 0);
    let nil = mk0(m, LIST, 0);
    let indices = mk1(m, LIST, 0, nil);
    let first = mk5(m, LIST, 0, nil, nil, zero, nil, nil);
    let field = mk2(m, LIST, 1, nil, nil);
    let fields = if recursive {
        mk1(m, LIST, 0, field)
    } else {
        nil
    };
    let second = mk5(m, LIST, 0, fields, nil, zero, nil, nil);
    let constructors = mk2(m, LIST, 0, first, second);
    let raw = mk5(m, LIST, id, zero, u, nil, indices, constructors);
    let row = derive::data(m, raw);
    declare::data(m, g, row);
    globals::store_row(&mut g.pages, globals::key(DATA, id), row);
    mk1(m, DATA, id * PAIR, nil)
}

pub(super) fn define(m: &mut M, g: &mut G, cx: T, id: u64, ty: T, body: T) -> T {
    check::definition(m, g, cx, ty, body);
    let row = mk3(m, LIST, 0, ty, body, none());
    globals::store_row(&mut g.pages, globals::key(DEF, id), row);
    let nil = mk0(m, LIST, 0);
    mk1(m, DEF, id, nil)
}

fn cases(m: &mut M, id: u64, ty: T, a: T, b: T) -> T {
    let l = mk0(m, LEVEL, 0);
    let ls = mk1(m, LIST, 0, l);
    let rec = mk1(m, ELIM, id * PAIR, ls);
    let motive = mk1(m, LAM, 0, ty);
    mk4(m, CASES, 0, rec, motive, a, b)
}

pub(super) fn export(g: &G, root: T, rows: &[(u8, u64)]) -> (Vec<[u64; 2]>, Vec<[u64; 2]>) {
    let mut snap = Snapshot::default();
    snap.visit(root);
    let mut table = vec![];
    for &(kind, id) in rows {
        if kind == DEF {
            assert!(is_none(globals::find(g, APP, id)));
        }
        let row = globals::find(g, kind, id);
        assert!(!is_none(row));
        snap.visit(row);
        table.push([(1u64 << 48) + globals::key(kind, id), store::word(row)]);
    }
    (
        snap.fields.into_iter().map(|(a, b)| [a, b]).collect(),
        table,
    )
}

// Each possibly failing kernel invocation owns a fresh process. Only
// a constructor with an unexpected family counts as a negative example.
fn trial(m: &mut M, g: &mut G, cx: T, ty: T, body: T, rows: &[(u8, u64)]) {
    use std::panic::{AssertUnwindSafe, catch_unwind, resume_unwind};
    let row = mk3(m, LIST, 0, ty, body, none());
    let (fields, mut table) = export(g, row, rows);
    table.push([(1u64 << 48) + globals::key(DEF, 12), store::word(row)]);
    let accepted = match catch_unwind(AssertUnwindSafe(|| check::definition(m, g, cx, ty, body))) {
        Ok(()) => true,
        Err(e)
            if matches!(
                e.downcast_ref::<advice::Stop>(),
                Some(advice::Stop::No(EXPECTED_DATA_TYPE))
            ) =>
        {
            false
        }
        Err(e) => resume_unwind(e),
    };
    println!("[{accepted},{fields:?},{table:?}]");
}

pub(super) fn emit(m: &mut M, g: &G, cx: T, name: &str, root: T, depth: u64, rows: &[(u8, u64)]) {
    let (fields, table) = export(g, root, rows);
    let mut nf = vec![];
    let v = if is_closure(root) {
        root
    } else {
        at_levels(m, none(), root)
    };
    print_nf(m, g, cx, v, depth, &mut nf);
    println!(
        "[{name:?},{},{fields:?},{table:?},{nf:?}]",
        store::word(root)
    );
}

pub(super) fn exercise(m: &mut M, cx: T, u: T) {
    let g = &mut G {
        draft: none(),
        stage: 0,
        pages: vec![],
    };
    let nat = datatype(m, g, NAT_ID, u, true);
    let bit = datatype(m, g, BIT_ID, u, false);
    if std::env::args().nth(2).as_deref() == Some("types") {
        let mut s = scope::scope_of(m, none(), none());
        for id in [NAT_ID, BIT_ID] {
            for level in [0, 1, 3] {
                let l = mk0(m, LEVEL, level);
                let ls = mk1(m, LIST, 0, l);
                let rec = mk1(m, ELIM, id * PAIR, ls);
                let inferred = check::infer(m, g, cx, &mut s, rec);
                let mut nf = vec![];
                print_nf(m, g, cx, inferred, 0, &mut nf);
                println!("[{id},{level},{nf:?}]");
            }
        }
        scope::end_scope(m, s);
        return;
    }
    let z = mk0(m, CON, NAT_ID * PAIR);
    let one = mk1(m, CON, NAT_ID * PAIR + 1, z);
    let two = mk1(m, CON, NAT_ID * PAIR + 1, one);
    let three = mk1(m, CON, NAT_ID * PAIR + 1, two);
    let lo = mk0(m, CON, BIT_ID * PAIR);
    let hi = mk0(m, CON, BIT_ID * PAIR + 1);
    let x = mk0(m, BVAR, 0);
    let y = mk0(m, BVAR, 1);
    let switch = cases(m, BIT_ID, bit, hi, lo);
    let flip = app(m, switch, x);
    let flip = mk1(m, LAM, 0, flip);
    let ty = mk2(m, PI, 0, bit, bit);
    let invert = define(m, g, cx, 7, ty, flip);
    let ih = app(m, invert, x);
    let a = mk1(m, LAM, 0, ih);
    let step = mk1(m, LAM, 0, a);
    let count = cases(m, NAT_ID, bit, lo, step);
    let value = app(m, count, x);
    let body = mk1(m, LAM, 0, value);
    let ty = mk2(m, PI, 0, nat, bit);
    let odd = define(m, g, cx, 8, ty, body);
    let call = app(m, odd, x);
    let other = app(m, invert, call);
    let body = mk1(m, LAM, 0, other);
    let even = define(m, g, cx, 9, ty, body);
    // choose n = Bit.elim (λ _. Type 0) Nat Bit (odd n).
    let high = level::succ(m, u);
    let list = mk1(m, LIST, 0, kid(kid(high, 0), 0));
    let elim = mk1(m, ELIM, BIT_ID * PAIR, list);
    let motive = mk1(m, LAM, 0, u);
    // Three bits select the motive order, low method and high method.
    let candidate = std::env::args().nth(2).map(|s| s.parse::<u8>().unwrap());
    let bits = candidate.unwrap_or(1);
    assert!(bits < 8);
    let (left, right) = if bits & 4 == 0 {
        (nat, bit)
    } else {
        (bit, nat)
    };
    let select = node(m, APP, 0, &[elim, motive, left, right, call]);
    let body = mk1(m, LAM, 0, select);
    let ty = mk2(m, PI, 0, nat, u);
    let choose = define(m, g, cx, 10, ty, body);
    let roots = [
        (DATA, NAT_ID),
        (DATA, BIT_ID),
        (DEF, 7),
        (DEF, 8),
        (DEF, 10),
    ];
    // witness n : choose n. The motive itself eliminates the bit
    // to compute the type expected of each of the two branches.
    let result_ty = node(m, APP, 0, &[elim, motive, left, right, x]);
    let first = if bits & 2 == 0 { z } else { lo };
    let second = if bits & 1 == 0 { z } else { lo };
    let branches = cases(m, BIT_ID, result_ty, first, second);
    let value = app(m, branches, call);
    let witness_body = mk1(m, LAM, 0, value);
    let target = app(m, choose, x);
    let ty_witness = mk2(m, PI, 0, nat, target);
    if candidate.is_some() {
        return trial(m, g, cx, ty_witness, witness_body, &roots);
    }
    for (name, n) in [("pickTwo", two), ("pickThree", three)] {
        let t = app(m, choose, x);
        let mut env = empty(m, none());
        bind(&mut env, n);
        let root = close(m, &env, t);
        leave(m, env);
        let term = if same(n, two) { z } else { lo };
        let ty = app(m, choose, n);
        check::definition(m, g, cx, ty, term);
        emit(m, g, cx, name, root, 0, &roots);
        for (i, expected) in [nat, bit].into_iter().enumerate() {
            let yes = conv::conv_ty(m, g, cx, root, expected);
            println!("[\"conv\",{name:?},{i},{yes}]");
        }
    }
    // Double returns nested constructors, forcing the recursive
    // hypothesis under two layers of CON during readback.
    let successor = mk1(m, CON, NAT_ID * PAIR + 1, x);
    let twice = mk1(m, CON, NAT_ID * PAIR + 1, successor);
    let inner = mk1(m, LAM, 0, twice);
    let step = mk1(m, LAM, 0, inner);
    let fold = cases(m, NAT_ID, nat, z, step);
    let body = app(m, fold, x);
    let body = mk1(m, LAM, 0, body);
    let ty_double = mk2(m, PI, 0, nat, nat);
    let double = define(m, g, cx, 11, ty_double, body);
    let text = app(m, double, x);
    let mut env = empty(m, none());
    bind(&mut env, two);
    let root = close(m, &env, text);
    leave(m, env);
    emit(m, g, cx, "doubleTwo", root, 0, &[(DATA, NAT_ID), (DEF, 11)]);

    let witness = define(m, g, cx, 12, ty_witness, witness_body);
    let text = app(m, witness, x);
    let mut witness_rows = roots.to_vec();
    witness_rows.push((DEF, 12));
    for (name, n) in [("witnessTwo", two), ("witnessThree", three)] {
        let mut env = empty(m, none());
        bind(&mut env, n);
        let root = close(m, &env, text);
        leave(m, env);
        emit(m, g, cx, name, root, 0, &witness_rows);
    }
    let all = [(DATA, NAT_ID), (DATA, BIT_ID), (DEF, 7), (DEF, 8), (DEF, 9)];
    for (name, f) in [("odd", odd), ("even", even)] {
        let t = app(m, f, x);
        for (i, arg) in [z, one, two, three].into_iter().enumerate() {
            let closed = app(m, f, arg);
            check::definition(m, g, cx, bit, closed);
            let mut env = empty(m, none());
            bind(&mut env, arg);
            let root = close(m, &env, t);
            leave(m, env);
            emit(m, g, cx, &format!("{name}{i}"), root, 0, &all);
        }
    }
    for (name, gap) in [("compact", 0), ("sparse", 65)] {
        let mut env = empty(m, none());
        let f = fvar(m, 23, ty);
        bind(&mut env, f);
        for _ in 0..gap {
            bind(&mut env, z);
        }
        let fun = mk0(m, BVAR, gap + 1);
        let b = app(m, fun, x);
        let text = mk1(m, LAM, 0, b);
        let root = close(m, &env, text);
        leave(m, env);
        emit(m, g, cx, name, root, 24, &[]);
    }
    // More than 64 loose variables forces dense WCLO. The discarded
    // argument still contributes to the closure's loose-variable set.
    let mut dense = scope::scope_of(m, none(), none());
    let mut ft = nat;
    for _ in 0..64 {
        ft = mk2(m, PI, 0, nat, ft);
    }
    scope::assume(m, cx, &mut dense, ft, ft);
    let mut args = vec![mk0(m, BVAR, 64)];
    for i in 0..64 {
        scope::assume(m, cx, &mut dense, nat, nat);
        args.push(mk0(m, BVAR, i));
    }
    let many = node(m, APP, 0, &args);
    let take = mk1(m, LAM, 0, y);
    let ty = mk2(m, PI, 0, nat, nat);
    let take = mk2(m, THE, 0, ty, take);
    let term = app(m, take, many);
    check::check(m, g, cx, &mut dense, term, nat);
    let dense_root = close(m, &dense.terms, term);
    assert_eq!((tag(dense_root), aux(dense_root)), (WCLO, 0));
    emit(m, g, cx, "dense", dense_root, 65, &[(DATA, NAT_ID)]);
    scope::end_scope(m, dense);
    let mut env = empty(m, none());
    let id = mk1(m, LAM, 0, x);
    bind(&mut env, id);
    let body = app(m, y, x);
    let text = mk1(m, LAM, 0, body);
    let root = close(m, &env, text);
    leave(m, env);
    emit(m, g, cx, "suspended", root, 0, &[]);
}
