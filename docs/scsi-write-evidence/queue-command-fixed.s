
/work/kernel-out/vmlinux:     file format elf32-m68k


Disassembly of section .text:

00105a7c <queue_command>:
  105a7c:	4e56 fff0      	linkw %fp,#-16
  105a80:	48e7 3e3c      	moveml %d2-%d6/%a2-%a5,%sp@-
  105a84:	266e 0008      	moveal %fp@(8),%a3
  105a88:	246e 000c      	moveal %fp@(12),%a2
  105a8c:	242a 008a      	movel %a2@(138),%d2
  105a90:	42ae fff2      	clrl %fp@(-14)
  105a94:	422e fff0      	clrb %fp@(-16)
  105a98:	2542 009a      	movel %d2,%a2@(154)
  105a9c:	4a39 0034 716c 	tstb 34716c <write_id1>
  105aa2:	6762           	beqs 105b06 <queue_command+0x8a>
  105aa4:	2052           	moveal %a2@,%a0
  105aa6:	7001           	moveq #1,%d0
  105aa8:	b0a8 0054      	cmpl %a0@(84),%d0
  105aac:	57c1           	seq %d1
  105aae:	4881           	extw %d1
  105ab0:	48c1           	extl %d1
  105ab2:	4481           	negl %d1
  105ab4:	306a 0058      	moveaw %a2@(88),%a0
  105ab8:	102a 005e      	moveb %a2@(94),%d0
  105abc:	1600           	moveb %d0,%d3
  105abe:	ea0b           	lsrb #5,%d3
  105ac0:	0283 0000 00ff 	andil #255,%d3
  105ac6:	43f9 0024 66bc 	lea 2466bc <scsi_command_size_tbl>,%a1
  105acc:	1631 3800      	moveb %a1@(0,%d3:l),%d3
  105ad0:	0243 00ff      	andiw #255,%d3
  105ad4:	49f9 0020 80ca 	lea 2080ca <scsi_done>,%a4
  105ada:	b648           	cmpw %a0,%d3
  105adc:	672c           	beqs 105b0a <queue_command+0x8e>
  105ade:	7224           	moveq #36,%d1
  105ae0:	7005           	moveq #5,%d0
  105ae2:	42a7           	clrl %sp@-
  105ae4:	2f01           	movel %d1,%sp@-
  105ae6:	2f00           	movel %d0,%sp@-
  105ae8:	42a7           	clrl %sp@-
  105aea:	2f0a           	movel %a2,%sp@-
  105aec:	4eb9 0020 6ae2 	jsr 206ae2 <scsi_build_sense>
  105af2:	2f0a           	movel %a2,%sp@-
  105af4:	4e94           	jsr %a4@
  105af6:	4fef 0018      	lea %sp@(24),%sp
  105afa:	7000           	moveq #0,%d0
  105afc:	4cee 3c7c ffcc 	moveml %fp@(-52),%d2-%d6/%a2-%a5
  105b02:	4e5e           	unlk %fp
  105b04:	4e75           	rts
  105b06:	7200           	moveq #0,%d1
  105b08:	60aa           	bras 105ab4 <queue_command+0x38>
  105b0a:	4bea 005e      	lea %a2@(94),%a5
  105b0e:	7600           	moveq #0,%d3
  105b10:	3608           	movew %a0,%d3
  105b12:	4a32 385d      	tstb %a2@(5d,%d3:l)
  105b16:	66c6           	bnes 105ade <queue_command+0x62>
  105b18:	0c00 002a      	cmpib #42,%d0
  105b1c:	6700 0086      	beqw 105ba4 <queue_command+0x128>
  105b20:	6250           	bhis 105b72 <queue_command+0xf6>
  105b22:	0c00 001e      	cmpib #30,%d0
  105b26:	6228           	bhis 105b50 <queue_command+0xd4>
  105b28:	7800           	moveq #0,%d4
  105b2a:	1800           	moveb %d0,%d4
  105b2c:	7601           	moveq #1,%d3
  105b2e:	e9ab           	lsll %d4,%d3
  105b30:	2803           	movel %d3,%d4
  105b32:	0284 0404 0108 	andil #67371272,%d4
  105b38:	6622           	bnes 105b5c <queue_command+0xe0>
  105b3a:	0283 4000 0001 	andil #1073741825,%d3
  105b40:	6600 0116      	bnew 105c58 <queue_command+0x1dc>
  105b44:	0c00 000a      	cmpib #10,%d0
  105b48:	675a           	beqs 105ba4 <queue_command+0x128>
  105b4a:	7227           	moveq #39,%d1
  105b4c:	7007           	moveq #7,%d0
  105b4e:	6092           	bras 105ae2 <queue_command+0x66>
  105b50:	0c00 0025      	cmpib #37,%d0
  105b54:	6706           	beqs 105b5c <queue_command+0xe0>
  105b56:	0c00 0028      	cmpib #40,%d0
  105b5a:	66ee           	bnes 105b4a <queue_command+0xce>
  105b5c:	7602           	moveq #2,%d3
  105b5e:	b6aa 005a      	cmpl %a2@(90),%d3
  105b62:	6600 ff7a      	bnew 105ade <queue_command+0x62>
  105b66:	0c82 0000 1000 	cmpil #4096,%d2
  105b6c:	637c           	blss 105bea <queue_command+0x16e>
  105b6e:	6000 0088      	braw 105bf8 <queue_command+0x17c>
  105b72:	0c00 ff9e      	cmpib #-98,%d0
  105b76:	6700 00ec      	beqw 105c64 <queue_command+0x1e8>
  105b7a:	621c           	bhis 105b98 <queue_command+0x11c>
  105b7c:	0c00 0035      	cmpib #53,%d0
  105b80:	6700 00ae      	beqw 105c30 <queue_command+0x1b4>
  105b84:	0c00 0034      	cmpib #52,%d0
  105b88:	63c0           	blss 105b4a <queue_command+0xce>
  105b8a:	0c00 005a      	cmpib #90,%d0
  105b8e:	67cc           	beqs 105b5c <queue_command+0xe0>
  105b90:	0c00 ff88      	cmpib #-120,%d0
  105b94:	66b4           	bnes 105b4a <queue_command+0xce>
  105b96:	60c4           	bras 105b5c <queue_command+0xe0>
  105b98:	0200 fff7      	andib #-9,%d0
  105b9c:	0c00 ffa0      	cmpib #-96,%d0
  105ba0:	66a8           	bnes 105b4a <queue_command+0xce>
  105ba2:	60b8           	bras 105b5c <queue_command+0xe0>
  105ba4:	4a81           	tstl %d1
  105ba6:	67a2           	beqs 105b4a <queue_command+0xce>
  105ba8:	122a 005f      	moveb %a2@(95),%d1
  105bac:	0c00 000a      	cmpib #10,%d0
  105bb0:	6658           	bnes 105c0a <queue_command+0x18e>
  105bb2:	0c01 001f      	cmpib #31,%d1
  105bb6:	6200 ff26      	bhiw 105ade <queue_command+0x62>
  105bba:	122a 0062      	moveb %a2@(98),%d1
  105bbe:	203c 0000 0100 	movel #256,%d0
  105bc4:	4a01           	tstb %d1
  105bc6:	6704           	beqs 105bcc <queue_command+0x150>
  105bc8:	7000           	moveq #0,%d0
  105bca:	1001           	moveb %d1,%d0
  105bcc:	7201           	moveq #1,%d1
  105bce:	b2aa 005a      	cmpl %a2@(90),%d1
  105bd2:	6600 ff0a      	bnew 105ade <queue_command+0x62>
  105bd6:	2200           	movel %d0,%d1
  105bd8:	5381           	subql #1,%d1
  105bda:	e689           	lsrl #3,%d1
  105bdc:	6600 ff00      	bnew 105ade <queue_command+0x62>
  105be0:	7209           	moveq #9,%d1
  105be2:	e3a8           	lsll %d1,%d0
  105be4:	b082           	cmpl %d2,%d0
  105be6:	6600 fef6      	bnew 105ade <queue_command+0x62>
  105bea:	2052           	moveal %a2@,%a0
  105bec:	2628 005c      	movel %a0@(92),%d3
  105bf0:	86a8 0060      	orl %a0@(96),%d3
  105bf4:	6700 008c      	beqw 105c82 <queue_command+0x206>
  105bf8:	257c 0007 0000 	movel #458752,%a2@(182)
  105bfe:	00b6 
  105c00:	2f0a           	movel %a2,%sp@-
  105c02:	4e94           	jsr %a4@
  105c04:	588f           	addql #4,%sp
  105c06:	6000 fef2      	braw 105afa <queue_command+0x7e>
  105c0a:	4a01           	tstb %d1
  105c0c:	6600 fed0      	bnew 105ade <queue_command+0x62>
  105c10:	4a2a 0064      	tstb %a2@(100)
  105c14:	6600 fec8      	bnew 105ade <queue_command+0x62>
  105c18:	102a 0065      	moveb %a2@(101),%d0
  105c1c:	1d40 fffa      	moveb %d0,%fp@(-6)
  105c20:	102a 0066      	moveb %a2@(102),%d0
  105c24:	1d40 fffb      	moveb %d0,%fp@(-5)
  105c28:	7000           	moveq #0,%d0
  105c2a:	302e fffa      	movew %fp@(-6),%d0
  105c2e:	609c           	bras 105bcc <queue_command+0x150>
  105c30:	4a81           	tstl %d1
  105c32:	6700 ff16      	beqw 105b4a <queue_command+0xce>
  105c36:	4a2a 005f      	tstb %a2@(95)
  105c3a:	6600 fea2      	bnew 105ade <queue_command+0x62>
  105c3e:	4a2a 0064      	tstb %a2@(100)
  105c42:	6600 fe9a      	bnew 105ade <queue_command+0x62>
  105c46:	7003           	moveq #3,%d0
  105c48:	b0aa 005a      	cmpl %a2@(90),%d0
  105c4c:	6600 fe90      	bnew 105ade <queue_command+0x62>
  105c50:	4a82           	tstl %d2
  105c52:	6796           	beqs 105bea <queue_command+0x16e>
  105c54:	6000 fe88      	braw 105ade <queue_command+0x62>
  105c58:	7203           	moveq #3,%d1
  105c5a:	b2aa 005a      	cmpl %a2@(90),%d1
  105c5e:	6600 fe7e      	bnew 105ade <queue_command+0x62>
  105c62:	60ec           	bras 105c50 <queue_command+0x1d4>
  105c64:	102a 005f      	moveb %a2@(95),%d0
  105c68:	0200 001f      	andib #31,%d0
  105c6c:	0c00 0010      	cmpib #16,%d0
  105c70:	6600 fe6c      	bnew 105ade <queue_command+0x62>
  105c74:	7002           	moveq #2,%d0
  105c76:	b0aa 005a      	cmpl %a2@(90),%d0
  105c7a:	6600 fe62      	bnew 105ade <queue_command+0x62>
  105c7e:	6000 fee6      	braw 105b66 <queue_command+0xea>
  105c82:	7206           	moveq #6,%d1
  105c84:	b2a8 0054      	cmpl %a0@(84),%d1
  105c88:	6500 ff6e      	bcsw 105bf8 <queue_command+0x17c>
  105c8c:	280b           	movel %a3,%d4
  105c8e:	0684 0000 0388 	addil #904,%d4
  105c94:	2f04           	movel %d4,%sp@-
  105c96:	4eb9 0023 26e4 	jsr 2326e4 <mutex_lock>
  105c9c:	588f           	addql #4,%sp
  105c9e:	7601           	moveq #1,%d3
  105ca0:	b6aa 005a      	cmpl %a2@(90),%d3
  105ca4:	6636           	bnes 105cdc <queue_command+0x260>
  105ca6:	2f02           	movel %d2,%sp@-
  105ca8:	2f2b 0390      	movel %a3@(912),%sp@-
  105cac:	2f2a 0082      	movel %a2@(130),%sp@-
  105cb0:	2f2a 007e      	movel %a2@(126),%sp@-
  105cb4:	4eb9 001c 6db2 	jsr 1c6db2 <sg_copy_to_buffer>
  105cba:	4fef 0010      	lea %sp@(16),%sp
  105cbe:	b480           	cmpl %d0,%d2
  105cc0:	671a           	beqs 105cdc <queue_command+0x260>
  105cc2:	257c 0007 0000 	movel #458752,%a2@(182)
  105cc8:	00b6 
  105cca:	2f04           	movel %d4,%sp@-
  105ccc:	4eb9 0023 2844 	jsr 232844 <mutex_unlock>
  105cd2:	2f0a           	movel %a2,%sp@-
  105cd4:	4e94           	jsr %a4@
  105cd6:	508f           	addql #8,%sp
  105cd8:	6000 fe20      	braw 105afa <queue_command+0x7e>
  105cdc:	486e fff0      	pea %fp@(-16)
  105ce0:	486e fff2      	pea %fp@(-14)
  105ce4:	2f2a 005a      	movel %a2@(90),%sp@-
  105ce8:	2f02           	movel %d2,%sp@-
  105cea:	2f2b 0390      	movel %a3@(912),%sp@-
  105cee:	7000           	moveq #0,%d0
  105cf0:	302a 0058      	movew %a2@(88),%d0
  105cf4:	2f00           	movel %d0,%sp@-
  105cf6:	2f0d           	movel %a5,%sp@-
  105cf8:	2052           	moveal %a2@,%a0
  105cfa:	2f28 0054      	movel %a0@(84),%sp@-
  105cfe:	2a3c 0010 5876 	movel #1071222,%d5
  105d04:	2045           	moveal %d5,%a0
  105d06:	4e90           	jsr %a0@
  105d08:	2600           	movel %d0,%d3
  105d0a:	4fef 0020      	lea %sp@(32),%sp
  105d0e:	6600 016a      	bnew 105e7a <queue_command+0x3fe>
  105d12:	262e fff2      	movel %fp@(-14),%d3
  105d16:	6700 00b0      	beqw 105dc8 <queue_command+0x34c>
  105d1a:	7002           	moveq #2,%d0
  105d1c:	b0aa 005a      	cmpl %a2@(90),%d0
  105d20:	6600 00a6      	bnew 105dc8 <queue_command+0x34c>
  105d24:	0c2a 001a 005e 	cmpib #26,%a2@(94)
  105d2a:	6620           	bnes 105d4c <queue_command+0x2d0>
  105d2c:	b083           	cmpl %d3,%d0
  105d2e:	6446           	bccs 105d76 <queue_command+0x2fa>
  105d30:	4a39 0034 716c 	tstb 34716c <write_id1>
  105d36:	670a           	beqs 105d42 <queue_command+0x2c6>
  105d38:	2052           	moveal %a2@,%a0
  105d3a:	7201           	moveq #1,%d1
  105d3c:	b2a8 0054      	cmpl %a0@(84),%d1
  105d40:	6734           	beqs 105d76 <queue_command+0x2fa>
  105d42:	206b 0390      	moveal %a3@(912),%a0
  105d46:	0028 ff80 0002 	orib #-128,%a0@(2)
  105d4c:	0c2a 005a 005e 	cmpib #90,%a2@(94)
  105d52:	6622           	bnes 105d76 <queue_command+0x2fa>
  105d54:	7003           	moveq #3,%d0
  105d56:	b083           	cmpl %d3,%d0
  105d58:	641c           	bccs 105d76 <queue_command+0x2fa>
  105d5a:	4a39 0034 716c 	tstb 34716c <write_id1>
  105d60:	670a           	beqs 105d6c <queue_command+0x2f0>
  105d62:	2052           	moveal %a2@,%a0
  105d64:	7201           	moveq #1,%d1
  105d66:	b2a8 0054      	cmpl %a0@(84),%d1
  105d6a:	670a           	beqs 105d76 <queue_command+0x2fa>
  105d6c:	206b 0390      	moveal %a3@(912),%a0
  105d70:	0028 ff80 0003 	orib #-128,%a0@(3)
  105d76:	2f03           	movel %d3,%sp@-
  105d78:	2f2b 0390      	movel %a3@(912),%sp@-
  105d7c:	2f2a 0082      	movel %a2@(130),%sp@-
  105d80:	2f2a 007e      	movel %a2@(126),%sp@-
  105d84:	4eb9 001c 6d92 	jsr 1c6d92 <sg_copy_from_buffer>
  105d8a:	4fef 0010      	lea %sp@(16),%sp
  105d8e:	b083           	cmpl %d3,%d0
  105d90:	6736           	beqs 105dc8 <queue_command+0x34c>
  105d92:	76fb           	moveq #-5,%d3
  105d94:	4879 0023 4cd4 	pea 234cd4 <__func__.0>
  105d9a:	4879 0028 e138 	pea 28e138 <_rs.1>
  105da0:	4eb9 0022 5348 	jsr 225348 <___ratelimit>
  105da6:	508f           	addql #8,%sp
  105da8:	47fa f954      	lea %pc@(1056fe <reset_bus>),%a3
  105dac:	4a80           	tstl %d0
  105dae:	6600 00de      	bnew 105e8e <queue_command+0x412>
  105db2:	4e93           	jsr %a3@
  105db4:	7407           	moveq #7,%d2
  105db6:	4842           	swap %d2
  105db8:	7292           	moveq #-110,%d1
  105dba:	b283           	cmpl %d3,%d1
  105dbc:	6600 00c8      	bnew 105e86 <queue_command+0x40a>
  105dc0:	7403           	moveq #3,%d2
  105dc2:	4842           	swap %d2
  105dc4:	6000 00c0      	braw 105e86 <queue_command+0x40a>
  105dc8:	9483           	subl %d3,%d2
  105dca:	2542 009a      	movel %d2,%a2@(154)
  105dce:	142e fff0      	moveb %fp@(-16),%d2
  105dd2:	0c02 0002      	cmpib #2,%d2
  105dd6:	6600 009a      	bnew 105e72 <queue_command+0x3f6>
  105dda:	0c2a 0003 005e 	cmpib #3,%a2@(94)
  105de0:	6700 0090      	beqw 105e72 <queue_command+0x3f6>
  105de4:	4bee fffa      	lea %fp@(-6),%a5
  105de8:	4295           	clrl %a5@
  105dea:	426e fffe      	clrw %fp@(-2)
  105dee:	422e fff1      	clrb %fp@(-15)
  105df2:	42ae fff6      	clrl %fp@(-10)
  105df6:	4878 0006      	pea 6 <_start-0xffffa>
  105dfa:	42a7           	clrl %sp@-
  105dfc:	2f0d           	movel %a5,%sp@-
  105dfe:	2c3c 0023 0b24 	movel #2296612,%d6
  105e04:	2246           	moveal %d6,%a1
  105e06:	4e91           	jsr %a1@
  105e08:	1d7c 0003 fffa 	moveb #3,%fp@(-6)
  105e0e:	1d7c 0060 fffe 	moveb #96,%fp@(-2)
  105e14:	486e fff1      	pea %fp@(-15)
  105e18:	486e fff6      	pea %fp@(-10)
  105e1c:	4878 0002      	pea 2 <_start-0xffffe>
  105e20:	4878 0060      	pea 60 <_start-0xfffa0>
  105e24:	2f2b 0390      	movel %a3@(912),%sp@-
  105e28:	4878 0006      	pea 6 <_start-0xffffa>
  105e2c:	2f0d           	movel %a5,%sp@-
  105e2e:	2052           	moveal %a2@,%a0
  105e30:	2f28 0054      	movel %a0@(84),%sp@-
  105e34:	2045           	moveal %d5,%a0
  105e36:	4e90           	jsr %a0@
  105e38:	2600           	movel %d0,%d3
  105e3a:	4fef 002c      	lea %sp@(44),%sp
  105e3e:	663a           	bnes 105e7a <queue_command+0x3fe>
  105e40:	4a2e fff1      	tstb %fp@(-15)
  105e44:	6600 ff4c      	bnew 105d92 <queue_command+0x316>
  105e48:	4878 0060      	pea 60 <_start-0xfffa0>
  105e4c:	42a7           	clrl %sp@-
  105e4e:	2f2a 00a2      	movel %a2@(162),%sp@-
  105e52:	2246           	moveal %d6,%a1
  105e54:	4e91           	jsr %a1@
  105e56:	262e fff6      	movel %fp@(-10),%d3
  105e5a:	2f03           	movel %d3,%sp@-
  105e5c:	2f2b 0390      	movel %a3@(912),%sp@-
  105e60:	2f2a 00a2      	movel %a2@(162),%sp@-
  105e64:	4eb9 0023 0968 	jsr 230968 <memcpy>
  105e6a:	2543 009e      	movel %d3,%a2@(158)
  105e6e:	4fef 0018      	lea %sp@(24),%sp
  105e72:	0282 0000 00ff 	andil #255,%d2
  105e78:	600c           	bras 105e86 <queue_command+0x40a>
  105e7a:	7401           	moveq #1,%d2
  105e7c:	4842           	swap %d2
  105e7e:	70ed           	moveq #-19,%d0
  105e80:	b083           	cmpl %d3,%d0
  105e82:	6600 ff10      	bnew 105d94 <queue_command+0x318>
  105e86:	2542 00b6      	movel %d2,%a2@(182)
  105e8a:	6000 fe3e      	braw 105cca <queue_command+0x24e>
  105e8e:	1439 00e9 602f 	moveb e9602f <__bss_stop+0xb26377>,%d2
  105e94:	1239 00e9 602b 	moveb e9602b <__bss_stop+0xb26373>,%d1
  105e9a:	1039 00e9 6029 	moveb e96029 <__bss_stop+0xb26371>,%d0
  105ea0:	0282 0000 00ff 	andil #255,%d2
  105ea6:	2f02           	movel %d2,%sp@-
  105ea8:	0281 0000 00ff 	andil #255,%d1
  105eae:	2f01           	movel %d1,%sp@-
  105eb0:	0280 0000 00ff 	andil #255,%d0
  105eb6:	2f00           	movel %d0,%sp@-
  105eb8:	2f03           	movel %d3,%sp@-
  105eba:	7000           	moveq #0,%d0
  105ebc:	102a 005e      	moveb %a2@(94),%d0
  105ec0:	2f00           	movel %d0,%sp@-
  105ec2:	2052           	moveal %a2@,%a0
  105ec4:	2f28 0054      	movel %a0@(84),%sp@-
  105ec8:	4879 0027 6be8 	pea 276be8 <kallsyms_seqs_of_names+0x9538>
  105ece:	4eb9 0010 1322 	jsr 101322 <_printk>
  105ed4:	4e93           	jsr %a3@
  105ed6:	4fef 001c      	lea %sp@(28),%sp
  105eda:	6000 fed8      	braw 105db4 <queue_command+0x338>

Disassembly of section .init.text:
