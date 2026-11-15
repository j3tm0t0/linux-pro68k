
/project/build/write-fault-code.bin:     file format binary


Disassembly of section .data:

00105bee <.data>:
  105bee:	4a01           	tstb %d1
  105bf0:	66f4           	bnes 0x105be6
  105bf2:	4a2a 0064      	tstb %a2@(100)
  105bf6:	66ee           	bnes 0x105be6
  105bf8:	7000           	moveq #0,%d0
  105bfa:	302a 0065      	movew %a2@(101),%d0
