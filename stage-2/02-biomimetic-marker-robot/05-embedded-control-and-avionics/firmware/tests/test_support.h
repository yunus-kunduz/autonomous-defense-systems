/* SPDX-License-Identifier: MIT */
#ifndef MKR_TEST_SUPPORT_H
#define MKR_TEST_SUPPORT_H

#include <stdint.h>
#include <stdio.h>

extern uint32_t g_checks;
extern uint32_t g_failures;
extern const char *g_current_test;

#define CHECK(condition)                                                                      \
    do {                                                                                      \
        g_checks += 1u;                                                                       \
        if (!(condition)) {                                                                   \
            g_failures += 1u;                                                                 \
            (void)printf("FAIL %s:%d: %s\n", g_current_test, __LINE__, #condition);           \
        }                                                                                     \
    } while (0)

#define CHECK_EQ_INT(actual, expected)                                                        \
    do {                                                                                      \
        long long a_ = (long long)(actual);                                                   \
        long long e_ = (long long)(expected);                                                 \
        g_checks += 1u;                                                                       \
        if (a_ != e_) {                                                                       \
            g_failures += 1u;                                                                 \
            (void)printf("FAIL %s:%d: %s=%lld expected %lld\n", g_current_test, __LINE__,     \
                         #actual, a_, e_);                                                    \
        }                                                                                     \
    } while (0)

#define CHECK_NEAR(actual, expected, tolerance)                                               \
    do {                                                                                      \
        double a_ = (double)(actual);                                                         \
        double e_ = (double)(expected);                                                       \
        double t_ = (double)(tolerance);                                                      \
        double d_ = (a_ > e_) ? (a_ - e_) : (e_ - a_);                                        \
        g_checks += 1u;                                                                       \
        if (!(d_ <= t_)) {                                                                    \
            g_failures += 1u;                                                                 \
            (void)printf("FAIL %s:%d: %s=%.6f expected %.6f (+/-%.6f)\n", g_current_test,     \
                         __LINE__, #actual, a_, e_, t_);                                      \
        }                                                                                     \
    } while (0)

#endif /* MKR_TEST_SUPPORT_H */
