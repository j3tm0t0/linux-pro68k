CC = m68k-xelf-gcc
CFLAGS = -m68000 -Os -Wall -Wextra -fomit-frame-pointer
../artifacts/LOADLIN.X: start.S loadlin.c
	$(CC) $(CFLAGS) -nostartfiles -Wl,-e,_start -s -o $@ start.S loadlin.c
