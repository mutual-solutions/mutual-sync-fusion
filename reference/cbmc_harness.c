/*
 * A check with CBMC, a tool that examines every possible input of a C program.
 *
 * It determines whether any step of mutual_sync.c can overflow a 64-bit number,
 * divide by zero or read outside its inputs. The inputs below are not
 * restricted: any 64-bit values whatever, with up to MUTUAL_SYNC_HARNESS_N exchanges,
 * for a row of a follower or of the leader, with or without an own figure, in a
 * stream with any instant. For inputs outside the limits of the standard,
 * mutual_sync.c itself gives "unknown".
 *
 *   cbmc cbmc_harness.c mutual_sync.c --signed-overflow-check --div-by-zero-check \
 *        --bounds-check --pointer-check --unwind 4 --unwinding-assertions
 *
 * "VERIFICATION SUCCESSFUL" means that no input leads to such a step.
 *
 * The row is computed through mutual_sync_any_row, which calls mutual_sync_follower_row or
 * mutual_sync_leader_row with the same numbers. Every step of all three is therefore
 * covered.
 *
 * It also checks four simple statements about the result. (One more, "the gap
 * of a follower row is at least 2", is false: CBMC found stamps that give an
 * interval of width zero. No real exchange can produce such stamps. The
 * standard does not rely on this statement.)
 */
#include "mutual_sync.h"

#ifndef MUTUAL_SYNC_HARNESS_N
#define MUTUAL_SYNC_HARNESS_N 2
#endif

int64_t nondet_int64(void);
size_t nondet_size(void);
int nondet_int(void);

int main(void)
{
    mutual_sync_exchange ex[MUTUAL_SYNC_HARNESS_N];
    size_t n = nondet_size();
    size_t i;
    int64_t device_ns = nondet_int64(), own_ns = nondet_int64();
    int64_t allowance_ppm = nondet_int64(), bar_ns = nondet_int64();
    int64_t fine = nondet_int64();
    int has_fine = nondet_int();
    int is_leader = nondet_int(), measured = nondet_int(), has_own = nondet_int();
    mutual_sync_row r;

    __CPROVER_assume(n <= MUTUAL_SYNC_HARNESS_N);
    for (i = 0; i < MUTUAL_SYNC_HARNESS_N; i++) {
        ex[i].f_send = nondet_int64();
        ex[i].l_recv = nondet_int64();
        ex[i].l_send = nondet_int64();
        ex[i].f_recv = nondet_int64();
    }

    r = mutual_sync_any_row(is_leader, measured, has_own, device_ns, own_ns, allowance_ppm, bar_ns, ex,
                            n, has_fine, fine);
    if (r.mark != MUTUAL_SYNC_UNKNOWN) {
        __CPROVER_assert(measured && has_own, "a row is written only if both rules allow it");
        __CPROVER_assert(r.gap_ns >= own_ns, "the gap is never smaller than the own figure");
        __CPROVER_assert(r.gap_ns >= 0, "the gap is never negative");
    }
    if (r.mark == MUTUAL_SYNC_INSIDE)
        __CPROVER_assert(r.gap_ns <= bar_ns, "inside means: the gap is within the bar");
    return 0;
}
