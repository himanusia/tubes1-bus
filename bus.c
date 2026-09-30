/* Law 5e, Problem 2.38: circular car-rental bus simulation. */
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "simlib.h"

#define DEFAULT_HOURS 80.0
#define CAPACITY 20
#define SPEED_MPH 30.0
#define DWELL_HOURS (5.0 / 60.0)
#define SEC_HOURS (1.0 / 3600.0)
#define P_TO_TERMINAL_1 0.583
#define RNG_PERIOD 2147483646LL
#define BUS_LIST 4
#define ROTATION_LIST 5
#define TIME_EPSILON 1.0e-12

enum { ID=3, ORIGIN=4, DESTINATION=5, ARRIVAL=6, LOCATION=7 };
enum { DELAY_1=1, DELAY_2, DELAY_3, DWELL_1, DWELL_2, DWELL_3,
       LOOP, SYSTEM_1, SYSTEM_2, SYSTEM_3, OCCUPANCY=1 };
enum { ARRIVAL_1=10, ARRIVAL_2, ARRIVAL_3, BUS_ARRIVAL=20,
       UNLOAD_COMPLETE=30, BOARD_COMPLETE=31, DWELL_DEADLINE=32 };
enum bus_mode { IN_TRANSIT, DWELLING };
enum service_mode { IDLE, UNLOADING, BOARDING };

typedef struct { double hours; long long seed_offset; const char *trace; } Config;
typedef struct { double average, maximum, minimum; long long n; } Summary;
static const double rate[4] = {0.0, 14.0, 10.0, 24.0};
/* 3->1, 1->2, 2->3: 4.5, 1, 4.5 miles. */
static const double distance[4] = {0.0, 1.0, 4.5, 4.5};
static const int next_stop[4] = {0, 2, 3, 1};
static double horizon, dwell_start, dwell_deadline;
static FILE *trace_file;
static int trace_stdout, stop, deadline_reached;
static enum bus_mode bus_state;
static enum service_mode service_state;
static long long next_id, arrivals[4], boarding_started[4], boarded[4], completed[4];
static long long dwell_started, dwell_completed, departures_from_3;
static double previous_departure_3;
static int have_previous_departure_3;
static void zero_transfer(void)
{
    for (int i = 1; i <= maxatr; ++i) transfer[i] = 0.0;
}
static long long as_id(double value) { return (long long)llround(value); }
static double clean_stat(double value)
{
    return (!isfinite(value) || fabs(value) >= 1.0e29) ? 0.0 : value;
}
static void sample_stat(int variable, Summary *s)
{
    sampst(0.0, -variable);
    s->average = clean_stat(transfer[1]);
    s->n = (long long)llround(transfer[2]);
    s->maximum = clean_stat(transfer[3]);
    s->minimum = clean_stat(transfer[4]);
}
static void level_stat(int variable, Summary *s)
{
    timest(0.0, -variable);
    s->average = clean_stat(transfer[1]);
    s->maximum = clean_stat(transfer[2]);
    s->minimum = clean_stat(transfer[3]);
    s->n = 0;
}
static void trace_event(const char *name, int location, long long id,
                        int origin, int destination)
{
    if (trace_file != NULL)
        fprintf(trace_file,
                "%.12f,%s,%d,%lld,%d,%d,%d,%d,%d,%d\n", sim_time, name,
                location, id, origin, destination, list_size[BUS_LIST],
                list_size[1], list_size[2], list_size[3]);
}
static void seed_offset(long long offset)
{
    long long shift = offset % RNG_PERIOD;
    if (shift < 0) shift += RNG_PERIOD;
    for (int stream = 1; stream <= 6; ++stream) {
        long long base = (long long)lcgrandgt(stream);
        lcgrandst((long)((base - 1 + shift) % RNG_PERIOD + 1), stream);
    }
}
static void schedule_arrival(int origin)
{
    double time = sim_time + expon(1.0 / rate[origin], origin);
    if (time <= horizon) {
        zero_transfer();
        event_schedule(time, ARRIVAL_1 + origin - 1);
    }
}
static void schedule_bus_arrival(int location, double time)
{
    if (time <= horizon) {
        zero_transfer();
        transfer[LOCATION] = (double)location;
        event_schedule(time, BUS_ARRIVAL);
    }
}
static struct master *first_matching(void)
{
    for (struct master *p = head[BUS_LIST]; p != NULL; p = p->sr)
        if ((int)llround(p->value[DESTINATION]) == stop) return p;
    return NULL;
}

