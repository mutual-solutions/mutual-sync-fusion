/* mutual Sync reference arithmetic in C. See mutual_sync.h. */
#include "mutual_sync.h"

static int time_ok(int64_t t) { return t >= 0 && t < MUTUAL_SYNC_MAX_TIME_NS; }

/* The distance between two times that are both inside the limits. */
static int64_t dist(int64_t a, int64_t b) { return a <= b ? b - a : a - b; }

/* s / 2 rounded down, also for negative s. (C rounds towards zero.) */
static int64_t half_down(int64_t s) { return s / 2 - (s % 2 < 0 ? 1 : 0); }

int64_t mutual_sync_drift(int64_t allowance_ppm, int64_t stretch_ns)
{
    /* The same number as allowance * stretch / 1 000 000 rounded down, plus 2
     * (Theorem 23). Written like this, the large product is never formed. */
    return allowance_ppm * (stretch_ns / MUTUAL_SYNC_PPM) +
           allowance_ppm * (stretch_ns % MUTUAL_SYNC_PPM) / MUTUAL_SYNC_PPM + 2;
}

static mutual_sync_row unknown(void)
{
    mutual_sync_row r = {0, 0, MUTUAL_SYNC_UNKNOWN, 0};
    return r;
}

mutual_sync_row mutual_sync_follower_row(int64_t device_ns, int64_t own_ns, int64_t allowance_ppm,
                                         int64_t bar_ns, const mutual_sync_exchange *exchanges, size_t n,
                                         int has_fine, int64_t fine_offset_ns)
{
    int64_t lo = 0, hi = 0, estimate, half;
    size_t i;
    mutual_sync_row r;

    if (allowance_ppm < 0 || allowance_ppm > MUTUAL_SYNC_MAX_ALLOWANCE_PPM) return unknown();
    if (own_ns < 0 || own_ns >= MUTUAL_SYNC_MAX_OWN_NS) return unknown();
    if (!time_ok(device_ns) || bar_ns < 0) return unknown();
    for (i = 0; i < n; i++) {
        const mutual_sync_exchange *e = &exchanges[i];
        if (!time_ok(e->f_send) || !time_ok(e->l_recv) || !time_ok(e->l_send) ||
            !time_ok(e->f_recv))
            return unknown();
    }
    if (n == 0) return unknown();

    for (i = 0; i < n; i++) {
        const mutual_sync_exchange *e = &exchanges[i];
        int64_t upper = (e->l_recv - e->f_send) +
                        mutual_sync_drift(allowance_ppm, dist(device_ns, e->f_send) + own_ns);
        int64_t lower = (e->l_send - e->f_recv) -
                        mutual_sync_drift(allowance_ppm, dist(device_ns, e->f_recv) + own_ns);
        if (i == 0 || upper < hi) hi = upper; /* the lowest upper end  */
        if (i == 0 || lower > lo) lo = lower; /* the highest lower end */
    }
    if (lo > hi) return unknown(); /* the exchanges contradict each other */

    r.fine = 0;
    if (has_fine && lo <= fine_offset_ns && fine_offset_ns <= hi) {
        estimate = fine_offset_ns;
        half = hi - fine_offset_ns > fine_offset_ns - lo ? hi - fine_offset_ns
                                                         : fine_offset_ns - lo;
        r.fine = 1;
    } else {
        estimate = half_down(lo + hi); /* the midpoint, rounded down     */
        half = (hi - lo + 1) / 2;      /* half the width, rounded up     */
    }
    r.leader_ns = device_ns + estimate;
    r.gap_ns = half + own_ns;
    r.mark = r.gap_ns <= bar_ns ? MUTUAL_SYNC_INSIDE : MUTUAL_SYNC_OUTSIDE;
    return r;
}

mutual_sync_row mutual_sync_leader_row(int64_t device_ns, int64_t own_ns, int64_t bar_ns)
{
    mutual_sync_row r;
    if (own_ns < 0 || own_ns >= MUTUAL_SYNC_MAX_OWN_NS) return unknown();
    if (!time_ok(device_ns) || bar_ns < 0) return unknown();
    r.leader_ns = device_ns;
    r.gap_ns = own_ns;
    r.mark = own_ns <= bar_ns ? MUTUAL_SYNC_INSIDE : MUTUAL_SYNC_OUTSIDE;
    r.fine = 0;
    return r;
}

mutual_sync_row mutual_sync_any_row(int is_leader, int measured, int has_own, int64_t device_ns,
                                    int64_t own_ns, int64_t allowance_ppm, int64_t bar_ns,
                                    const mutual_sync_exchange *exchanges, size_t n, int has_fine,
                                    int64_t fine_offset_ns)
{
    if (!measured) return unknown(); /* "arrival" or "packet" (rule S3) */
    if (!has_own) return unknown();  /* no own figure (rule S6)         */
    if (is_leader) return mutual_sync_leader_row(device_ns, own_ns, bar_ns);
    return mutual_sync_follower_row(device_ns, own_ns, allowance_ppm, bar_ns, exchanges, n, has_fine,
                                    fine_offset_ns);
}
