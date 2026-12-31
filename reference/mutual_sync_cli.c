/*
 * A small program around mutual_sync.c, used by diff_test.py and mutation_test.py.
 *
 * It reads one case per line from standard input:
 *
 *   role measured has_own device_ns own_ns allowance_ppm bar_ns has_fine fine_offset_ns n
 *   then n times: f_send l_recv l_send f_recv
 *
 * role is 0 for a follower and 1 for the leader. measured is 0 if the instant
 * of the row's stream is "arrival" or "packet". has_own is 0 if the row has no
 * own figure. It prints one line per case:
 *
 *   mark leader_ns gap_ns fine
 *
 * mark is 0 (unknown), 1 (inside) or 2 (outside). For an unknown row the line is
 * 0 0 0 0.
 */
#include <inttypes.h>
#include <stdio.h>

#include "mutual_sync.h"

#define MAX_EXCHANGES 64

int main(void)
{
    for (;;) {
        int role, measured, has_own, has_fine;
        int64_t device_ns, own_ns, allowance_ppm, bar_ns, fine;
        unsigned n, i;
        mutual_sync_exchange ex[MAX_EXCHANGES];
        mutual_sync_row r;

        if (scanf("%d %d %d %" SCNd64 " %" SCNd64 " %" SCNd64 " %" SCNd64 " %d %" SCNd64 " %u",
                  &role, &measured, &has_own, &device_ns, &own_ns, &allowance_ppm, &bar_ns,
                  &has_fine, &fine, &n) != 10)
            break;
        if (n > MAX_EXCHANGES) return 2;
        for (i = 0; i < n; i++) {
            if (scanf("%" SCNd64 " %" SCNd64 " %" SCNd64 " %" SCNd64, &ex[i].f_send,
                      &ex[i].l_recv, &ex[i].l_send, &ex[i].f_recv) != 4)
                return 2;
        }
        r = mutual_sync_any_row(role == 1, measured, has_own, device_ns, own_ns, allowance_ppm, bar_ns,
                                ex, n, has_fine, fine);
        if (r.mark == MUTUAL_SYNC_UNKNOWN)
            printf("0 0 0 0\n");
        else
            printf("%d %" PRId64 " %" PRId64 " %d\n", (int)r.mark, r.leader_ns, r.gap_ns,
                   r.fine);
    }
    return 0;
}
