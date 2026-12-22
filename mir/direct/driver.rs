// The pinned AnTT compiler's optimized_mir provider, with Boolean polyvariance.
// This driver runs once, on antt-proved-kernel only. It never writes to the
// upstream checkout. Fresh private items supply DefIds, not implementations.
#![feature(rustc_private)]
extern crate rustc_driver;
extern crate rustc_hir;
extern crate rustc_interface;
extern crate rustc_middle;

use rustc_hir::def::DefKind;
use rustc_hir::def_id::LocalDefId;
use rustc_middle::mir::visit::{
    NonMutatingUseContext as Read, NonUseContext, PlaceContext, Visitor,
};
use rustc_middle::mir::{Body, Local, Location, MirSource, Operand, TerminatorKind as Term};
use rustc_middle::ty::TyCtxt;
use std::collections::HashMap;
use std::env;
use std::fs;
use std::path::PathBuf;
use std::sync::OnceLock;

mod audit;
mod raw;

type Provider = for<'tcx> fn(TyCtxt<'tcx>, LocalDefId) -> &'tcx Body<'tcx>;
static ORIGINAL: OnceLock<Provider> = OnceLock::new();
static INDEX: OnceLock<Index> = OnceLock::new();

struct Index {
    order: HashMap<LocalDefId, usize>,
    // base -> (zero-based slot in the call operands, both private items)
    targets: HashMap<LocalDefId, (usize, [LocalDefId; 2])>,
    versions: HashMap<LocalDefId, (LocalDefId, bool)>,
}

fn index(tcx: TyCtxt<'_>) -> Index {
    let ids: HashMap<_, _> = tcx
        .hir_body_owners()
        .filter(|&id| tcx.def_kind(id) == DefKind::Fn)
        .map(|id| (tcx.def_path_str(id.to_def_id()), id))
        .collect();
    let mut targets = HashMap::new();
    let mut versions = HashMap::new();
    let policy = fs::read_to_string(env::var_os("MIXIE_POLICY").unwrap()).unwrap();
    for line in policy.lines() {
        let (name, slot) = line.split_once(' ').unwrap();
        let base = *ids.get(name).unwrap_or_else(|| panic!("missing {name}"));
        let (module, leaf) = name.rsplit_once("::").unwrap();
        let variants = [0, 1].map(|bit| {
            let item = ids[&format!("{module}::mixie{bit}_{leaf}")];
            assert_eq!(tcx.generics_of(base).count(), 0);
            let signature = |def| {
                tcx.anonymize_bound_vars(tcx.fn_sig(def).instantiate_identity().skip_norm_wip())
            };
            assert_eq!(signature(base), signature(item), "ABI mismatch {name}");
            assert!(versions.insert(item, (base, bit == 1)).is_none());
            item
        });
        assert!(
            targets
                .insert(base, (slot.parse().unwrap(), variants))
                .is_none()
        );
    }
    let input = PathBuf::from(env::var_os("MIXIE_WORK").unwrap()).join("order");
    let order = fs::read_to_string(input)
        .unwrap()
        .lines()
        .enumerate()
        .map(|(i, name)| (ids[name], i))
        .collect();
    Index {
        order,
        targets,
        versions,
    }
}

// In particular reject writes, borrowing and taking the address. Copy/Move
// of this Boolean is the only supported use in executable MIR.
struct Immutable(Local);
impl<'tcx> Visitor<'tcx> for Immutable {
    fn visit_local(&mut self, local: Local, ctxt: PlaceContext, at: Location) {
        if local == self.0 {
            assert!(
                matches!(
                    ctxt,
                    PlaceContext::NonMutatingUse(Read::Copy | Read::Move)
                        | PlaceContext::NonUse(NonUseContext::VarDebugInfo)
                ),
                "mode may change or escape at {at:?}: {ctxt:?}"
            );
        }
    }
}

fn reads(op: &Operand<'_>, mode: Local) -> bool {
    op.place().and_then(|p| p.as_local()) == Some(mode)
}

