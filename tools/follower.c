/* A small follower for mutual Sync, as a starting point for a device of your own.
 *
 *     cc -std=c99 -O2 -Wall -Wextra -o follower follower.c
 *     ./follower ADDRESS PORT NAME FOLDER SECONDS [--simulate [--set-back]]
 *
 * It joins the session of a leader, for example of `python3 kit.py lead OUT`, and exchanges messages with it. It
 * records one stream and writes its recording into FOLDER in the starter layout. `python3 kit.py check` then reads
 * that folder together with the leader's.
 *
 * What you change for your device is marked with CHANGE: the clock, the random numbers, the program for SHA-256, the
 * sensor, the files, and the entries that describe the device. Labels in the comments, such as S10, refer to the
 * rules of the standard.
 *
 * --simulate is for a first trial on the computer of the leader. The program then simulates another device, whose
 * clock started 5 seconds earlier and runs 15 parts per million fast. It also records what the computer's own counter
 * showed (`raw_ns`), so that the kit can compare the result with the true time. It exchanges messages every half
 * second, because a trial is short. --simulate --set-back also sets that simulated clock back by half a second,
 * halfway through the recording. The guard in device_time() detects this, and no row receives an incorrect time.
 *
 * The program leaves out two things. First, it does not continue the same recording after a restart. A device that can
 * restart while it records keeps the session name and `clock_run` in storage that survives a restart (S2). Second, the
 * program stops if no leader answers. A device should then record alone, as its own leader: with the role `leader`, a
 * session name of its own, and no log of exchanges (S8).
 *
 * It needs a system with POSIX sockets, such as Linux or macOS, and no library. A device without them keeps the
 * order of the steps and replaces the calls. */

#define _POSIX_C_SOURCE 200809L
#define _DARWIN_C_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define SECOND 1000000000LL
#define EVERY (2 * SECOND)     /* one exchange every 2 seconds (S20: at least every 10) */
#define ROW (10 * 1000000LL)   /* one row every 10 ms */
#define STEP 1000              /* CHANGE: the clock advances in steps of at most this many ns (S2) */
#define CLOCK_PPM 100          /* CHANGE: the tolerance of your crystal, plus its change with temperature and its ageing,
                                  all from its data sheet, rounded up (S13) */

static int simulate;
static int64_t zero, set_back_at = INT64_MAX;

/* ---- the clock ---- */

/* CHANGE: a counter that nothing sets, and whose rate no time service changes (S2). On a microcontroller, this is a
 * hardware timer that is extended to 64 bits. A 32-bit counter of microseconds starts again from 0 after 71 minutes,
 * which makes it a clock that falls back. */
static int64_t counter(void)
{
    struct timespec t;
#ifdef CLOCK_MONOTONIC_RAW
    clock_gettime(CLOCK_MONOTONIC_RAW, &t);
#else
    clock_gettime(CLOCK_MONOTONIC, &t);
#endif
    return t.tv_sec * SECOND + t.tv_nsec;
}

static int run;                /* the number of this start of the clock (S2) */

/* The time of the device clock, computed from one reading of the counter. This function contains the guard: if a
 * reading is ever smaller than the one before, that is a new start of the clock, which receives a number of its own.
 * Times from two starts are never compared. The guard does not detect a clock that is set back by less than the time
 * since the last reading, so read the clock often. When the clock starts anew, a device that leads, or that records
 * alone, ends the session and begins a new one with a new name (S2).
 * Pass every reading to this function immediately, in the order of the readings. A reading that is stored, and passed
 * on after a newer one, is mistaken for a clock that fell back. If an interrupt or a second thread also reads the
 * clock, nothing may come between the reading and `last = t`. */
static int64_t device_time(int64_t raw)
{
    static int64_t last;
    int64_t t = raw - zero;
    if (simulate) t += t / 1000000 * 15 + t % 1000000 * 15 / 1000000 - (raw > set_back_at ? SECOND / 2 : 0);
    if (t < last) run++;
    last = t;
    return t;
}

/* ---- random numbers ---- */

/* CHANGE: 64 bits that an outsider cannot predict, from a source that does not produce the same numbers again after a
 * restart (S12). */
