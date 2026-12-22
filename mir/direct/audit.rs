// Second projection, from rustc's typed terminators, without parsing text.
// Compare all statements and all parts of calls except the function item.
use super::{Body, Immutable, Index, Local, LocalDefId, Term, TyCtxt};
use rustc_middle::mir::UnwindAction;
use std::fmt::Write;
use std::{env, fs, path::PathBuf};

fn exit(ix: &Index, mode: Option<Local>, term: &Term<'_>) -> String {
    match term {
        Term::Goto { target } => format!("(jump {})", target.index()),
        Term::Return => "ret".into(),
        Term::UnwindResume => "resume".into(),
        Term::SwitchInt { discr, targets } => {
            if mode.is_some() && discr.place().and_then(|p| p.as_local()) == mode {
                let (k, lo, hi) = targets.as_static_if().expect("expected one Boolean test");
                assert_eq!(k, 0);
                return format!("(branch {} {})", lo.index(), hi.index());
            }
            let arms = targets
                .iter()
                .map(|(k, j)| format!("({k}, {})", j.index()))
                .collect::<Vec<_>>()
                .join(", ");
            format!("(switch [ {arms} ] {})", targets.otherwise().index())
        }
        Term::Call {
            func,
            args,
            target,
            unwind,
            ..
        } => {
            let Some((id, _)) = func.const_fn_def() else {
                return "other".into();
            };
            let Some(callee) = id.as_local() else {
                return "other".into();
            };
            let (base, tag) = match ix.versions.get(&callee) {
                Some(&(origin, b)) => (origin, format!("(some {b})")),
                None => (callee, "none".into()),
            };
            let Some(index) = ix.order.get(&base) else {
                return "other".into();
            };
            let mut input = "dynamic".to_owned();
            if let Some((slot, _)) = ix.targets.get(&base) {
                let operand = &args[*slot].node;
                if let Some(b) = operand.constant().and_then(|o| o.const_.try_to_bool()) {
                    input = format!("(fixed {b})");
                } else if mode.is_some() && operand.place().and_then(|p| p.as_local()) == mode {
                    input = "inherit".into();
                }
            }
            let ret = target.expect("missing return edge").index();
            let cleanup = match unwind {
                UnwindAction::Continue => "none".into(),
                UnwindAction::Cleanup(bb) => format!("(some {})", bb.index()),
                _ => panic!("unsupported internal unwind"),
            };
            format!("(call {index} {input} {tag} {ret} {cleanup})")
        }
        _ => "other".into(),
    }
}

fn compare<'tcx>(old: &Term<'tcx>, new: &Term<'tcx>, a: &str, b: &str) {
    if old == new {
        return;
    }
    if a.starts_with("(branch ") && b.starts_with("(jump ") {
        return; // the successor must pass the AnTT equality
    }
    assert!(a.starts_with("(call ") && b.starts_with("(call "));
    let mut restored = new.clone();
    if let (Term::Call { func, .. }, Term::Call { func: dst, .. }) = (old, &mut restored) {
        *dst = func.clone();
    }
    assert_eq!(
        old, &restored,
        "call argument, destination or continuation changed"
    );
}

pub(super) fn check<'tcx>(
    tcx: TyCtxt<'tcx>,
    ix: &Index,
    id: LocalDefId,
    source: &Body<'tcx>,
    emitted: &Body<'tcx>,
) {
    let base = ix.versions.get(&id).map_or(id, |p| p.0);
    assert!(ix.order.contains_key(&base));
    let mode = ix.targets.get(&base).map(|p| Local::from_usize(p.0 + 1));
    if let Some(local) = mode {
        use rustc_middle::mir::visit::Visitor;
        Immutable(local).visit_body(emitted);
    }
    let mut before = String::new();
    let mut after = String::new();
    assert_eq!(source.basic_blocks.len(), emitted.basic_blocks.len());
    for (bb, old) in source.basic_blocks.iter_enumerated() {
        let new = &emitted.basic_blocks[bb];
        assert_eq!(old.is_cleanup, new.is_cleanup);
        assert!(
            old.statements
                .iter()
                .map(|s| &s.kind)
                .eq(new.statements.iter().map(|s| &s.kind))
        );
        let a = &old.terminator().kind;
        let b = &new.terminator().kind;
        let first = exit(ix, mode, a);
        let last = exit(ix, mode, b);
        compare(a, b, &first, &last);
        writeln!(before, "{first}").unwrap();
        writeln!(after, "{last}").unwrap();
    }
    let dir = PathBuf::from(env::var_os("MIXIE_WORK").unwrap()).join("typed");
    let name = tcx.def_path_str(id.to_def_id()).replace("::", ".");
    if base == id {
        super::raw::write(tcx, ix, id, source, "input");
        fs::write(dir.join(format!("input.{name}")), before).unwrap();
    }
    super::raw::write(tcx, ix, id, emitted, "output");
    fs::write(dir.join(format!("output.{name}")), after).unwrap();
}