fn specialize(tcx: TyCtxt<'_>, id: LocalDefId) -> &Body<'_> {
    let ix = INDEX.get_or_init(|| index(tcx));
    let version = ix.versions.get(&id).copied();
    let (source, fact) = if let Some((base, bit)) = version {
        // The original query has already redirected literal edges. Inherited
        // edges still go to the dynamic entry. Never request a callee body.
        let base_body = tcx.optimized_mir(base);
        let slot = ix.targets[&base].0;
        assert!(slot < base_body.arg_count);
        let mode = Local::from_usize(slot + 1);
        assert!(base_body.local_decls[mode].ty.is_bool());
        Immutable(mode).visit_body(base_body);
        (base_body, Some((mode, bit)))
    } else {
        (ORIGINAL.get().unwrap()(tcx, id), None)
    };
    let mut changes = Vec::new();
    for (bb, data) in source.basic_blocks.iter_enumerated() {
        let term = data.terminator();
        match &term.kind {
            Term::SwitchInt { discr, targets } => {
                if let Some((local, bit)) = fact
                    && reads(discr, local)
                {
                    let no = targets.target_for_value(0);
                    let yes = targets.target_for_value(1);
                    let target = targets.target_for_value(bit as u128);
                    changes.push((
                        bb,
                        Term::Goto { target },
                        format!("test {} {} {}", no.index(), yes.index(), target.index()),
                    ));
                }
            }
            Term::Call { func, args, .. } => {
                let Some((def, params)) = func.const_fn_def() else {
                    continue;
                };
                let Some(callee) = def.as_local() else {
                    continue;
                };
                let Some(&(slot, pair)) = ix.targets.get(&callee) else {
                    continue;
                };
                assert!(params.is_empty());
                let arg = &args[slot].node;
                let (kind, bit) =
                    if let Some(c) = arg.constant().and_then(|c| c.const_.try_to_bool()) {
                        ("literal", c)
                    } else if let Some((local, bit)) = fact
                        && reads(arg, local)
                    {
                        ("forward", bit)
                    } else {
                        continue;
                    };
                let chosen = pair[bit as usize];
                let mut next = term.kind.clone();
                let Term::Call { func: dest, .. } = &mut next else {
                    unreachable!()
                };
                *dest =
                    Operand::function_handle(tcx, chosen.to_def_id(), &[], term.source_info.span);
                changes.push((
                    bb,
                    next,
                    format!(
                        "{kind} {} {} {}",
                        bit as u8,
                        tcx.def_path_str(def),
                        tcx.def_path_str(chosen.to_def_id())
                    ),
                ));
            }
            _ => {}
        }
    }
    if fact.is_none() && changes.is_empty() {
        if ix.order.contains_key(&id) {
            audit::check(tcx, ix, id, source, source);
        }
        return source;
    }
    let mut body = source.clone();
    body.source = MirSource::item(id.to_def_id());
    let name = tcx.def_path_str(id.to_def_id());
    let mut trace = format!(
        "{} {} {}\n",
        name,
        fact.map_or(2, |f| f.1 as usize),
        body.basic_blocks.len()
    );
    for (bb, next, event) in changes {
        body.basic_blocks.as_mut()[bb].terminator_mut().kind = next;
        trace.push_str(&format!("{} {event}\n", bb.index()));
    }
    // Keep block indices stable. Codegen traverses reachable blocks.
    let folder = PathBuf::from(env::var_os("MIXIE_TRACE").unwrap());
    fs::write(folder.join(name.replace("::", ".")), trace).unwrap();
    audit::check(tcx, ix, id, source, &body);
    tcx.arena.alloc(body)
}

struct Driver;
impl rustc_driver::Callbacks for Driver {
    fn config(&mut self, config: &mut rustc_interface::interface::Config) {
        assert!(config.override_queries.is_none());
        config.override_queries = Some(|_, providers| {
            ORIGINAL.set(providers.queries.optimized_mir).unwrap();
            providers.queries.optimized_mir = specialize;
        });
    }
}
fn main() -> std::process::ExitCode {
    rustc_driver::catch_with_exit_code(|| {
        let args: Vec<_> = env::args().skip(1).collect();
        rustc_driver::run_compiler(&args, &mut Driver);
    })
}
