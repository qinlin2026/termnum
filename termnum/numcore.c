// numcore.c 底层运算 除零先返回0
#include "numcore.h"
#include <stdlib.h>

long long add_ll(long long a, long long b) { return a + b; }
long long sub_ll(long long a, long long b) { return a - b; }
long long mul_ll(long long a, long long b) { return a * b; }
long long div_ll(long long a, long long b) { return b == 0 ? 0 : a / b; }
long long and_ll(long long a, long long b) { return a & b; }
long long or_ll(long long a, long long b) { return a | b; }
long long xor_ll(long long a, long long b) { return a ^ b; }
long long shl_ll(long long a, int s) { return a << s; }
long long shr_ll(long long a, int s) { return a >> s; }

unsigned long long parse_hex(const char *s, int *ok) {
    if (!s || !*s) { if (ok) *ok = 0; return 0; }
    if (s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) s += 2;
    char *end = NULL;
    unsigned long long v = strtoull(s, &end, 16);
    if (end && *end == '\0') { if (ok) *ok = 1; return v; }
    if (ok) *ok = 0;
    return 0;
}
