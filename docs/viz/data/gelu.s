	.file	"kernel.cc"
	.section	.text.gelu_lut_bf16_512,"ax",@progbits
	.globl	gelu_lut_bf16_512               // -- Begin function gelu_lut_bf16_512
	.p2align	4
	.type	gelu_lut_bf16_512,@function
gelu_lut_bf16_512:                      // @gelu_lut_bf16_512
// %bb.0:                               // %entry
	nopa	;		nopb	;		jl	#_ZN12_GLOBAL__N_120km_gelu_lut_4e2d40c0ILi512EEEvPK8bfloat16PS1_;		nops	
	nop	                                //  Delay Slot 5
	paddxm	 [sp], #64                      //  Delay Slot 4
	st	 lr, [sp, #-64]                 // 4-byte Folded Spill Delay Slot 3
	nop	                                //  Delay Slot 2
	event	#0                              //  Delay Slot 1
	lda	 lr, [sp, #-64];		nopb	;		nops	;		event	#1;		nopm	;		nopv	 // 4-byte Folded Reload
	nopx	
	nop	
	nop	
	nop	
	nop	
	nop	
	ret	lr
	nop	                                //  Delay Slot 5
	nop	                                //  Delay Slot 4
	nop	                                //  Delay Slot 3
	paddxm	 [sp], #-64                     //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end0:
	.size	gelu_lut_bf16_512, .Lfunc_end0-gelu_lut_bf16_512
                                        // -- End function
	.section	.text._ZN12_GLOBAL__N_120km_gelu_lut_4e2d40c0ILi512EEEvPK8bfloat16PS1_,"ax",@progbits
	.p2align	4                               // -- Begin function _ZN12_GLOBAL__N_120km_gelu_lut_4e2d40c0ILi512EEEvPK8bfloat16PS1_
	.type	_ZN12_GLOBAL__N_120km_gelu_lut_4e2d40c0ILi512EEEvPK8bfloat16PS1_,@function
_ZN12_GLOBAL__N_120km_gelu_lut_4e2d40c0ILi512EEEvPK8bfloat16PS1_: // @_ZN12_GLOBAL__N_120km_gelu_lut_4e2d40c0ILi512EEEvPK8bfloat16PS1_
// %bb.0:                               // %entry
	movxm	r0, #2147450879
	nopa	;		movs	p3, p0;		movxm	ls, #.LBB1_1
	vldb	 x10, [p3], #64;		movxm	le, #.L_LEnd0
	vbcst.32	 x0, r0
	vldb	 x10, [p3], #64;		movxm	r0, #16640
	mova	r0, #16;		vbcst.16	 x2, r0
	nopa	;		vldb	 x10, [p3], #64;		nops	;		nopx	;		add.nc	lc, r0, #-5;		nopv	
	nopa	;		nopb	;		nops	;		nopxm	;		nopv	
	nopa	;		vldb	 x10, [p3], #64;		nops	;		nopx	;		mov	crrnd, #12;		nopv	
	nopa	;		nopb	;		nops	;		nopx	;		vband	 x1, x10, x0;		nopv	
	nopa	;		vldb	 x10, [p3], #64;		nops	;		nopx	;		vmin_ge.bf16	 x3, r16, x1, x2;		nopv	
	nopa	;		nopb	;		movs	p2, p1;		nopx	;		vband	 x1, x10, x0;		nopv	
.LBB1_1:                                // %for.body
                                        // =>This Inner Loop Header: Depth=1
	nopa	;		vldb	 x10, [p3], #64;		vst	 x3, [p2], #64;		nopx	;		vmin_ge.bf16	 x3, r16, x1, x2;		nopv	
.L_LEnd0:
	nopa	;		nopb	;		nops	;		nopx	;		vband	 x1, x10, x0;		nopv	
// %bb.2:                               // %for.cond.cleanup
	nopa	;		nopb	;		vst	 x3, [p2], #64;		nopx	;		vmin_ge.bf16	 x3, r16, x1, x2;		nopv	
	nopa	;		movs	p3, p1;		nopx	;		vband	 x1, x10, x0
	vst	 x3, [p2], #64;		vmin_ge.bf16	 x3, r16, x1, x2
	vband	 x1, x10, x0
	vst	 x3, [p2], #64;		vmin_ge.bf16	 x3, r16, x1, x2
	vband	 x1, x10, x0
	vst	 x3, [p2], #64;		vmin_ge.bf16	 x3, r16, x1, x2
	j	#_ZN12_GLOBAL__N_120km_gelu_tab_b8cb1724ILi512EEEvPK8bfloat16S3_S3_PS1_
	vst	 x3, [p2], #64                  //  Delay Slot 5
	mov	p2, p1                          //  Delay Slot 4
	nop	                                //  Delay Slot 3
	nop	                                //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end1:
	.size	_ZN12_GLOBAL__N_120km_gelu_lut_4e2d40c0ILi512EEEvPK8bfloat16PS1_, .Lfunc_end1-_ZN12_GLOBAL__N_120km_gelu_lut_4e2d40c0ILi512EEEvPK8bfloat16PS1_
                                        // -- End function
	.section	.text._ZN12_GLOBAL__N_120km_gelu_tab_b8cb1724ILi512EEEvPK8bfloat16S3_S3_PS1_,"ax",@progbits
	.p2align	4                               // -- Begin function _ZN12_GLOBAL__N_120km_gelu_tab_b8cb1724ILi512EEEvPK8bfloat16S3_S3_PS1_
	.type	_ZN12_GLOBAL__N_120km_gelu_tab_b8cb1724ILi512EEEvPK8bfloat16S3_S3_PS1_,@function
_ZN12_GLOBAL__N_120km_gelu_tab_b8cb1724ILi512EEEvPK8bfloat16S3_S3_PS1_: // @_ZN12_GLOBAL__N_120km_gelu_tab_b8cb1724ILi512EEEvPK8bfloat16S3_S3_PS1_
// %bb.0:                               // %entry
	nopa	;		movxm	r1, ##_ZN12_GLOBAL__N_123km_gelu_tab_ab_b8cb1724E
	movxm	r0, #-2048
	movxm	p4, ##_ZN12_GLOBAL__N_123km_gelu_tab_cd_b8cb1724E
	add	 r1, r1, r0
	vbcst.32	 x2, r1
	vlda	 x3, [p1], #64;		mov	r1, p4
	vlda	 x3, [p2], #64;		add	 r0, r1, r0
	vbcst.32	 x4, r0
	movxm	r0, #16256
	vbcst.16	 x0, r0
	movxm	r0, #1098907648
	mova	r0, #828;		vbcst.32	 x6, r0
	vmov	bmll0, x6;		vmac.f	dm3, dm0, x3, x0, r0
	vmov	bmlh0, x6
	nop	
	nop	
	nop	
	nop	
	vconv.bf16.fp32	 x10, cml3
	vlda	 x3, [p1], #64;		mov	s0, #7
	vlda	 x3, [p2], #64;		nopb	;		vfloor.s32.bf16	x7, wl10, s0;		movxm	r16, #52428;		vmsc.f	dm2, dm0, x10, x0, r0
	vfloor.s32.bf16	x7, wh10, s0;		vsel.32	 x2, x2, x4, r16
	vldb	 x11, [p0], #64;		vadd.32	 x9, x7, x2
	vadd.32	 x7, x7, x2
	vldb.4x64.lo	 wl7, wl9;		vmac.f	dm3, dm2, x3, x0, r0
	vldb.4x64.hi	 wh7, wl9
	vldb.4x64.lo	 wl5, wh9;		vmac.f	dm3, dm0, x3, x0, r0
	vldb.4x64.hi	 wh5, wh9
	vldb.4x64.lo	 wl10, wl7
	vldb.4x64.hi	 wh10, wl7
	vldb.4x64.lo	 wl5, wh7;		vconv.bf16.fp32	 x1, cml3
	vldb.4x64.hi	 wh5, wh7
	mova	r3, #0;		vconv.bf16.fp32	 x10, cml3;		vmul.f	dm3, x1, x1, r0
	vlda	 x3, [p1], #64;		movx	r1, #24;		vbcst.16	 x4, r3
	vlda	 x3, [p2], #64;		nopb	;		vfloor.s32.bf16	x7, wl10, s0;		movx	r2, #5;		vshuffle	x8, x7, x5, r1;		vmsc.f	dm2, dm0, x10, x0, r0
	vfloor.s32.bf16	x7, wh10, s0;		vshuffle	bmll1, x7, x5, r2
	vldb	 x11, [p0], #64;		vadd.32	 x9, x7, x2
	vadd.32	 x7, x7, x2
	vldb.4x64.lo	 wl7, wl9;		vshuffle	bmlh1, x10, x5, r2;		vmac.f	dm3, dm2, x3, x0, r0
	mova	r3, #11;		vldb.4x64.hi	 wh7, wl9;		vshuffle	x6, x10, x5, r1
	mova	r4, #10;		vldb.4x64.lo	 wl5, wh9;		vconv.bf16.fp32	 x5, cml3;		nopx	;		vshuffle	x10, x8, x6, r3;		vmac.f	dm3, dm0, x3, x0, r0
	vldb.4x64.hi	 wh5, wh9;		vshuffle	x8, x8, x6, r4
	vldb.4x64.lo	 wl10, wl7;		vmax_lt.bf16	 x9, r16, x11, x4;		vmac.f	dm3, dm1, x10, x1, r0
	vldb.4x64.hi	 wh10, wl7
	vconv.bf16.fp32	 x1, cml3;		vldb.4x64.lo	 wl5, wh7;		movxm	ls, #.LBB2_1
	mova	r5, #16;		vldb.4x64.hi	 wh5, wh7;		movxm	le, #.L_LEnd1;		vmac.f	dm2, dm3, x8, x5, r0
	vconv.bf16.fp32	 x10, cml3;		add.nc	lc, r5, #-3;		vmul.f	dm3, x1, x1, r0
.LBB2_1:                                // %for.body
                                        // =>This Inner Loop Header: Depth=1
	vlda	 x3, [p1], #64;		nopb	;		nopxm	
	vlda	 x3, [p2], #64;		vfloor.s32.bf16	x7, wl10, s0;		vshuffle	x8, x7, x5, r1;		vmsc.f	dm2, dm0, x10, x0, r0
	vfloor.s32.bf16	x7, wh10, s0;		vshuffle	bmll1, x7, x5, r2;		vmac.f	dm3, dm2, x9, x0, r0
	vldb	 x11, [p0], #64;		vadd.32	 x9, x7, x2
	vadd.32	 x7, x7, x2
	vldb.4x64.lo	 wl7, wl9;		vshuffle	bmlh1, x10, x5, r2;		vmac.f	dm3, dm2, x3, x0, r0
	vldb.4x64.hi	 wh7, wl9;		vshuffle	x6, x10, x5, r1
	vconv.bf16.fp32	 x5, cml3;		vldb.4x64.lo	 wl5, wh9;		vshuffle	x10, x8, x6, r3;		vmac.f	dm3, dm0, x3, x0, r0
	vst.conv.bf16.fp32	 cml3, [p3], #64;		vldb.4x64.hi	 wh5, wh9;		vshuffle	x8, x8, x6, r4
	vldb.4x64.lo	 wl10, wl7;		vmax_lt.bf16	 x9, r16, x11, x4;		vmac.f	dm3, dm1, x10, x1, r0
	vldb.4x64.hi	 wh10, wl7
	vldb.4x64.lo	 wl5, wh7;		vconv.bf16.fp32	 x1, cml3
	vldb.4x64.hi	 wh5, wh7;		vmac.f	dm2, dm3, x8, x5, r0
.L_LEnd1:
	nopa	;		nopb	;		vconv.bf16.fp32	 x10, cml3;		nopxm	;		vmul.f	dm3, x1, x1, r0
// %bb.2:                               // %for.cond.cleanup
	nopa	;		nopb	;		nopx	
	vfloor.s32.bf16	x7, wl10, s0;		vshuffle	x8, x7, x5, r1;		vmsc.f	dm2, dm0, x10, x0, r0
	vfloor.s32.bf16	x7, wh10, s0;		vshuffle	bmll1, x7, x5, r2;		vmac.f	dm3, dm2, x9, x0, r0
	vldb	 x11, [p0], #64;		vadd.32	 x9, x7, x2
	vadd.32	 x7, x7, x2
	vldb.4x64.lo	 wl7, wl9;		vshuffle	bmlh1, x10, x5, r2;		vmac.f	dm3, dm2, x3, x0, r0
	vldb.4x64.hi	 wh7, wl9;		vshuffle	x6, x10, x5, r1
	vconv.bf16.fp32	 x5, cml3;		vldb.4x64.lo	 wl5, wh9;		vshuffle	x10, x8, x6, r3
	vst.conv.bf16.fp32	 cml3, [p3], #64;		vldb.4x64.hi	 wh5, wh9;		vshuffle	x8, x8, x6, r4
	vldb.4x64.lo	 wl10, wl7;		vmax_lt.bf16	 x9, r16, x11, x4;		vmac.f	dm3, dm1, x10, x1, r0
	vldb.4x64.hi	 wh10, wl7
	vldb.4x64.lo	 wl5, wh7;		vconv.bf16.fp32	 x1, cml3
	vldb.4x64.hi	 wh5, wh7;		vmac.f	dm2, dm3, x8, x5, r0
	vmul.f	dm3, x1, x1, r0
	nop	
	vshuffle	x8, x7, x5, r1
	vshuffle	bmll1, x7, x5, r2;		vmac.f	dm3, dm2, x9, x0, r0
	nop	
	nop	
	vshuffle	bmlh1, x10, x5, r2
	vshuffle	x6, x10, x5, r1
	vconv.bf16.fp32	 x5, cml3;		vshuffle	x10, x8, x6, r3
	vst.conv.bf16.fp32	 cml3, [p3], #64;		vshuffle	x8, x8, x6, r4
	vmax_lt.bf16	 x9, r16, x11, x4;		vmac.f	dm3, dm1, x10, x1, r0
	nop	
	nop	
	vmac.f	dm2, dm3, x8, x5, r0
	nop	
	nop	
	nop	
	vmac.f	dm3, dm2, x9, x0, r0
	nop	
	ret	lr
	nop	                                //  Delay Slot 5
	nop	                                //  Delay Slot 4
	nop	                                //  Delay Slot 3
	vst.conv.bf16.fp32	 cml3, [p3], #64 //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end2:
	.size	_ZN12_GLOBAL__N_120km_gelu_tab_b8cb1724ILi512EEEvPK8bfloat16S3_S3_PS1_, .Lfunc_end2-_ZN12_GLOBAL__N_120km_gelu_tab_b8cb1724ILi512EEEvPK8bfloat16S3_S3_PS1_
                                        // -- End function
	.type	_ZN12_GLOBAL__N_123km_gelu_tab_ab_b8cb1724E,@object // @_ZN12_GLOBAL__N_123km_gelu_tab_ab_b8cb1724E
	.section	.aie.bank0.km_gelu_tab_b8cb1724,"a",@progbits
	.p2align	6, 0x0
_ZN12_GLOBAL__N_123km_gelu_tab_ab_b8cb1724E:
	.word	3204464332                      // 0xbf003ecc
	.word	0                               // 0x0
	.word	3201121994                      // 0xbecd3eca
	.word	3177610146                      // 0xbd667ba2
	.word	3197910719                      // 0xbe9c3ebf
	.word	3184358540                      // 0xbdcd748c
	.word	3193716402                      // 0xbe5c3eb2
	.word	3188187705                      // 0xbe07e239
	.word	3204464332                      // 0xbf003ecc
	.word	0                               // 0x0
	.word	3201121994                      // 0xbecd3eca
	.word	3177610146                      // 0xbd667ba2
	.word	3197910719                      // 0xbe9c3ebf
	.word	3184358540                      // 0xbdcd748c
	.word	3193716402                      // 0xbe5c3eb2
	.word	3188187705                      // 0xbe07e239
	.word	3188211357                      // 0xbe083e9d
	.word	3189636132                      // 0xbe1dfc24
	.word	3179036295                      // 0xbd7c3e87
	.word	3190441214                      // 0xbe2a44fe
	.word	3133029981                      // 0xbabe3e5d
	.word	3190693564                      // 0xbe2e1ebc
	.word	1027554860                      // 0x3d3f3e2c
	.word	3190492827                      // 0xbe2b0e9b
	.word	3188211357                      // 0xbe083e9d
	.word	3189636132                      // 0xbe1dfc24
	.word	3179036295                      // 0xbd7c3e87
	.word	3190441214                      // 0xbe2a44fe
	.word	3133029981                      // 0xbabe3e5d
	.word	3190693564                      // 0xbe2e1ebc
	.word	1027554860                      // 0x3d3f3e2c
	.word	3190492827                      // 0xbe2b0e9b
	.word	1034501624                      // 0x3da93df8
	.word	3189939863                      // 0xbe229e97
	.word	1037843872                      // 0x3ddc3da0
	.word	3189132345                      // 0xbe164c39
	.word	1039809829                      // 0x3dfa3d25
	.word	3188159945                      // 0xbe0775c9
	.word	1040464923                      // 0x3e043c1b
	.word	3186531740                      // 0xbdee9d9c
	.word	1034501624                      // 0x3da93df8
	.word	3189939863                      // 0xbe229e97
	.word	1037843872                      // 0x3ddc3da0
	.word	3189132345                      // 0xbe164c39
	.word	1039809829                      // 0x3dfa3d25
	.word	3188159945                      // 0xbe0775c9
	.word	1040464923                      // 0x3e043c1b
	.word	3186531740                      // 0xbdee9d9c
	.word	1040432247                      // 0x3e03bc77
	.word	3184373123                      // 0xbdcdad83
	.word	1039777032                      // 0x3df9bd08
	.word	3182276140                      // 0xbdadae2c
	.word	1038400824                      // 0x3de4bd38
	.word	3180316584                      // 0xbd8fc7a8
	.word	1036762452                      // 0x3dcbbd54
	.word	3177806042                      // 0xbd6978da
	.word	1040432247                      // 0x3e03bc77
	.word	3184373123                      // 0xbdcdad83
	.word	1039777032                      // 0x3df9bd08
	.word	3182276140                      // 0xbdadae2c
	.word	1038400824                      // 0x3de4bd38
	.word	3180316584                      // 0xbd8fc7a8
	.word	1036762452                      // 0x3dcbbd54
	.word	3177806042                      // 0xbd6978da
	.word	1034992989                      // 0x3db0bd5d
	.word	3174692713                      // 0xbd39f769
	.word	1033223512                      // 0x3d95bd58
	.word	3172029419                      // 0xbd1153eb
	.word	1031191881                      // 0x3d76bd49
	.word	3168720389                      // 0xbcded605
	.word	1028046132                      // 0x3d46bd34
	.word	3165098645                      // 0xbca79295
	.word	1034992989                      // 0x3db0bd5d
	.word	3174692713                      // 0xbd39f769
	.word	1033223512                      // 0x3d95bd58
	.word	3172029419                      // 0xbd1153eb
	.word	1031191881                      // 0x3d76bd49
	.word	3168720389                      // 0xbcded605
	.word	1028046132                      // 0x3d46bd34
	.word	3165098645                      // 0xbca79295
	.word	1025293595                      // 0x3d1cbd1b
	.word	3161927105                      // 0xbc772dc1
	.word	1022344451                      // 0x3cefbd03
	.word	3157435958                      // 0xbc32a636
	.word	1018477780                      // 0x3cb4bcd4
	.word	3153924502                      // 0xbbfd1196
	.word	1015332009                      // 0x3c84bca9
	.word	3148844002                      // 0xbbaf8be2
	.word	1025293595                      // 0x3d1cbd1b
	.word	3161927105                      // 0xbc772dc1
	.word	1022344451                      // 0x3cefbd03
	.word	3157435958                      // 0xbc32a636
	.word	1018477780                      // 0x3cb4bcd4
	.word	3153924502                      // 0xbbfd1196
	.word	1015332009                      // 0x3c84bca9
	.word	3148844002                      // 0xbbaf8be2
	.word	1010744449                      // 0x3c3ebc81
	.word	3144572887                      // 0xbb6e5fd7
	.word	1007008835                      // 0x3c05bc43
	.word	3139327081                      // 0xbb1e5469
	.word	1001896975                      // 0x3bb7bc0f
	.word	3134036078                      // 0xbacd986e
	.word	997505993                       // 0x3b74bbc9
	.word	3129109399                      // 0xba826b97
	.word	1010744449                      // 0x3c3ebc81
	.word	3144572887                      // 0xbb6e5fd7
	.word	1007008835                      // 0x3c05bc43
	.word	3139327081                      // 0xbb1e5469
	.word	1001896975                      // 0x3bb7bc0f
	.word	3134036078                      // 0xbacd986e
	.word	997505993                       // 0x3b74bbc9
	.word	3129109399                      // 0xba826b97
	.word	992000908                       // 0x3b20bb8c
	.word	3122759845                      // 0xba2188a5
	.word	986364733                       // 0x3acabb3d
	.word	3116575885                      // 0xb9c32c8d
	.word	981187317                       // 0x3a7bbaf5
	.word	3110464929                      // 0xb965eda1
	.word	974633627                       // 0x3a17ba9b
	.word	3104042761                      // 0xb903ef09
	.word	992000908                       // 0x3b20bb8c
	.word	3122759845                      // 0xba2188a5
	.word	986364733                       // 0x3acabb3d
	.word	3116575885                      // 0xb9c32c8d
	.word	981187317                       // 0x3a7bbaf5
	.word	3110464929                      // 0xb965eda1
	.word	974633627                       // 0x3a17ba9b
	.word	3104042761                      // 0xb903ef09
	.word	967948863                       // 0x39b1ba3f
	.word	3096664722                      // 0xb8935a92
	.word	961133032                       // 0x3949b9e8
	.word	3089107012                      // 0xb8200844
	.word	954186118                       // 0x38dfb986
	.word	3081303346                      // 0xb7a8f532
	.word	946780439                       // 0x386eb917
	.word	3073195870                      // 0xb72d3f5e
	.word	967948863                       // 0x39b1ba3f
	.word	3096664722                      // 0xb8935a92
	.word	961133032                       // 0x3949b9e8
	.word	3089107012                      // 0xb8200844
	.word	954186118                       // 0x38dfb986
	.word	3081303346                      // 0xb7a8f532
	.word	946780439                       // 0x386eb917
	.word	3073195870                      // 0xb72d3f5e
	.word	939112613                       // 0x37f9b8a5
	.word	3064746662                      // 0xb6ac52a6
	.word	930723886                       // 0x3779b82e
	.word	3055961779                      // 0xb62646b3
	.word	922073007                       // 0x36f5b7af
	.word	3046868505                      // 0xb59b8619
	.word	912635695                       // 0x3665b72f
	.word	3037501811                      // 0xb50c9973
	.word	939112613                       // 0x37f9b8a5
	.word	3064746662                      // 0xb6ac52a6
	.word	930723886                       // 0x3779b82e
	.word	3055961779                      // 0xb62646b3
	.word	922073007                       // 0x36f5b7af
	.word	3046868505                      // 0xb59b8619
	.word	912635695                       // 0x3665b72f
	.word	3037501811                      // 0xb50c9973
	.word	903132836                       // 0x35d4b6a4
	.word	3027660873                      // 0xb4767049
	.word	892909082                       // 0x3538b61a
	.word	3016761957                      // 0xb3d02265
	.word	882881926                       // 0x349fb586
	.word	3005879589                      // 0xb32a1525
	.word	872461545                       // 0x3400b4e9
	.word	2995124738                      // 0xb285fa02
	.word	903132836                       // 0x35d4b6a4
	.word	3027660873                      // 0xb4767049
	.word	892909082                       // 0x3538b61a
	.word	3016761957                      // 0xb3d02265
	.word	882881926                       // 0x349fb586
	.word	3005879589                      // 0xb32a1525
	.word	872461545                       // 0x3400b4e9
	.word	2995124738                      // 0xb285fa02
	.word	860861498                       // 0x334fb43a
	.word	2982949555                      // 0xb1cc32b3
	.word	848999319                       // 0x329ab397
	.word	2970950532                      // 0xb1151b84
	.word	837268191                       // 0x31e7b2df
	.word	2958218779                      // 0xb052d61b
	.word	824160808                       // 0x311fb228
	.word	2945350381                      // 0xaf8e7aed
	.word	860861498                       // 0x334fb43a
	.word	2982949555                      // 0xb1cc32b3
	.word	848999319                       // 0x329ab397
	.word	2970950532                      // 0xb1151b84
	.word	837268191                       // 0x31e7b2df
	.word	2958218779                      // 0xb052d61b
	.word	824160808                       // 0x311fb228
	.word	2945350381                      // 0xaf8e7aed
	.word	811315559                       // 0x305bb167
	.word	2931402309                      // 0xaeb9a645
	.word	797683871                       // 0x2f8bb09f
	.word	2917670833                      // 0xade81fb1
	.word	783462345                       // 0x2eb2afc9
	.word	2903235706                      // 0xad0bdc7a
	.word	768519932                       // 0x2dceaefc
	.word	2887799024                      // 0xac2050f0
	.word	811315559                       // 0x305bb167
	.word	2931402309                      // 0xaeb9a645
	.word	797683871                       // 0x2f8bb09f
	.word	2917670833                      // 0xade81fb1
	.word	783462345                       // 0x2eb2afc9
	.word	2903235706                      // 0xad0bdc7a
	.word	768519932                       // 0x2dceaefc
	.word	2887799024                      // 0xac2050f0
	.word	754101774                       // 0x2cf2ae0e
	.word	2872161322                      // 0xab31b42a
	.word	738307368                       // 0x2c01ad28
	.word	2855961937                      // 0xaa3a8551
	.word	722250800                       // 0x2b0cac30
	.word	2839373065                      // 0xa93d6509
	.word	705080123                       // 0x2a06ab3b
	.word	2822070054                      // 0xa8355f26
	.word	754101774                       // 0x2cf2ae0e
	.word	2872161322                      // 0xab31b42a
	.word	738307368                       // 0x2c01ad28
	.word	2855961937                      // 0xaa3a8551
	.word	722250800                       // 0x2b0cac30
	.word	2839373065                      // 0xa93d6509
	.word	705080123                       // 0x2a06ab3b
	.word	2822070054                      // 0xa8355f26
	.word	688171567                       // 0x2904aa2f
	.word	2804428946                      // 0xa7283092
	.word	669493548                       // 0x27e7a92c
	.word	2786230170                      // 0xa6127f9a
	.word	651208720                       // 0x26d0a810
	.word	2767689144                      // 0xa4f795b8
	.word	631547650                       // 0x25a4a702
	.word	2747489913                      // 0xa3c35e79
	.word	688171567                       // 0x2904aa2f
	.word	2804428946                      // 0xa7283092
	.word	669493548                       // 0x27e7a92c
	.word	2786230170                      // 0xa6127f9a
	.word	651208720                       // 0x26d0a810
	.word	2767689144                      // 0xa4f795b8
	.word	631547650                       // 0x25a4a702
	.word	2747489913                      // 0xa3c35e79
	.word	612869573                       // 0x2487a5c5
	.word	2727743598                      // 0xa296106e
	.word	591373473                       // 0x233fa4a1
	.word	2706743981                      // 0xa155a2ad
	.word	571450203                       // 0x220fa35b
	.word	2685707059                      // 0xa014a333
	.word	548774434                       // 0x20b5a222
	.word	2663266456                      // 0x9ebe3898
	.word	612869573                       // 0x2487a5c5
	.word	2727743598                      // 0xa296106e
	.word	591373473                       // 0x233fa4a1
	.word	2706743981                      // 0xa155a2ad
	.word	571450203                       // 0x220fa35b
	.word	2685707059                      // 0xa014a333
	.word	548774434                       // 0x20b5a222
	.word	2663266456                      // 0x9ebe3898
	.word	524853543                       // 0x1f48a127
	.word	2641025921                      // 0x9d6adb81
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	524853543                       // 0x1f48a127
	.word	2641025921                      // 0x9d6adb81
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.size	_ZN12_GLOBAL__N_123km_gelu_tab_ab_b8cb1724E, 1088

	.type	_ZN12_GLOBAL__N_123km_gelu_tab_cd_b8cb1724E,@object // @_ZN12_GLOBAL__N_123km_gelu_tab_cd_b8cb1724E
	.section	.aie.bank1.km_gelu_tab_b8cb1724,"a",@progbits
	.p2align	6, 0x0
_ZN12_GLOBAL__N_123km_gelu_tab_cd_b8cb1724E:
	.word	3204464332                      // 0xbf003ecc
	.word	0                               // 0x0
	.word	3201121994                      // 0xbecd3eca
	.word	3177610146                      // 0xbd667ba2
	.word	3197910719                      // 0xbe9c3ebf
	.word	3184358540                      // 0xbdcd748c
	.word	3193716402                      // 0xbe5c3eb2
	.word	3188187705                      // 0xbe07e239
	.word	3204464332                      // 0xbf003ecc
	.word	0                               // 0x0
	.word	3201121994                      // 0xbecd3eca
	.word	3177610146                      // 0xbd667ba2
	.word	3197910719                      // 0xbe9c3ebf
	.word	3184358540                      // 0xbdcd748c
	.word	3193716402                      // 0xbe5c3eb2
	.word	3188187705                      // 0xbe07e239
	.word	3188211357                      // 0xbe083e9d
	.word	3189636132                      // 0xbe1dfc24
	.word	3179036295                      // 0xbd7c3e87
	.word	3190441214                      // 0xbe2a44fe
	.word	3133029981                      // 0xbabe3e5d
	.word	3190693564                      // 0xbe2e1ebc
	.word	1027554860                      // 0x3d3f3e2c
	.word	3190492827                      // 0xbe2b0e9b
	.word	3188211357                      // 0xbe083e9d
	.word	3189636132                      // 0xbe1dfc24
	.word	3179036295                      // 0xbd7c3e87
	.word	3190441214                      // 0xbe2a44fe
	.word	3133029981                      // 0xbabe3e5d
	.word	3190693564                      // 0xbe2e1ebc
	.word	1027554860                      // 0x3d3f3e2c
	.word	3190492827                      // 0xbe2b0e9b
	.word	1034501624                      // 0x3da93df8
	.word	3189939863                      // 0xbe229e97
	.word	1037843872                      // 0x3ddc3da0
	.word	3189132345                      // 0xbe164c39
	.word	1039809829                      // 0x3dfa3d25
	.word	3188159945                      // 0xbe0775c9
	.word	1040464923                      // 0x3e043c1b
	.word	3186531740                      // 0xbdee9d9c
	.word	1034501624                      // 0x3da93df8
	.word	3189939863                      // 0xbe229e97
	.word	1037843872                      // 0x3ddc3da0
	.word	3189132345                      // 0xbe164c39
	.word	1039809829                      // 0x3dfa3d25
	.word	3188159945                      // 0xbe0775c9
	.word	1040464923                      // 0x3e043c1b
	.word	3186531740                      // 0xbdee9d9c
	.word	1040432247                      // 0x3e03bc77
	.word	3184373123                      // 0xbdcdad83
	.word	1039777032                      // 0x3df9bd08
	.word	3182276140                      // 0xbdadae2c
	.word	1038400824                      // 0x3de4bd38
	.word	3180316584                      // 0xbd8fc7a8
	.word	1036762452                      // 0x3dcbbd54
	.word	3177806042                      // 0xbd6978da
	.word	1040432247                      // 0x3e03bc77
	.word	3184373123                      // 0xbdcdad83
	.word	1039777032                      // 0x3df9bd08
	.word	3182276140                      // 0xbdadae2c
	.word	1038400824                      // 0x3de4bd38
	.word	3180316584                      // 0xbd8fc7a8
	.word	1036762452                      // 0x3dcbbd54
	.word	3177806042                      // 0xbd6978da
	.word	1034992989                      // 0x3db0bd5d
	.word	3174692713                      // 0xbd39f769
	.word	1033223512                      // 0x3d95bd58
	.word	3172029419                      // 0xbd1153eb
	.word	1031191881                      // 0x3d76bd49
	.word	3168720389                      // 0xbcded605
	.word	1028046132                      // 0x3d46bd34
	.word	3165098645                      // 0xbca79295
	.word	1034992989                      // 0x3db0bd5d
	.word	3174692713                      // 0xbd39f769
	.word	1033223512                      // 0x3d95bd58
	.word	3172029419                      // 0xbd1153eb
	.word	1031191881                      // 0x3d76bd49
	.word	3168720389                      // 0xbcded605
	.word	1028046132                      // 0x3d46bd34
	.word	3165098645                      // 0xbca79295
	.word	1025293595                      // 0x3d1cbd1b
	.word	3161927105                      // 0xbc772dc1
	.word	1022344451                      // 0x3cefbd03
	.word	3157435958                      // 0xbc32a636
	.word	1018477780                      // 0x3cb4bcd4
	.word	3153924502                      // 0xbbfd1196
	.word	1015332009                      // 0x3c84bca9
	.word	3148844002                      // 0xbbaf8be2
	.word	1025293595                      // 0x3d1cbd1b
	.word	3161927105                      // 0xbc772dc1
	.word	1022344451                      // 0x3cefbd03
	.word	3157435958                      // 0xbc32a636
	.word	1018477780                      // 0x3cb4bcd4
	.word	3153924502                      // 0xbbfd1196
	.word	1015332009                      // 0x3c84bca9
	.word	3148844002                      // 0xbbaf8be2
	.word	1010744449                      // 0x3c3ebc81
	.word	3144572887                      // 0xbb6e5fd7
	.word	1007008835                      // 0x3c05bc43
	.word	3139327081                      // 0xbb1e5469
	.word	1001896975                      // 0x3bb7bc0f
	.word	3134036078                      // 0xbacd986e
	.word	997505993                       // 0x3b74bbc9
	.word	3129109399                      // 0xba826b97
	.word	1010744449                      // 0x3c3ebc81
	.word	3144572887                      // 0xbb6e5fd7
	.word	1007008835                      // 0x3c05bc43
	.word	3139327081                      // 0xbb1e5469
	.word	1001896975                      // 0x3bb7bc0f
	.word	3134036078                      // 0xbacd986e
	.word	997505993                       // 0x3b74bbc9
	.word	3129109399                      // 0xba826b97
	.word	992000908                       // 0x3b20bb8c
	.word	3122759845                      // 0xba2188a5
	.word	986364733                       // 0x3acabb3d
	.word	3116575885                      // 0xb9c32c8d
	.word	981187317                       // 0x3a7bbaf5
	.word	3110464929                      // 0xb965eda1
	.word	974633627                       // 0x3a17ba9b
	.word	3104042761                      // 0xb903ef09
	.word	992000908                       // 0x3b20bb8c
	.word	3122759845                      // 0xba2188a5
	.word	986364733                       // 0x3acabb3d
	.word	3116575885                      // 0xb9c32c8d
	.word	981187317                       // 0x3a7bbaf5
	.word	3110464929                      // 0xb965eda1
	.word	974633627                       // 0x3a17ba9b
	.word	3104042761                      // 0xb903ef09
	.word	967948863                       // 0x39b1ba3f
	.word	3096664722                      // 0xb8935a92
	.word	961133032                       // 0x3949b9e8
	.word	3089107012                      // 0xb8200844
	.word	954186118                       // 0x38dfb986
	.word	3081303346                      // 0xb7a8f532
	.word	946780439                       // 0x386eb917
	.word	3073195870                      // 0xb72d3f5e
	.word	967948863                       // 0x39b1ba3f
	.word	3096664722                      // 0xb8935a92
	.word	961133032                       // 0x3949b9e8
	.word	3089107012                      // 0xb8200844
	.word	954186118                       // 0x38dfb986
	.word	3081303346                      // 0xb7a8f532
	.word	946780439                       // 0x386eb917
	.word	3073195870                      // 0xb72d3f5e
	.word	939112613                       // 0x37f9b8a5
	.word	3064746662                      // 0xb6ac52a6
	.word	930723886                       // 0x3779b82e
	.word	3055961779                      // 0xb62646b3
	.word	922073007                       // 0x36f5b7af
	.word	3046868505                      // 0xb59b8619
	.word	912635695                       // 0x3665b72f
	.word	3037501811                      // 0xb50c9973
	.word	939112613                       // 0x37f9b8a5
	.word	3064746662                      // 0xb6ac52a6
	.word	930723886                       // 0x3779b82e
	.word	3055961779                      // 0xb62646b3
	.word	922073007                       // 0x36f5b7af
	.word	3046868505                      // 0xb59b8619
	.word	912635695                       // 0x3665b72f
	.word	3037501811                      // 0xb50c9973
	.word	903132836                       // 0x35d4b6a4
	.word	3027660873                      // 0xb4767049
	.word	892909082                       // 0x3538b61a
	.word	3016761957                      // 0xb3d02265
	.word	882881926                       // 0x349fb586
	.word	3005879589                      // 0xb32a1525
	.word	872461545                       // 0x3400b4e9
	.word	2995124738                      // 0xb285fa02
	.word	903132836                       // 0x35d4b6a4
	.word	3027660873                      // 0xb4767049
	.word	892909082                       // 0x3538b61a
	.word	3016761957                      // 0xb3d02265
	.word	882881926                       // 0x349fb586
	.word	3005879589                      // 0xb32a1525
	.word	872461545                       // 0x3400b4e9
	.word	2995124738                      // 0xb285fa02
	.word	860861498                       // 0x334fb43a
	.word	2982949555                      // 0xb1cc32b3
	.word	848999319                       // 0x329ab397
	.word	2970950532                      // 0xb1151b84
	.word	837268191                       // 0x31e7b2df
	.word	2958218779                      // 0xb052d61b
	.word	824160808                       // 0x311fb228
	.word	2945350381                      // 0xaf8e7aed
	.word	860861498                       // 0x334fb43a
	.word	2982949555                      // 0xb1cc32b3
	.word	848999319                       // 0x329ab397
	.word	2970950532                      // 0xb1151b84
	.word	837268191                       // 0x31e7b2df
	.word	2958218779                      // 0xb052d61b
	.word	824160808                       // 0x311fb228
	.word	2945350381                      // 0xaf8e7aed
	.word	811315559                       // 0x305bb167
	.word	2931402309                      // 0xaeb9a645
	.word	797683871                       // 0x2f8bb09f
	.word	2917670833                      // 0xade81fb1
	.word	783462345                       // 0x2eb2afc9
	.word	2903235706                      // 0xad0bdc7a
	.word	768519932                       // 0x2dceaefc
	.word	2887799024                      // 0xac2050f0
	.word	811315559                       // 0x305bb167
	.word	2931402309                      // 0xaeb9a645
	.word	797683871                       // 0x2f8bb09f
	.word	2917670833                      // 0xade81fb1
	.word	783462345                       // 0x2eb2afc9
	.word	2903235706                      // 0xad0bdc7a
	.word	768519932                       // 0x2dceaefc
	.word	2887799024                      // 0xac2050f0
	.word	754101774                       // 0x2cf2ae0e
	.word	2872161322                      // 0xab31b42a
	.word	738307368                       // 0x2c01ad28
	.word	2855961937                      // 0xaa3a8551
	.word	722250800                       // 0x2b0cac30
	.word	2839373065                      // 0xa93d6509
	.word	705080123                       // 0x2a06ab3b
	.word	2822070054                      // 0xa8355f26
	.word	754101774                       // 0x2cf2ae0e
	.word	2872161322                      // 0xab31b42a
	.word	738307368                       // 0x2c01ad28
	.word	2855961937                      // 0xaa3a8551
	.word	722250800                       // 0x2b0cac30
	.word	2839373065                      // 0xa93d6509
	.word	705080123                       // 0x2a06ab3b
	.word	2822070054                      // 0xa8355f26
	.word	688171567                       // 0x2904aa2f
	.word	2804428946                      // 0xa7283092
	.word	669493548                       // 0x27e7a92c
	.word	2786230170                      // 0xa6127f9a
	.word	651208720                       // 0x26d0a810
	.word	2767689144                      // 0xa4f795b8
	.word	631547650                       // 0x25a4a702
	.word	2747489913                      // 0xa3c35e79
	.word	688171567                       // 0x2904aa2f
	.word	2804428946                      // 0xa7283092
	.word	669493548                       // 0x27e7a92c
	.word	2786230170                      // 0xa6127f9a
	.word	651208720                       // 0x26d0a810
	.word	2767689144                      // 0xa4f795b8
	.word	631547650                       // 0x25a4a702
	.word	2747489913                      // 0xa3c35e79
	.word	612869573                       // 0x2487a5c5
	.word	2727743598                      // 0xa296106e
	.word	591373473                       // 0x233fa4a1
	.word	2706743981                      // 0xa155a2ad
	.word	571450203                       // 0x220fa35b
	.word	2685707059                      // 0xa014a333
	.word	548774434                       // 0x20b5a222
	.word	2663266456                      // 0x9ebe3898
	.word	612869573                       // 0x2487a5c5
	.word	2727743598                      // 0xa296106e
	.word	591373473                       // 0x233fa4a1
	.word	2706743981                      // 0xa155a2ad
	.word	571450203                       // 0x220fa35b
	.word	2685707059                      // 0xa014a333
	.word	548774434                       // 0x20b5a222
	.word	2663266456                      // 0x9ebe3898
	.word	524853543                       // 0x1f48a127
	.word	2641025921                      // 0x9d6adb81
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	524853543                       // 0x1f48a127
	.word	2641025921                      // 0x9d6adb81
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.word	0                               // 0x0
	.size	_ZN12_GLOBAL__N_123km_gelu_tab_cd_b8cb1724E, 1088

	.ident	"clang version 22.0.0 (https://github.com/Xilinx/llvm-aie ec5614f1a4d6f55751b81c75b9514a1cd5c414cf)"
	.section	".note.GNU-stack","",@progbits
	.addrsig
	.addrsig_sym _ZN12_GLOBAL__N_123km_gelu_tab_ab_b8cb1724E
	.addrsig_sym _ZN12_GLOBAL__N_123km_gelu_tab_cd_b8cb1724E
