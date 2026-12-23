use antt_proved_kernel::{advice::Stop, chars::all_scalar, tag::INVALID_LITERAL};
use std::panic::{catch_unwind, resume_unwind};

mod residual;

fn compare(first: u64, second: u64) -> bool {
    let input = vec![first, second];
    let original = match catch_unwind(|| all_scalar(&input)) {
        Ok(()) => true,
        Err(payload) => match payload.downcast::<Stop>() {
            Ok(stop) if matches!(*stop, Stop::No(INVALID_LITERAL)) => false,
            Ok(other) => resume_unwind(other),
            Err(other) => resume_unwind(other),
        },
    };
    assert_eq!(original, residual::check(first, second), "input {input:?}");
    original
}

fn next(state: &mut u64) -> u64 {
    *state ^= *state << 13;
    *state ^= *state >> 7;
    *state ^= *state << 17;
    *state
}

fn main() {
    assert_eq!(INVALID_LITERAL, 19);
    let boundary = [0, 1, 55294, 55295, 55296, 55297, 57342, 57343, 57344,
                    57345, 1114110, 1114111, 1114112, 1114113, u64::MAX - 1, u64::MAX];
    let mut accepted = 0;
    let mut rejected = 0;
    let mut count = |first, second| {
        if compare(first, second) {
            accepted += 1;
        } else {
            rejected += 1;
        }
    };
    for first in boundary {
        for second in boundary {
            count(first, second);
        }
    }
    // Cover every Unicode code point in both positions, including surrogates.
    for word in 0..=0x10ffff {
        count(word, 0x10ffff);
        count(0x10ffff, word);
    }
    let mut state = 0x89ab_cdef_0123_4567;
    for _ in 0..10_000 {
        let arbitrary = next(&mut state);
        let near_unicode = next(&mut state) % 0x120000;
        count(arbitrary, near_unicode);
        count(near_unicode, arbitrary);
        count(near_unicode, next(&mut state) % 0x120000);
    }
    assert!(accepted > 0 && rejected > 0);
    println!("Original/residual agreement: {accepted} accepts, {rejected} InvalidLiteral refusals");
}
