// No LTO. All three entry points are called through the same ABI.
#define _POSIX_C_SOURCE 200809L
#include "vm.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

extern W reference(W *, W, W);
static W interpreted(W *mem, W x, W y) { return interpret(program, 0, mem, x, y); }
typedef W (*Fn)(W *, W, W);
static Fn paths[] = {interpreted, compiled, reference};
static W rng = UINT64_C(0xb7e151628aed2a6b);
static W next(void) {
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return rng;
}

enum { BATCH = 64, CASES = 512 };
typedef struct { W x, y, mem[256]; } Input;
static Input data[BATCH], work[BATCH];
static volatile W sink;

static void prepare(Input *in, int test) {
    W x = next(), y = next();
    for (int j = 0; j < 256; ++j) in->mem[j] = next();
    if (test >= 0 && test < 4) {
        const W edge[] = {0, 1, 2, UINT64_MAX};
        x = edge[test];
        y = test == 0 ? 0 : edge[3-test];
    }
#if defined(FACTORIAL)
    x %= 33;
#elif defined(FIBONACCI)
    x = test < 0 ? 12 + x%5 : x%19;
#elif defined(SUM)
    x = test < 0 ? 128 + x%129 : x%514;
#elif defined(SORT)
    x = test < 0 ? 32 + x%33 : x%257;
    if (test == 5) memset(in->mem, 0, sizeof(in->mem));
#elif defined(BYTECODE)
    x = 2 * (test < 0 ? 64 + x%65 : x%129);
    for (int i = 0; i < 256; i += 2) in->mem[i] %= 3;
#endif
    in->x = x; in->y = y;
}

static W ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
    return (W)t.tv_sec * 1000000000 + t.tv_nsec;
}

static double measure(Fn fn) {
    W digest = 0, total = 0, count = 0;
    // Keep input generation and restoration out of the timed interval.
    do {
#if defined(SORT)
        memcpy(work, data, sizeof(data));
#endif
        W start = ns();
        for (int i = 0; i < BATCH; ++i)
            digest += fn(work[i].mem, work[i].x, work[i].y);
        total += ns() - start;
        count += BATCH;
    } while (total < 12000000);
    sink = digest;
    return (double)total / count;
}

int main(void) {
    for (int i = 0; i < CASES; ++i) {
        Input in, trial;
        prepare(&in, i);
        Input expected = in;
        W result = reference(expected.mem, in.x, in.y);
        for (int j = 0; j < 2; ++j) {
            trial = in;
            W actual = paths[j](trial.mem, trial.x, trial.y);
            if (actual != result || memcmp(trial.mem, expected.mem, sizeof(trial.mem))) {
                fprintf(stderr, "mismatch on case %d, path %d\n", i, j);
                return 1;
            }
        }
    }
    for (int i = 0; i < BATCH; ++i) prepare(&data[i], -1);
    memcpy(work, data, sizeof(data));
    printf("%d\n", CASES);
    for (int round = 0; round < 8; ++round) {
        double times[3];
        for (int i = 0; i < 3; ++i) {
            int k = (round+i) % 3;
            times[k] = measure(paths[k]);
        }
        if (round) printf("%.4f %.4f %.4f\n", times[0], times[1], times[2]);
    }
    return 0;
}
