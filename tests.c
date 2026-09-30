/* Small black-box regression tests for the standalone bus executable. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int failures = 0;

static void fail(const char *message)
{
    fprintf(stderr, "FAIL: %s\n", message);
    ++failures;
}

static char *run_bus(const char *arguments)
{
    char command[512];
    FILE *pipe;
    char *output = NULL;
    size_t used = 0;
    size_t capacity = 0;
    int status;

    if (snprintf(command, sizeof command, "./bus %s", arguments) >=
        (int)sizeof command) {
        fail("test command is too long");
        return NULL;
    }

    pipe = popen(command, "r");
    if (pipe == NULL) {
        fail("could not start ./bus");
        return NULL;
    }

    for (;;) {
        char chunk[512];
        size_t got = fread(chunk, 1, sizeof chunk, pipe);
        if (got == 0)
            break;
        if (used + got + 1 > capacity) {
            size_t new_capacity = capacity == 0 ? 1024 : capacity * 2;
            while (new_capacity < used + got + 1)
                new_capacity *= 2;
            char *grown = (char *)realloc(output, new_capacity);
            if (grown == NULL) {
                free(output);
                pclose(pipe);
                fail("out of memory while capturing bus output");
                return NULL;
            }
            output = grown;
            capacity = new_capacity;
        }
        memcpy(output + used, chunk, got);
        used += got;
    }
    status = pclose(pipe);
    if (status != 0) {
        free(output);
        fail("./bus returned a non-zero status");
        return NULL;
    }
    if (output == NULL) {
        output = (char *)malloc(1);
        if (output == NULL) {
            fail("out of memory while finishing bus output");
            return NULL;
        }
    }
    output[used] = '\0';
    return output;
}

static int contains(const char *text, const char *needle)
{
    return text != NULL && strstr(text, needle) != NULL;
}

static int parse_line(const char *text, const char *label, double *a,
                      double *b, double *c, long long *n)
{
    const char *line = strstr(text, label);
    const char *stats;
    double x = 0.0, y = 0.0, z = 0.0;
    long long count = 0;

    if (line == NULL)
        return 0;
    stats = strstr(line, "n=");
    if (stats == NULL ||
        sscanf(stats, "n=%lld avg=%lf max=%lf min=%lf", &count, &x, &y,
               &z) != 4)
        return 0;
    if (a != NULL)
        *a = x;
    if (b != NULL)
        *b = y;
    if (c != NULL)
        *c = z;
    if (n != NULL)
        *n = count;
    return 1;
}

static int parse_occupancy_max(const char *text, double *maximum)
{
    const char *line = strstr(text, "occupancy: ");
    double average = 0.0;
    double maximum_local = 0.0;

    if (line == NULL ||
        sscanf(line, "occupancy: avg=%lf max=%lf", &average,
               &maximum_local) != 2)
        return 0;
    if (maximum != NULL)
        *maximum = maximum_local;
    return 1;
}

int main(void)
{
    char *first = NULL;
    char *second = NULL;
    char *short_run = NULL;
    char *pending_run = NULL;
    double average = 0.0;
    double maximum = 0.0;
    double minimum = 0.0;
    long long observations = 0;
    const double minimum_dwell_hours = 5.0 / 60.0;
    const double minimum_loop_hours = 10.0 / 30.0;

    first = run_bus("--hours 4 --seed 0");
    second = run_bus("--hours 4 --seed 0");
    if (first == NULL || second == NULL) {
        free(first);
        free(second);
        return 1;
    }
    if (strcmp(first, second) != 0)
        fail("the default stream run is not byte-for-byte deterministic");
    if (!contains(first, "status=PASS"))
        fail("the 4-hour run did not report a passing invariant");
    if (!contains(first, "horizon_hours=4.000000000"))
        fail("the requested horizon was not echoed");

    if (!parse_occupancy_max(first, &maximum))
        fail("could not parse occupancy statistics");
    else if (maximum > 20.0 + 1.0e-9)
        fail("occupancy exceeded the bus capacity");

    if (!parse_line(first, "loop_hours:", &average, &maximum, &minimum,
                    &observations))
        fail("could not parse loop statistics");
    else {
        if (observations <= 0)
            fail("the 4-hour run produced no completed loop");
        if (minimum + 1.0e-9 < minimum_loop_hours)
            fail("a completed loop was shorter than the travel-time lower bound");
    }

    for (int location = 1; location <= 3; ++location) {
        char label[64];
        snprintf(label, sizeof label, "dwell location %d:", location);
        if (!parse_line(first, label, &average, &maximum, &minimum,
                        &observations)) {
            fail("could not parse dwell statistics");
            continue;
        }
        if (observations <= 0)
            fail("a visited location had no completed dwell observation");
        if (minimum + 1.0e-9 < minimum_dwell_hours)
            fail("a completed dwell was shorter than five minutes");
    }

    free(first);
    free(second);

    short_run = run_bus("--hours 0.25 --seed 7");
    if (short_run == NULL)
        return 1;
    if (!contains(short_run, "horizon_hours=0.250000000"))
        fail("short-horizon run did not preserve the requested horizon");
    if (!contains(short_run, "seed_offset=7"))
        fail("seed offset was not echoed");
    if (!contains(short_run, "conservation:") ||
        !contains(short_run, "status=PASS"))
        fail("short-horizon conservation check did not pass");
    free(short_run);

    pending_run = run_bus("--hours 0.27 --seed 7");
    if (pending_run == NULL)
        return 1;
    if (!contains(pending_run, "boarding_in_service=1"))
        fail("pending boarding was not represented as its own bucket");
    if (!contains(pending_run, "onbus=3"))
        fail("pending boarding changed occupancy before completion");
    if (!contains(pending_run, "status=PASS"))
        fail("pending-boarding conservation check did not pass");
    free(pending_run);

    if (failures == 0) {
        puts("PASS: deterministic output, conservation, capacity, dwell, loop,");
        puts("      horizon, and seed-offset checks");
        return 0;
    }
    fprintf(stderr, "%d regression test(s) failed\n", failures);
    return 1;
}
