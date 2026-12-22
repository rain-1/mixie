// Independent C implementations. Compile as a separate unit at the same flags.
#include "vm.h"

W reference(W *mem, W x, W y) {
#if defined(FACTORIAL)
    W p = 1;
    while (x > 1) p *= x--;
    return p;
#elif defined(FIBONACCI)
    if (x < 2) return x;
    return reference(mem, x-1, 0) + reference(mem, x-2, 0);
#elif defined(GCD)
    while (y) {
        W t = x % y;
        x = y;
        y = t;
    }
    return x;
#elif defined(POWER)
    W p = 1;
    while (y) {
        if (y & 1) p *= x;
        y >>= 1;
        x *= x;
    }
    return p;
#elif defined(SUM)
    W total = 0;
    for (W i = 0; i < x; ++i) total += mem[i & 255];
    return total;
#elif defined(SORT)
    for (W i = 1; i < x; ++i) {
        W key = mem[i], j = i;
        while (j && mem[j-1] > key) {
            mem[j] = mem[j-1];
            --j;
        }
        mem[j] = key;
    }
    return mem[0];
#elif defined(BYTECODE)
    for (W i = 0; i < x; i += 2) {
        W op = mem[i], value = mem[i+1];
        if (op == 0) y += value;
        else if (op == 1) y *= value;
        else y ^= value;
    }
    return y;
#else
#error Missing benchmark
#endif
}