static void random_number(char out[17])
{
    unsigned char b[8];
    FILE *f = fopen("/dev/urandom", "rb");
    if (!f || fread(b, 1, sizeof b, f) != sizeof b) { perror("random numbers"); exit(1); }
    fclose(f);
    for (int i = 0; i < 8; i++) sprintf(out + 2 * i, "%02x", b[i]);
}

/* ---- the messages: one line of JSON in one UDP packet ---- */

static const char *value(const char *json, const char *key)
{
    char want[40];
    snprintf(want, sizeof want, "\"%s\":", key);
    const char *p = strstr(json, want);
    if (!p) return NULL;
    p += strlen(want);
    while (*p == ' ') p++;
    return p;
}

static int text(const char *json, const char *key, char *out, size_t size)
{
    const char *p = value(json, key);
    size_t n = 0;
    if (!p || *p++ != '"') return 0;
    while (p[n] && p[n] != '"') n++;
    if (p[n] != '"' || n >= size) return 0;
    memcpy(out, p, n);
    out[n] = 0;
    return 1;
}

static int number(const char *json, const char *key, int64_t *out)
{
    const char *p = value(json, key);
    char *end;
    if (!p) return 0;
    errno = 0;
    *out = strtoll(p, &end, 10);
    return end != p && !errno;
}

/* ---- SHA-256, for the list of files (D1). CHANGE: use the one of your system, if it has one. ---- */

static uint32_t rot(uint32_t x, int n) { return x >> n | x << (32 - n); }