/* SIMLIB removes only a head or tail. Rotate a prefix through list 5 so the
   selected passenger can be removed without changing boarding FIFO order. */
static int remove_onboard(long long id)
{
    int moved = 0, found = 0;
    while (list_size[BUS_LIST] > 0) {
        if (as_id(head[BUS_LIST]->value[ID]) == id) {
            list_remove(FIRST, BUS_LIST);
            found = 1;
            break;
        }
        list_remove(FIRST, BUS_LIST);
        list_file(LAST, ROTATION_LIST);
        ++moved;
    }
    while (moved-- > 0) {
        list_remove(LAST, ROTATION_LIST);
        list_file(FIRST, BUS_LIST);
    }
    return found;
}
static void depart_bus(void);
static void try_service(void);
static void start_unload(void)
{
    struct master *p = first_matching();
    if (p == NULL) return;
    long long id = as_id(p->value[ID]);
    int origin = (int)llround(p->value[ORIGIN]);
    int destination = (int)llround(p->value[DESTINATION]);
    double arrival = p->value[ARRIVAL];
    double finish = sim_time + uniform(16.0 * SEC_HOURS, 24.0 * SEC_HOURS, 4);

    service_state = UNLOADING;
    zero_transfer();
    transfer[ID] = (double)id;
    transfer[ORIGIN] = (double)origin;
    transfer[DESTINATION] = (double)destination;
    transfer[ARRIVAL] = arrival;
    transfer[LOCATION] = (double)stop;
    trace_event("UNLOAD_START", stop, id, origin, destination);
    if (finish <= horizon) event_schedule(finish, UNLOAD_COMPLETE);
}
static void start_board(void)
{
    list_remove(FIRST, stop);
    long long id = as_id(transfer[ID]);
    int origin = (int)llround(transfer[ORIGIN]);
    int destination = (int)llround(transfer[DESTINATION]);
    double arrival = transfer[ARRIVAL];
    double finish;

    ++boarding_started[origin];
    sampst(sim_time - arrival, DELAY_1 + origin - 1);
    service_state = BOARDING;
    transfer[LOCATION] = (double)stop;
    finish = sim_time + uniform(15.0 * SEC_HOURS, 25.0 * SEC_HOURS, 5);
    trace_event("BOARD_START", stop, id, origin, destination);
    if (finish <= horizon) event_schedule(finish, BOARD_COMPLETE);
}
static void try_service(void)
{
    if (bus_state != DWELLING || service_state != IDLE) return;
    if (first_matching() != NULL) {
        start_unload();
    } else if (list_size[stop] > 0 && list_size[BUS_LIST] < CAPACITY) {
        start_board();
    } else if (deadline_reached) {
        depart_bus();
    }
}
static void handle_arrival(int origin)
{
    int destination = origin == 3
                    ? (lcgrand(6) < P_TO_TERMINAL_1 ? 1 : 2) : 3;
    long long id = next_id++;

    zero_transfer();
    transfer[ID] = (double)id;
    transfer[ORIGIN] = (double)origin;
    transfer[DESTINATION] = (double)destination;
    transfer[ARRIVAL] = sim_time;
    list_file(LAST, origin);
    ++arrivals[origin];
    trace_event("ARRIVAL", origin, id, origin, destination);
    if (bus_state == DWELLING && stop == origin && service_state == IDLE &&
        !deadline_reached) try_service();
    schedule_arrival(origin);
}
static void handle_bus_arrival(void)
{
    stop = (int)llround(transfer[LOCATION]);
    bus_state = DWELLING;
    service_state = IDLE;
    dwell_start = sim_time;
    dwell_deadline = sim_time + DWELL_HOURS;
    deadline_reached = 0;
    ++dwell_started;
    trace_event("BUS_ARRIVAL", stop, 0, 0, 0);
    /* Deadline is scheduled before service events: equal-time events are FIFO
       in SIMLIB, and the deadline observes an active service if one exists. */
    if (dwell_deadline <= horizon) {
        zero_transfer();
        event_schedule(dwell_deadline, DWELL_DEADLINE);
    }
    try_service();
}
static void handle_unload_complete(void)
{
    long long id = as_id(transfer[ID]);
    int origin = (int)llround(transfer[ORIGIN]);
    int destination = (int)llround(transfer[DESTINATION]);
    double arrival = transfer[ARRIVAL];

    if (!remove_onboard(id)) {
        fprintf(stderr, "internal error: passenger %lld was not on bus\n", id);
        exit(EXIT_FAILURE);
    }
    ++completed[origin];
    sampst(sim_time - arrival, SYSTEM_1 + origin - 1);
    timest((double)list_size[BUS_LIST], OCCUPANCY);
    service_state = IDLE;
    trace_event("UNLOAD_COMPLETE", stop, id, origin, destination);
    try_service();
}
static void handle_board_complete(void)
{
    long long id = as_id(transfer[ID]);
    int origin = (int)llround(transfer[ORIGIN]);
    int destination = (int)llround(transfer[DESTINATION]);

    list_file(LAST, BUS_LIST);
    ++boarded[origin];
    timest((double)list_size[BUS_LIST], OCCUPANCY);
    service_state = IDLE;
    trace_event("BOARD_COMPLETE", stop, id, origin, destination);
    try_service();
}
static void depart_bus(void)
{
    int departing = stop;
    double next_time;

    if (bus_state != DWELLING || service_state != IDLE) return;
    ++dwell_completed;
    sampst(sim_time - dwell_start, DWELL_1 + departing - 1);
    if (departing == 3) {
        if (have_previous_departure_3)
            sampst(sim_time - previous_departure_3, LOOP);
        previous_departure_3 = sim_time;
        have_previous_departure_3 = 1;
        ++departures_from_3;
    }
    trace_event("BUS_DEPARTURE", departing, 0, 0, 0);
    bus_state = IN_TRANSIT;
    next_time = sim_time + distance[departing] / SPEED_MPH;
    schedule_bus_arrival(next_stop[departing], next_time);
}
static void handle_deadline(void)
{
    deadline_reached = 1;
    trace_event("DWELL_DEADLINE", stop, 0, 0, 0);
    if (service_state == IDLE) depart_bus();
}
static void process_event(void)
{
    switch (next_event_type) {
    case ARRIVAL_1: case ARRIVAL_2: case ARRIVAL_3:
        handle_arrival(next_event_type - ARRIVAL_1 + 1); break;
    case BUS_ARRIVAL: handle_bus_arrival(); break;
    case UNLOAD_COMPLETE: handle_unload_complete(); break;
    case BOARD_COMPLETE: handle_board_complete(); break;
    case DWELL_DEADLINE: handle_deadline(); break;
    default:
        fprintf(stderr, "internal error: unknown event type %d\n", next_event_type);
        exit(EXIT_FAILURE);
    }
}
static void initial_departure(void)
{
    bus_state = IN_TRANSIT;
    stop = 3;
    previous_departure_3 = 0.0;
    have_previous_departure_3 = 1;
    departures_from_3 = 1; /* The interval beginning at t=0 is censored or closed. */
    trace_event("BUS_DEPARTURE", 3, 0, 0, 0);
    schedule_bus_arrival(1, distance[3] / SPEED_MPH);
}
static void cleanup_simlib(void)
{
    if (head == NULL) return;
    for (int list = 0; list <= maxlist; ++list) {
        struct master *p = head[list];
        while (p != NULL) {
            struct master *next = p->sr;
            free(p->value);
            free(p);
            p = next;
        }
    }
    free(transfer); free(list_rank); free(list_size); free(head); free(tail);
    transfer = NULL; list_rank = NULL; list_size = NULL; head = NULL; tail = NULL;
}
static int parse_hours(const char *text, double *value)
{
    char *end; double result;
    errno = 0; result = strtod(text, &end);
    if (errno || end == text || *end || !isfinite(result) || result <= 0.0)
        return 0;
    *value = result; return 1;
}
static int parse_offset(const char *text, long long *value)
{
    char *end; long long result;
    errno = 0; result = strtoll(text, &end, 10);
    if (errno || end == text || *end) return 0;
    *value = result; return 1;
}
static void usage(const char *program)
{
    printf("Usage: %s [--hours H] [--seed OFFSET] [--trace CSV]\n", program);
    printf("  --hours H       positive horizon in hours (default 80)\n");
    printf("  --seed OFFSET   add OFFSET to textbook streams 1..6\n");
    printf("  --trace CSV     write event trace; use - for stdout\n");
}
static int parse_args(int argc, char **argv, Config *config)
{
    config->hours = DEFAULT_HOURS; config->seed_offset = 0; config->trace = NULL;
    for (int i = 1; i < argc; ++i) {
        const char *option = argv[i], *value = NULL;
        if (!strcmp(option, "-h") || !strcmp(option, "--help")) {
            usage(argv[0]); return 1;
        }
        if (!strcmp(option, "--hours") || !strcmp(option, "--seed") ||
            !strcmp(option, "--trace")) {
            if (++i >= argc) { fprintf(stderr, "%s needs a value\n", option); return -1; }
            value = argv[i];
        } else if (!strncmp(option, "--hours=", 8)) {
            value = option + 8; option = "--hours";
        } else if (!strncmp(option, "--seed=", 7)) {
            value = option + 7; option = "--seed";
        } else if (!strncmp(option, "--trace=", 8)) {
            value = option + 8; option = "--trace";
        } else {
            fprintf(stderr, "unknown option: %s\n", option); return -1;
        }
        if (!strcmp(option, "--hours")) {
            if (!parse_hours(value, &config->hours)) {
                fprintf(stderr, "invalid horizon: %s\n", value); return -1;
            }
        } else if (!strcmp(option, "--seed")) {
            if (!parse_offset(value, &config->seed_offset)) {
                fprintf(stderr, "invalid seed offset: %s\n", value); return -1;
            }
        } else config->trace = value;
    }
    return 0;
}
static int open_trace(const char *path)
{
    if (path == NULL) return 0;
    if (!strcmp(path, "-")) { trace_file = stdout; trace_stdout = 1; }
    else if ((trace_file = fopen(path, "w")) == NULL) {
        fprintf(stderr, "cannot open trace file %s\n", path); return -1;
    }
    fprintf(trace_file,
            "time,event,location,person_id,origin,destination,occupancy,queue1,queue2,queue3\n");
    return 0;
}
static void close_trace(void)
{
    if (trace_file != NULL && !trace_stdout) fclose(trace_file);
    trace_file = NULL; trace_stdout = 0;
}
static void run_simulation(const Config *config)
{
    horizon = config->hours;
    maxlist = MAX_LIST; maxatr = MAX_ATTR; init_simlib();
    seed_offset(config->seed_offset);
    bus_state = IN_TRANSIT; service_state = IDLE; stop = 3; next_id = 1;
    memset(arrivals, 0, sizeof arrivals); memset(boarding_started, 0, sizeof boarding_started);
    memset(boarded, 0, sizeof boarded); memset(completed, 0, sizeof completed);
    dwell_started = dwell_completed = departures_from_3 = 0;
    timest(0.0, OCCUPANCY);
    for (int origin = 1; origin <= 3; ++origin) schedule_arrival(origin);
    trace_event("SIM_START", 3, 0, 0, 0); initial_departure();
    while (list_size[LIST_EVENT] > 0) {
        if (head[LIST_EVENT]->value[EVENT_TIME] > horizon) break;
        timing(); process_event();
    }
    /* Do not drain: close all time averages and completed-only samples at H. */
    sim_time = horizon; trace_event("SIM_END", stop, 0, 0, 0);
}
static void print_report(const Config *config)
{
    Summary s; long long total_arrivals = 0, total_completed = 0, queue = 0;
    int onbus = list_size[BUS_LIST], boarding = service_state == BOARDING;
    long long rhs, censored; int pass;

    printf("SIMLIB bus simulation (Law 5e, Problem 2.38)\n");
    printf("horizon_hours=%.9f speed_mph=%.3f capacity=%d dwell_minutes=5\n",
           config->hours, SPEED_MPH, CAPACITY);
    printf("seed_offset=%lld route=3->1->2->3\n", config->seed_offset);
    printf("\nCounts through the horizon (boarded means boarding completed):\n");
    for (int origin = 1; origin <= 3; ++origin) {
        long long origin_censored = arrivals[origin] - completed[origin];
        printf("origin %d: arrivals=%lld boarding_started=%lld boarded=%lld completed=%lld "
               "right_censored=%lld\n", origin, arrivals[origin],
               boarding_started[origin], boarded[origin], completed[origin], origin_censored);
        total_arrivals += arrivals[origin]; total_completed += completed[origin];
    }
    for (int location = 1; location <= 3; ++location) queue += list_size[location];
    censored = total_arrivals - total_completed;
    rhs = total_completed + queue + onbus + boarding;
    pass = total_arrivals == rhs && onbus <= CAPACITY;
    printf("end_inventory: queue=%lld onbus=%d boarding_in_service=%d "
           "unload_in_service_in_onbus=%d right_censored=%lld\n", queue, onbus,
           boarding, service_state == UNLOADING, censored);
    printf("conservation: arrived=%lld completed+queue+onbus+boarding=%lld status=%s\n",
           total_arrivals, rhs, pass ? "PASS" : "FAIL");

    printf("\nQueue length (time-weighted, people):\n");
    for (int location = 1; location <= 3; ++location) {
        filest(location);
        printf("queue location %d: avg=%.9f max=%.9f\n", location,
               clean_stat(transfer[1]), clean_stat(transfer[2]));
    }
    level_stat(OCCUPANCY, &s);
    printf("occupancy: avg=%.9f max=%.9f people\n", s.average, s.maximum);
    printf("capacity_check: max=%.9f limit=%d status=%s\n", s.maximum, CAPACITY,
           s.maximum <= CAPACITY + TIME_EPSILON ? "PASS" : "FAIL");

    printf("\nQueue delay (arrival to boarding start, hours):\n");
    for (int origin = 1; origin <= 3; ++origin) {
        sample_stat(DELAY_1 + origin - 1, &s);
        printf("delay origin %d: n=%lld avg=%.9f max=%.9f min=%.9f\n", origin,
               s.n, s.average, s.maximum, s.minimum);
    }
    printf("\nDwell (arrival to departure, hours; completed dwells only):\n");
    for (int location = 1; location <= 3; ++location) {
        sample_stat(DWELL_1 + location - 1, &s);
        printf("dwell location %d: n=%lld avg=%.9f max=%.9f min=%.9f\n", location,
               s.n, s.average, s.maximum, s.minimum);
    }
    printf("dwell_samples: completed=%lld right_censored=%lld\n", dwell_completed,
           dwell_started - dwell_completed);

    sample_stat(LOOP, &s);
    printf("\nLoop (departure from 3 to next departure from 3, hours):\n");
    printf("loop_hours: n=%lld avg=%.9f max=%.9f min=%.9f\n", s.n, s.average,
           s.maximum, s.minimum);
    printf("loop_samples: started=%lld completed=%lld right_censored=%lld\n",
           departures_from_3, s.n, departures_from_3 - s.n);

    printf("\nSystem time (arrival to unload completion, hours; completed only):\n");
    for (int origin = 1; origin <= 3; ++origin) {
        sample_stat(SYSTEM_1 + origin - 1, &s);
        printf("system origin %d: n=%lld avg=%.9f max=%.9f min=%.9f\n", origin,
               s.n, s.average, s.maximum, s.minimum);
    }
    printf("\nNotes: unload-in-progress remains in onbus; boarding-in-progress is the "
           "separate conservation bucket.\n");
}

int main(int argc, char **argv)
{
    Config config; int status = parse_args(argc, argv, &config);
    if (status > 0) return EXIT_SUCCESS;
    if (status < 0 || open_trace(config.trace) != 0) return EXIT_FAILURE;
    run_simulation(&config); print_report(&config); close_trace(); cleanup_simlib();
    return EXIT_SUCCESS;
}
