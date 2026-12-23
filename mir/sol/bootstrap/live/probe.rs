// Diagnostic-only instrumentation for a disposable copy of the proved kernel.
use std::cell::RefCell;
use std::time::Instant;

pub const NAMES: [&str; 16] = [
    "normal.open", "normal.eager", "conversion", "conversion.opened",
    "lookup.local.zero", "lookup.local.other", "lookup.base.zero", "lookup.base.other",
    "literal.infer", "literal.load", "reduce.open", "reduce.eager",
    "head.open", "head.eager", "operation.lazy", "operation.strict",
];

#[derive(Default)]
struct Profile {
    calls: [u64; NAMES.len()],
    own_ns: [u128; NAMES.len()],
    children_ns: u128,
}

impl Profile {
    fn emit(&self) {
        for (i, name) in NAMES.iter().enumerate() {
            if self.calls[i] != 0 {
                eprintln!("LIVE_PROFILE {name} {} {}", self.calls[i], self.own_ns[i]);
            }
        }
    }
}

impl Drop for Profile {
    fn drop(&mut self) {
        self.emit();
    }
}

thread_local! {
    static PROFILE: RefCell<Profile> = RefCell::new(Profile::default());
}

pub fn flush() {
    PROFILE.with(|profile| drop(std::mem::take(&mut *profile.borrow_mut())));
}

pub struct Span {
    operation: usize,
    parent_children_ns: u128,
    start: Instant,
}

pub fn enter(operation: usize) -> Span {
    let parent_children_ns = PROFILE.with(|profile| {
        let mut profile = profile.borrow_mut();
        profile.calls[operation] += 1;
        std::mem::take(&mut profile.children_ns)
    });
    Span { operation, parent_children_ns, start: Instant::now() }
}

impl Drop for Span {
    fn drop(&mut self) {
        let elapsed_ns = self.start.elapsed().as_nanos();
        PROFILE.with(|profile| {
            let mut profile = profile.borrow_mut();
            profile.own_ns[self.operation] += elapsed_ns.saturating_sub(profile.children_ns);
            profile.children_ns = self.parent_children_ns + elapsed_ns;
        });
    }
}
