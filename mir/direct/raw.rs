// Serialize the control-relevant subset of optimized MIR. No recognition
// of mode switches, argument forwarding or specialized callees here.
use super::{Body, Index, Local, LocalDefId, Location, Operand, PlaceContext, Read, Term, TyCtxt};
use rustc_middle::mir::{UnwindAction, visit::Visitor};
use rustc_middle::ty::Ty;
use std::collections::{BTreeSet, HashMap};
use std::fmt::Write;
use std::sync::{LazyLock, Mutex};
use std::{env, fs, path::PathBuf};

// TyKind lives in this compiler invocation's interned type arena. Keep
// addresses private. The packer renumbers tokens in stable body order.
fn ty(t: Ty<'_>) -> String {
    if t.is_bool() {
        return "0".into();
    }
    static TYPES: LazyLock<Mutex<HashMap<usize, usize>>> = LazyLock::new(Default::default);
    let mut ids = TYPES.lock().unwrap();
    let next = ids.len() + 1;
    let id = ids
        .entry(std::ptr::from_ref(t.kind()).addr())
        .or_insert(next);
    format!("t{id}")
}

#[derive(Default)]
struct Access(BTreeSet<usize>);
impl<'tcx> Visitor<'tcx> for Access {
    fn visit_local(&mut self, local: Local, ctxt: PlaceContext, _: Location) {
        use rustc_middle::mir::visit::NonUseContext;
        match ctxt {
            PlaceContext::NonMutatingUse(Read::Copy | Read::Move)
            | PlaceContext::NonUse(NonUseContext::VarDebugInfo) => {}
            _ => {
                self.0.insert(local.index());
            }
        }
    }
}

fn list(xs: impl Iterator<Item = String>) -> String {
    format!("[{}]", xs.collect::<Vec<_>>().join(", "))
}

pub(super) fn write<'tcx>(
    tcx: TyCtxt<'tcx>,
    ix: &Index,
    id: LocalDefId,
    body: &Body<'tcx>,
    role: &str,
) {
    let locals = &body.local_decls;
    let mut access = Access::default();
    access.visit_body(body);
    let mut out = format!(
        "{} {} {} {}\n",
        id.local_def_index.index(),
        ty(body.return_ty()),
        list(body.args_iter().map(|l| ty(locals[l].ty))),
        list(access.0.iter().map(usize::to_string))
    );
    let operand = |op: &Operand<'tcx>| {
        let t = ty(op.ty(locals, tcx));
        if let Some(b) = op.constant().and_then(|c| c.const_.try_to_bool()) {
            assert_eq!(t, "0");
            return format!("(literal {b})");
        }
        if let Some(local) = op.place().and_then(|p| p.as_local()) {
            let kind = match op {
                Operand::Copy(_) => "copy",
                Operand::Move(_) => "move",
                _ => unreachable!(),
            };
            return format!("({kind} {} {t})", local.index());
        }
        format!("(computed {t})")
    };
    for block in body.basic_blocks.iter() {
        let line = match &block.terminator().kind {
            Term::Goto { target } => format!("(goto {})", target.index()),
            Term::Return => "returned".into(),
            Term::UnwindResume => "unwind".into(),
            Term::SwitchInt { discr, targets } => format!(
                "(switchInt {} {} {})",
                operand(discr),
                list(
                    targets
                        .iter()
                        .map(|(k, bb)| format!("({k}, {})", bb.index()))
                ),
                targets.otherwise().index()
            ),
            Term::Call {
                func,
                args,
                destination,
                target,
                unwind,
                ..
            } => {
                let local = func.const_fn_def().and_then(|(id, _)| id.as_local());
                if let Some(f) =
                    local.filter(|f| ix.order.contains_key(f) || ix.versions.contains_key(f))
                {
                    let cleanup = match unwind {
                        UnwindAction::Continue => "none".into(),
                        UnwindAction::Cleanup(bb) => format!("(some {})", bb.index()),
                        _ => panic!("unsupported unwind"),
                    };
                    format!(
                        "(invoke {} {} {} {} {cleanup})",
                        f.local_def_index.index(),
                        list(args.iter().map(|a| operand(&a.node))),
                        ty(destination.ty(locals, tcx).ty),
                        target.unwrap().index()
                    )
                } else {
                    "external".into()
                }
            }
            _ => "external".into(),
        };
        writeln!(out, "{line}").unwrap();
    }
    let dir = PathBuf::from(env::var_os("MIXIE_WORK").unwrap()).join("raw");
    let name = tcx.def_path_str(id.to_def_id()).replace("::", ".");
    fs::write(dir.join(format!("{role}.{name}")), out).unwrap();
}
