// numcore.h C 底层数值运算
#ifndef NUMCORE_H
#define NUMCORE_H

long long add_ll(long long a, long long b);
long long sub_ll(long long a, long long b);
long long mul_ll(long long a, long long b);
long long div_ll(long long a, long long b);
long long and_ll(long long a, long long b);
long long or_ll(long long a, long long b);
long long xor_ll(long long a, long long b);
long long shl_ll(long long a, int s);
long long shr_ll(long long a, int s);
unsigned long long parse_hex(const char *s, int *ok);

#endif
