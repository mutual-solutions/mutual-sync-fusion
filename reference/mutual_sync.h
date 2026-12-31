/*
 * mutual Sync reference arithmetic in C, for devices.
 *
 * The same rule as mutual_sync.py, with 64-bit numbers only. On every case that
 * diff_test.py tries, it gives the same results as the Python reference and as
 * the Lean definitions that the proofs are about. No step can overflow,
 * whatever the inputs are: cbmc_harness.c shows this for up to three
 * exchanges, and Theorem 33 shows that a longer list gives no larger number.
 *
 * Standard C99. No memory is allocated. No library is needed besides stdint.
 */
#ifndef MUTUAL_SYNC_H
#define MUTUAL_SYNC_H

#include <stddef.h>
#include <stdint.h>

#define MUTUAL_SYNC_PPM INT64_C(1000000)

/* Limits of version 0.1. A row whose inputs are outside them is "unknown". */
#define MUTUAL_SYNC_MAX_TIME_NS (INT64_C(1) << 52)       /* about 52 days */
#define MUTUAL_SYNC_MAX_OWN_NS (INT64_C(1) << 32)        /* about 4.3 seconds */
#define MUTUAL_SYNC_MAX_ALLOWANCE_PPM INT64_C(1000)

/* One exchange: one message each way, in either order. */
typedef struct {
    int64_t f_send; /* follower's clock, read before its message leaves  */
    int64_t l_recv; /* leader's clock, read after that message arrived   */
    int64_t l_send; /* leader's clock, read before its message leaves    */
    int64_t f_recv; /* follower's clock, read after that message arrived */
} mutual_sync_exchange;

typedef enum { MUTUAL_SYNC_UNKNOWN = 0, MUTUAL_SYNC_INSIDE = 1, MUTUAL_SYNC_OUTSIDE = 2 } mutual_sync_mark;

/* What is written for a row. leader_ns and gap_ns have no meaning if the mark
 * is MUTUAL_SYNC_UNKNOWN. fine is 1 if the finer estimate was used. */
typedef struct {
    int64_t leader_ns;
    int64_t gap_ns;
    mutual_sync_mark mark;
    int fine;
} mutual_sync_row;

/* D(w): the amount by which the offset can have changed while stretch_ns
 * passed on the follower's clock. The allowance must be from 0 to
 * MUTUAL_SYNC_MAX_ALLOWANCE_PPM, and the stretch from 0 to below 2^53. (The functions
 * below call it only with such values. With larger ones it can overflow.) */
int64_t mutual_sync_drift(int64_t allowance_ppm, int64_t stretch_ns);

/* Any row, of a follower or of the leader: the two rules that come before the
 * arithmetic, then the arithmetic. A program that computes rows calls this
 * once for every row.
 *
 * is_leader  not 0 for a row of the leader. Its own clock is the timeline. The
 *            allowance, the exchanges and the finer estimate are not used.
 * measured   0 if the instant that the row's stream names is "arrival" or
 *            "packet". It is not known how long before that instant the
 *            measurement happened, so the mark is MUTUAL_SYNC_UNKNOWN (rule S3).
 * has_own    0 if the row has no own figure: its time was filled in, and the
 *            device does not guarantee a figure for it. The mark is
 *            MUTUAL_SYNC_UNKNOWN (rule S6), and own_ns is not used.
 *
 * The other arguments are those of mutual_sync_follower_row. */
mutual_sync_row mutual_sync_any_row(int is_leader, int measured, int has_own, int64_t device_ns,
                                    int64_t own_ns, int64_t allowance_ppm, int64_t bar_ns,
                                    const mutual_sync_exchange *exchanges, size_t n, int has_fine,
                                    int64_t fine_offset_ns);

/* The arithmetic for a row of a follower (rules S15, S16, S18 and S19). The
 * two rules of mutual_sync_any_row are not applied here.
 *
 * exchanges contains the n confirmed exchanges of the row's run (rules S2 and
 * S12), in any order. If has_fine is not 0, fine_offset_ns is an estimate of
 * the offset from a finer method; it is used only if it lies between the lower
 * and the upper end of the interval, the ends included.
 *
 * Two values of the standard, the bar and a finer estimate, can be too large
 * for a 64-bit number, and neither needs a larger type. No gap reaches 2^54
 * (Theorem 33), so a bar above 2^54 gives the same marks as a bar of 2^54. No
 * end of the interval reaches 2^54 in absolute value, so a finer estimate that
 * does not fit is outside the interval: pass has_fine as 0. */
mutual_sync_row mutual_sync_follower_row(int64_t device_ns, int64_t own_ns, int64_t allowance_ppm,
                                         int64_t bar_ns, const mutual_sync_exchange *exchanges, size_t n,
                                         int has_fine, int64_t fine_offset_ns);

/* The arithmetic for a row of the leader (rules S15, S17 and S19): its own
 * clock is the timeline. The two rules of mutual_sync_any_row are not applied here. */
mutual_sync_row mutual_sync_leader_row(int64_t device_ns, int64_t own_ns, int64_t bar_ns);

#endif