static void sha_block(uint32_t h[8], const unsigned char *p)
{
    static const uint32_t k[64] = {
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
    uint32_t w[64], s[8];
    for (int i = 0; i < 16; i++, p += 4) w[i] = (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
    for (int i = 16; i < 64; i++)
        w[i] = w[i - 16] + w[i - 7] + (rot(w[i - 15], 7) ^ rot(w[i - 15], 18) ^ w[i - 15] >> 3)
               + (rot(w[i - 2], 17) ^ rot(w[i - 2], 19) ^ w[i - 2] >> 10);
    memcpy(s, h, sizeof s);
    for (int i = 0; i < 64; i++) {
        uint32_t a = s[7] + (rot(s[4], 6) ^ rot(s[4], 11) ^ rot(s[4], 25)) + ((s[4] & s[5]) ^ (~s[4] & s[6])) + k[i] + w[i];
        uint32_t b = (rot(s[0], 2) ^ rot(s[0], 13) ^ rot(s[0], 22)) + ((s[0] & s[1]) ^ (s[0] & s[2]) ^ (s[1] & s[2]));
        memmove(s + 1, s, 7 * sizeof *s);
        s[4] += a;
        s[0] = a + b;
    }
    for (int i = 0; i < 8; i++) h[i] += s[i];
}

static long sha_file(const char *path, char out[65])
{
    uint32_t h[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    unsigned char b[128];
    size_t n;
    long total = 0;
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); exit(1); }
    while ((n = fread(b, 1, 64, f)) == 64) { sha_block(h, b); total += 64; }
    if (ferror(f)) { perror(path); exit(1); }
    fclose(f);
    total += (long)n;
    b[n++] = 0x80;
    size_t end = n > 56 ? 128 : 64;
    memset(b + n, 0, end - n);
    for (int i = 0; i < 8; i++) b[end - 1 - i] = (unsigned char)((uint64_t)total * 8 >> 8 * i);
    sha_block(h, b);
    if (end == 128) sha_block(h, b + 64);
    for (int i = 0; i < 8; i++) sprintf(out + 8 * i, "%08" PRIx32, h[i]);
    return total;
}

/* ---- the recording ---- */

static FILE *file_in(const char *folder, const char *name)
{
    char path[1024];
    snprintf(path, sizeof path, "%s/%s", folder, name);
    FILE *f = fopen(path, "w");
    if (!f) { perror(path); exit(1); }
    return f;
}

static void log_unanswered(FILE *log, int seq, int its_run, const char *f_rand, int64_t f_send)
{
    fprintf(log, "{\"seq\":%d,\"clock_run\":%d,\"f_rand\":\"%s\",\"l_rand\":null,\"f_send\":%" PRId64 ",\"f_recv\":null}\n", seq, its_run, f_rand, f_send);
}

static void write_descriptions(const char *folder, const char *session, const char *name)
{
    FILE *f = file_in(folder, "recording.json");
    fprintf(f,
            "{\n  \"layout\": \"example-device-recording/1\",\n  \"session\": \"%s\",\n"
            /* CHANGE: your device */
            "  \"device\": {\"id\": \"%s\", \"role\": \"follower\", \"maker\": \"Example Maker\", \"model\": \"Example Device\",\n"
            "             \"serial\": \"EX-000001\", \"software\": \"0.1\", \"clock_ppm\": %d, \"clock_step_ns\": %d},\n"
            "  \"streams\": [\n"
            /* CHANGE: your sensors, with the instant that their times refer to (S3) and the own figure, which bounds
             * the error of these times (S4) */
            "    {\"name\": \"%s/health/tick\", \"file\": \"tick.jsonl\", \"kind\": \"health\", \"instant\": \"sample\",\n"
            "     \"own_ns\": %d, \"rate_hz\": null, \"changes\": []},\n"
            "    {\"name\": \"%s/sync\", \"file\": \"sync.jsonl\", \"kind\": \"sync\"}\n  ],\n  \"time_of_day\": null\n}\n",
            session, name, CLOCK_PPM, STEP, name, STEP, name);
    if (fclose(f)) { perror("recording.json"); exit(1); }

    /* The list of files (D1). CHANGE: every file of your recording. Here all of them are closed at the same moment. A
     * device that closes files while it records adds each one to the list as soon as it is closed. */
    static const char *const files[] = {"recording.json", "sync.jsonl", "tick.jsonl"};
    const int count = sizeof files / sizeof *files;
    f = file_in(folder, "files.json");
    fprintf(f, "{\n  \"session\": \"%s\",\n  \"device\": \"%s\",\n  \"files\": [\n", session, name);
    for (int i = 0; i < count; i++) {
        char path[1024], sha[65];
        snprintf(path, sizeof path, "%s/%s", folder, files[i]);
        long bytes = sha_file(path, sha);
        fprintf(f, "    {\"name\": \"%s\", \"bytes\": %ld, \"sha256\": \"%s\"}%s\n", files[i], bytes, sha, i < count - 1 ? "," : "");
    }
    fprintf(f, "  ]\n}\n");
    if (fclose(f)) { perror("files.json"); exit(1); }
}

int main(int argc, char **argv)
{
    int set_back = 0, wrong = argc < 6;
    for (int i = 6; i < argc; i++) {
        if (!strcmp(argv[i], "--simulate")) simulate = 1;
        else if (!strcmp(argv[i], "--set-back")) set_back = 1;
        else wrong = 1;
    }
    if (wrong || (set_back && !simulate)) { fprintf(stderr, "usage: %s ADDRESS PORT NAME FOLDER SECONDS [--simulate [--set-back]]\n", argv[0]); return 2; }
    const char *name = argv[3], *folder = argv[4];
    if (!*name || name[strspn(name, "abcdefghijklmnopqrstuvwxyz0123456789_")]) {
        fprintf(stderr, "%s: a name has lower-case letters, digits and _ only, for example hand_left (F2)\n", name);
        return 2;
    }
    zero = counter() - (simulate ? 5 * SECOND : 0);

    struct sockaddr_in to = {.sin_family = AF_INET, .sin_port = htons((uint16_t)atoi(argv[2]))};
    int s = socket(AF_INET, SOCK_DGRAM, 0);
    if (inet_pton(AF_INET, argv[1], &to.sin_addr) != 1 || s < 0 || connect(s, (struct sockaddr *)&to, sizeof to)) { perror("leader"); return 1; }

    /* Join: the leader gives the session its name (S8). */
    char out[512], in[2049], session[65] = "";
    int n = snprintf(out, sizeof out, "{\"mutual_sync\": \"0.1\", \"join\": true, \"from\": \"%s\"}", name);
    struct pollfd p = {.fd = s, .events = POLLIN};
    for (int i = 0; i < 20 && !session[0]; i++) {
        ssize_t got = -1;
        send(s, out, (size_t)n, 0);
        if (poll(&p, 1, 250) > 0 && (got = recv(s, in, sizeof in - 1, 0)) > 0) { in[got] = 0; text(in, "session", session, sizeof session); }
        else if (got < 0) poll(NULL, 0, 100);
    }
    if (!session[0]) { fprintf(stderr, "no answer from a leader at %s port %s\n", argv[1], argv[2]); return 1; }
    if (mkdir(folder, 0777)) { perror(folder); return 1; }
    printf("session %s\n", session);

    FILE *rows = file_in(folder, "tick.jsonl"), *log = file_in(folder, "sync.jsonl");      /* CHANGE: one file for every sensor */
    char f_rand[17] = "", l_rand[65];
    int64_t f_send = 0, l_recv, l_send, begin = counter(), length = (int64_t)(atof(argv[5]) * SECOND), next_row = 0, next_exchange = 0;
    int row = 0, exchange = 0, waiting = 0, answered = 0, its_run = 0, last = 0;
    if (set_back) set_back_at = begin + length / 2;

    /* The first exchange comes before the first row, and the last one after the last row (S20). */
    while (!last || (waiting && counter() < begin + length + SECOND)) {
        int64_t raw = counter();
        int over = raw >= begin + length;

        /* A row of the sensor. CHANGE: read your sensor here, with one reading of the clock for each measurement (S1).
         * `row` counts what the sensor measured, so if you lose a measurement, let it skip a number (F5). The rows
         * begin after the first answer, or after one second without one, because a lost message never stops a
         * recording (S14). */
        if (!over && raw >= next_row && (answered || raw >= begin + SECOND)) {
            int64_t t = device_time(raw);
            fprintf(rows, "{\"seq\":%d,\"clock_run\":%d,\"device_ns\":%" PRId64, row++, run, t);
            if (simulate) fprintf(rows, ",\"raw_ns\":%" PRId64, raw);
            fprintf(rows, "}\n");
            next_row = raw + ROW;
        }

        /* A new exchange. If the previous one received no answer, it is logged with null (S11). */
        if (raw >= next_exchange || (over && !last)) {
            if (waiting) log_unanswered(log, exchange++, its_run, f_rand, f_send);
            random_number(f_rand);                          /* a fresh number for every message (S12) */
            f_send = device_time(counter());                /* read before the message leaves, and sent inside it (S10) */
            its_run = run;
            n = snprintf(out, sizeof out, "{\"mutual_sync\": \"0.1\", \"session\": \"%s\", \"from\": \"%s\", \"f_rand\": \"%s\", \"f_send\": %" PRId64 "}",
                         session, name, f_rand, f_send);
            send(s, out, (size_t)n, 0);
            waiting = 1;
            last = over;
            next_exchange = raw + (simulate ? SECOND / 2 : EVERY);
        }

        /* The answer. It counts if it names this session and repeats this number, and it counts once (S12). */
        if (poll(&p, 1, 1) > 0) {
            ssize_t got = recv(s, in, sizeof in - 1, 0);
            int64_t f_recv = device_time(counter()) + STEP; /* read after the message has arrived, plus one step (S10, S2) */
            char its_session[65], its_number[65];
            if (got <= 0) continue;
            in[got] = 0;
            /* If the clock started anew between the question and the answer, this exchange counts as unanswered. */
            if (waiting && its_run == run && text(in, "session", its_session, sizeof its_session) && !strcmp(its_session, session)
                && text(in, "f_rand", its_number, sizeof its_number) && !strcmp(its_number, f_rand)
                && text(in, "l_rand", l_rand, sizeof l_rand) && number(in, "l_recv", &l_recv) && number(in, "l_send", &l_send)) {
                fprintf(log, "{\"seq\":%d,\"clock_run\":%d,\"f_rand\":\"%s\",\"l_rand\":\"%s\",\"f_send\":%" PRId64 ",\"f_recv\":%" PRId64
                             ",\"l_recv\":%" PRId64 ",\"l_send\":%" PRId64 "}\n",
                        exchange++, run, f_rand, l_rand, f_send, f_recv, l_recv, l_send);
                waiting = 0;
                answered = 1;
            }
        }
    }
    if (waiting) log_unanswered(log, exchange++, its_run, f_rand, f_send);
    if (fclose(rows) | fclose(log)) { perror("writing the recording"); return 1; }
    write_descriptions(folder, session, name);
    printf("%d rows and %d exchanges are in %s\n", row, exchange, folder);
    return 0;
}
