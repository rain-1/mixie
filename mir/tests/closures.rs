// Snapshot the proved kernel's real terms and closure captures for a
// differential test. All pointers stay inside the lifetime of one heap.
use antt_proved_kernel::{check, cof, conv, level, prelude::*, scope};
use antt_proved_store as store;

#[derive(Default)]
struct Nodes {
    tags: Vec<u8>,
    left: Vec<usize>,
    right: Vec<u64>,
}

impl Nodes {
    fn emit(&mut self, t: T) -> usize {
        let i = self.tags.len();
        self.tags.push(tag(t));
        self.left.push(0);
        self.right.push(0);
        match tag(t) {
            BVAR => self.right[i] = aux(t),
            APP => {
                assert_eq!(len(t), 2);
                self.left[i] = self.emit(kid(t, 0));
                self.right[i] = self.emit(kid(t, 1)) as u64;
            }
            _ => panic!("outside the binary neutral fragment"),
        }
        i
    }
}

fn local(v: T) -> u64 {
    assert_eq!(tag(v), FVAR);
    aux(v)
}

fn snapshot(m: &mut M, gap: usize) {
    let g = G {
        draft: none(),
        stage: 0,
        pages: vec![],
    };
    let cx = cof::outermost(m);
    let mut s = scope::scope_of(m, none(), none());
    let u = level::zero(m);
    let i = scope::assume(m, cx, &mut s, u, u);
    let family = mk2(m, PI, 0, i, u);
    let other = scope::assume(m, cx, &mut s, family, family);
    let head = scope::assume(m, cx, &mut s, family, family);
    for _ in 0..gap {
        scope::assume(m, cx, &mut s, u, u);
    }

    // I, G, F, ..., f : (i : I) → F i, x, y. Force both compact
    // and wide closures by moving F across the 64-bit mask boundary.
    let dom = mk0(m, BVAR, (gap + 2) as u64);
    let fun = mk0(m, BVAR, (gap + 1) as u64);
    let bound = mk0(m, BVAR, 0);
    let body = app(m, fun, bound);
    let ty = mk2(m, PI, 0, dom, body);
    check::sort_of(m, &g, cx, &mut s, ty);
    let closure = close(m, &s.terms, ty);
    assert_eq!(tag(closure), if gap + 3 <= 64 { CLO } else { WCLO });
    let domain = part(m, closure, 0);
    let saved: Vec<_> = (0..s.terms.vals.len())
        .map(|j| {
            let v = captured(closure, j);
            if is_none(v) { u64::MAX } else { local(v) }
        })
        .collect();
    assert_eq!(saved[gap], local(head));
    scope::assume(m, cx, &mut s, closure, closure);
    scope::assume(m, cx, &mut s, i, i);
    scope::assume(m, cx, &mut s, i, i);
    let current: Vec<_> = s.terms.vals.iter().rev().copied().map(local).collect();
    let types = [
        local(scope::type_of_index(&s, 0)),
        local(scope::type_of_index(&s, 1)),
    ];
    for arg in 0..2 {
        let f = mk0(m, BVAR, 2);
        let x = mk0(m, BVAR, arg);
        let term = app(m, f, x);
        let inferred = check::infer(m, &g, cx, &mut s, term);
        let opened = inst(m, closure, 1, lookup(&s.terms, arg as usize));
        assert!(conv::conv_ty(m, &g, cx, inferred, opened));
        for (k, expected) in [(gap + 3, head), (gap + 4, other)] {
            assert!(same(lookup(&s.terms, k), expected));
            for idx in 0..2 {
                let h = mk0(m, BVAR, k as u64);
                let a = mk0(m, BVAR, idx);
                let goal = app(m, h, a);
                let wanted = value(m, &s.terms, goal);
                let answer = conv::conv_ty(m, &g, cx, inferred, wanted);
                let mut ns = Nodes::default();
                let lhs = ns.emit(kid(text(closure), 1));
                let rhs = ns.emit(goal);
                println!(
                    "[{answer}, {:?}, {:?}, {:?}, {saved:?}, {current:?}, {types:?}, [{}, {arg}, {lhs}, {rhs}]]",
                    ns.tags,
                    ns.left,
                    ns.right,
                    local(domain)
                );
            }
        }
    }
    scope::end_scope(m, s);
}

fn main() {
    // SAFETY: snapshot exports only numbers. No reset or cross-heap handles.
    let (h, memo) = unsafe { store::new(false, advice::CELLED, 16 << 20) };
    let adv = advice::Advice {
        most: u64::MAX,
        until: u64::MAX,
        ..Default::default()
    };
    let mut m = M { h, memo, adv };
    for gap in [0, 1, 61, 62, 64, 100] {
        snapshot(&mut m, gap);
    }
}
