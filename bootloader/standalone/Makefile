AS = m68k-xelf-as
LD = m68k-xelf-ld
OBJCOPY = m68k-xelf-objcopy
OUT = ../../artifacts
all: $(OUT)/pro68k-ipl.bin
$(OUT)/pro68k-ipl.o: ipl.S
	mkdir -p $(OUT)
	$(AS) -m68000 -o $@ $<
$(OUT)/pro68k-ipl.elf: $(OUT)/pro68k-ipl.o
	$(LD) -Ttext=0x2000 -e _start -o $@ $<
$(OUT)/pro68k-ipl.bin: $(OUT)/pro68k-ipl.elf
	$(OBJCOPY) -O binary $< $@
	python3 -c "from pathlib import Path; p=Path('$@'); assert p.stat().st_size <= 1024, p.stat().st_size"
.PHONY: all
