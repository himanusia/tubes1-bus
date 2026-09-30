CC ?= cc
CFLAGS ?= -std=c11 -Wall -Wextra -Wpedantic -O2
CPPFLAGS ?= -Ivendor
LDLIBS ?= -lm

.PHONY: all test asan clean

all: bus tests

bus: bus.c vendor/simlib.c vendor/simlib.h vendor/simlibdefs.h
	$(CC) $(CPPFLAGS) $(CFLAGS) -o $@ bus.c vendor/simlib.c $(LDLIBS)

tests: tests.c
	$(CC) $(CFLAGS) -o $@ tests.c

test: bus tests
	./tests

asan: bus.c vendor/simlib.c vendor/simlib.h vendor/simlibdefs.h
	$(CC) $(CPPFLAGS) -std=c11 -Wall -Wextra -Wpedantic -O1 -g \
		-fsanitize=address,undefined -fno-omit-frame-pointer \
		-o bus-asan bus.c vendor/simlib.c $(LDLIBS)
	ASAN_OPTIONS=detect_leaks=0 ./bus-asan --hours 4 --seed 0

clean:
	rm -f bus tests bus-asan
	rm -rf bus-asan.dSYM
