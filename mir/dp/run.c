#include "vm.h"
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

// Supply the length from argc so the loop never wraps the Words array.
int main(int argc, char **argv) {
    W mem[256] = {0};
    if (argc > 257) {
        fprintf(stderr, "Expected at most 256 signed integers\n");
        return 2;
    }
    for (int i = 1; i < argc; ++i) {
        char *end;
        errno = 0;
        intmax_t v = strtoimax(argv[i], &end, 10);
        if (errno || end == argv[i] || *end || v < INT64_MIN || v > INT64_MAX) {
            fprintf(stderr, "Expected a signed 64-bit integer\n");
            return 2;
        }
        mem[i-1] = (W)v;
    }
    W v = compiled(mem, argc-1, 0);
    if (v > INT64_MAX) printf("-%" PRIu64 "\n", (W)0 - v);
    else printf("%" PRIu64 "\n", v);
    return 0;
}
