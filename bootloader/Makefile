CC = m68k-xelf-gcc
CFLAGS = -m68000 -Os -Wall -Wextra -fomit-frame-pointer
../artifacts/LOADLINU.X: start.S loadlinu.c
	$(CC) $(CFLAGS) -nostartfiles -Wl,-e,_start -s -o $@ start.S loadlinu.c
