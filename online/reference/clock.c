/* Linux x86_64/aarch64 test fixture for musl and glibc. Leave interval timers and
 * PostgreSQL's postmaster alone. Prisma's query engine uses CLOCK_REALTIME,
 * V8 and PostgreSQL 16 also use gettimeofday. No changes to the game schema. */
#include <dlfcn.h>
#include <stdlib.h>
#include <sys/time.h>
#include <time.h>

static time_t epoch;
static const unsigned char *under_postmaster;
static int (*wall)(struct timeval *, void *);
static int (*clock_read)(clockid_t, struct timespec *);

__attribute__((constructor)) static void setup(void) {
    wall = dlsym(RTLD_NEXT, "gettimeofday");
    clock_read = dlsym(RTLD_NEXT, "clock_gettime");
    under_postmaster = dlsym(RTLD_DEFAULT, "IsUnderPostmaster");
    const char *seconds = getenv("REFERENCE_SECONDS");
    if (seconds) epoch = atol(seconds);
}

static int fixed(void) {
    return epoch && (!under_postmaster || *under_postmaster);
}

int gettimeofday(struct timeval *out, void *zone) {
    if (!fixed()) return wall(out, zone);
    out->tv_sec = epoch;
    out->tv_usec = 0;
    return 0;
}

int clock_gettime(clockid_t kind, struct timespec *out) {
    if (kind != CLOCK_REALTIME || !fixed()) return clock_read(kind, out);
    out->tv_sec = epoch;
    out->tv_nsec = 0;
    return 0;
}
