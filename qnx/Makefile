CORE=safety_bridge.c command_validator.c safety_policy.c heartbeat.c watchdog.c state_machine.c event_codes.c
CFLAGS=-std=c11 -O2 -Wall -Wextra -Werror
CC?=cc
QCC?=qcc
QNX_VARIANT?=gcc_ntox86_64
all: bridge-linux
bridge-linux: linux_main.c $(CORE) bridge.h
	$(CC) $(CFLAGS) -o $@ linux_main.c $(CORE)
bridge-qnx: qnx_main.c $(CORE) bridge.h
	$(QCC) -V$(QNX_VARIANT) $(CFLAGS) -o $@ qnx_main.c $(CORE) -pthread
clean:
	rm -f bridge-linux bridge-qnx
.PHONY: all clean
