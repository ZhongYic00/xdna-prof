	.file	"kernel.cc"
	.section	.text.gqd_zero_05b490f7,"ax",@progbits
	.globl	gqd_zero_05b490f7               // -- Begin function gqd_zero_05b490f7
	.p2align	4
	.type	gqd_zero_05b490f7,@function
gqd_zero_05b490f7:                      // @gqd_zero_05b490f7
// %bb.0:                               // %entry
	movxm	ls, #.LBB0_1
	mova	r0, #256;		movxm	le, #.L_LEnd0
	nopa	;		nopb	;		nops	;		nopx	;		add.nc	lc, r0, #0;		nopv	
	nopa	;		nopb	;		nops	;		nopxm	;		nopv	
	nopa	;		nopb	;		nops	;		nopxm	;		nopv	
	nopa	;		nopb	;		nops	;		nopxm	;		nopv	
	mova	r1, #0;		nopb	;		nops	;		nopxm	;		nopv	
	nopa	;		nopb	;		nops	;		nopx	;		vbcst.16	 x0, r1;		nopv	
	nopa	;		nopb	;		nops	;		nopxm	;		nopv	
.LBB0_1:                                // %for.body.i
                                        // =>This Inner Loop Header: Depth=1
.L_LEnd0:
	nopa	;		nopb	;		vst	 x0, [p0], #64;		nopxm	;		nopv	
// %bb.2:                               // %_ZN2al4zeroILi8192ELi32E8bfloat16EEvPT1_.exit
	nopa	;		ret	lr
	nop	                                //  Delay Slot 5
	nop	                                //  Delay Slot 4
	nop	                                //  Delay Slot 3
	nop	                                //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end0:
	.size	gqd_zero_05b490f7, .Lfunc_end0-gqd_zero_05b490f7
                                        // -- End function
	.section	.text.gqd_sbs_79b8abcc,"ax",@progbits
	.globl	gqd_sbs_79b8abcc                // -- Begin function gqd_sbs_79b8abcc
	.p2align	4
	.type	gqd_sbs_79b8abcc,@function
gqd_sbs_79b8abcc:                       // @gqd_sbs_79b8abcc
// %bb.0:                               // %entry
	movxm	r0, #17153
	movxm	r3, #-1023410176
	movxm	m1, #-1776
	movxm	ls, #.LBB1_1
	movxm	le, #.L_LEnd1
	nopx	;		mov	crrnd, #12
	movx	r6, #8;		vbcst.32	 x4, r3
	add.nc	lc, r6, #0
	mova	r2, #53;		movx	r1, #52;		vbcst.16	 x3, r0
	mova	r4, #64;		movxm	r0, #16256
	mova	m0, #256;		movx	r5, #1;		vbcst.16	 x2, r0
	mova	r3, #828;		movx	r7, #0;		vmov	bmll0, x4
	mova	r0, #0;		movx	r6, #16;		vmov	bmlh0, x4
.LBB1_1:                                // %_ZNK3aie6vectorI8bfloat16Lj64EE7extractILj8EEENS0_IS1_XT_EEEj.exit.7.1
                                        // =>This Inner Loop Header: Depth=1
	movs	m2, r0
	movs	p3, p0
	padda	 [p3], m2
	vldb.unpack	 x6, unpacksign0, [p3, #0]
	nop	
	nop	
	vunpack	x9, wl6, unpacksign0
	vunpack	x11, wh6, unpacksign0
	lshl	 r16, r7, r5;		mov	crunpacksize, #0
	movs	dj0, r16
	vlda	 wl7, [p1, dj0];		vadd.8	 x6, x6, x6
	mov	crunpacksize, #1
	nop	
	vadd.16	 x9, x9, x3
	vldb.unpack	 x10, unpacksign0, [p3, #32];		vadd.16	 x11, x11, x3
	vmac.f	dm2, dm0, x9, x2, r3
	vmac.f	dm3, dm0, x11, x2, r3
	vunpack	x6, wh10, unpacksign0;		vextbcst.128	 x4, x7, #0
	vunpack	x9, wl10, unpacksign0;		vshuffle	x0, x4, x4, r1
	mov	crunpacksize, #0
	vshuffle	x1, x4, x4, r2
	vconv.bf16.fp32	 x8, cml2;		vadd.8	 x10, x10, x10
	vconv.bf16.fp32	 x9, cml3;		mov	crunpacksize, #1
	nop	
	vadd.16	 x4, x6, x3;		vmul.f	dm4, y4, y0, r3
	vadd.16	 x5, x9, x3
	vmac.f	dm4, dm0, x4, x2, r3
	vmac.f	dm3, dm0, x5, x2, r3
	nop	
	movs	m2, r16
	vconv.bf16.fp32	 x11, cmh4
	vconv.bf16.fp32	 x9, cml4;		vextbcst.128	 x8, x7, #1
	vconv.bf16.fp32	 x7, cml4;		vshuffle	x0, x8, x8, r1
	vconv.bf16.fp32	 x6, cml3;		vshuffle	x1, x8, x8, r2
	movs	p3, p2;		vshuffle	x4, x9, x11, r1
	padda	 [p3], m2;		vshift	x1, x4, x0, r6;		vmul.f	dm1, y3, y0, r3
	vst.128	 wl4, [p3], m0;		vmov	wl0, wh4
	vst.128	 wl1, [p3], m0;		vshift	x10, x0, x0, r6
	vst.128	 wh4, [p3], m0;		vshuffle	x8, x9, x11, r2
	vst.128	 wl10, [p3], m0
	vst.128	 wl8, [p3], m0
	vconv.bf16.fp32	 x7, cml1;		vshift	x0, x8, x0, r6
	vconv.bf16.fp32	 x9, cmh1;		vmov	wl6, wh8
	vst.128	 wl0, [p3], m0;		vshift	x5, x6, x0, r6
	vst.128	 wh8, [p3], m0;		vshuffle	x6, x7, x9, r1
	vst.128	 wl5, [p3], m1;		vshift	x4, x6, x0, r6
	vst.128	 wl6, [p3], m0;		vmov	wl6, wh6
	vst.128	 wl4, [p3], m0;		vshift	x0, x6, x0, r6
	vst.128	 wh6, [p3], m0;		vshuffle	x5, x7, x9, r2
	vst.128	 wl0, [p3], m0;		vshift	x8, x5, x0, r6
	vst.128	 wl5, [p3], m0;		vmov	wl4, wh5
	vst.128	 wl8, [p3], m0;		vshift	x1, x4, x0, r6
	vst.128	 wh5, [p3], m0;		add	 r0, r0, r4
.L_LEnd1:
	nopa	;		nopb	;		vst.128	 wl1, [p3, #0];		add	r7, r7, #16;		nopm	;		nopv	
// %bb.2:                               // %for.cond.cleanup
	nopa	;		ret	lr
	nop	                                //  Delay Slot 5
	nop	                                //  Delay Slot 4
	nop	                                //  Delay Slot 3
	nop	                                //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end1:
	.size	gqd_sbs_79b8abcc, .Lfunc_end1-gqd_sbs_79b8abcc
                                        // -- End function
	.section	.text.gqd_sbg_4de0f01f,"ax",@progbits
	.globl	gqd_sbg_4de0f01f                // -- Begin function gqd_sbg_4de0f01f
	.p2align	4
	.type	gqd_sbg_4de0f01f,@function
gqd_sbg_4de0f01f:                       // @gqd_sbg_4de0f01f
// %bb.0:                               // %entry
	mova	r1, #192;		nopb	;		nopxm	
	mul	r0, r0, r1
	nop	
	movs	m1, r0
	paddb	 [p0], m1;		movxm	m0, #1536
	paddb	 [p0], m0;		movxm	m0, #2240
	vldb	 x8, [p0], m0
	vldb	 x4, [p0], #64
	vldb	 x2, [p0], m0
	vldb	 x6, [p0], #64;		movxm	r17, #-268435456
	vldb	 x0, [p0], m0;		movxm	m3, #-11456
	movxm	m2, #-4608
	vldb	 x11, [p0], #64;		movxm	r0, #-1048576
	vldb	 x3, [p0], #64;		movxm	m1, #2176
	mova	r4, #44;		vldb	 x7, [p0], m1;		movxm	m1, #6912
	mova	r1, #-1;		vshift	x4, x4, x2, r4
	mova	r5, #24;		vsel.8	 x4, x8, x4, r1:r0
	mova	r18, #48;		vldb	 x10, [p0], #64;		vshift	x10, x6, x0, r5
	mova	r3, #-256;		vldb	 x10, [p0], m0;		movx	r2, #0;		vshift	x6, x6, x0, r18
	vldb	 x10, [p0], #64;		vsel.8	 x4, x4, x10, r3:r2
	mova	r6, #4;		vldb	 x10, [p0], m3;		movxm	m0, #2304
	vldb	 x10, [p0], m0;		or	 r16, r2, r2;		vshift	x10, x11, x3, r6
	vldb	 x1, [p0], m1;		vsel.8	 x4, x4, x10, r17:r16
	vmov	bmll0, x4
	vmov	bmll1, x10
	vmov	bmll4, x10
	vmov	bmll3, x10
	vmov	bmlh0, x10
	vshift	x5, x8, x10, r5
	vshift	x9, x2, x1, r6
	vldb	 x4, [p0], m2;		vsel.8	 x5, x5, x9, r1:r0
	mova	r7, #28;		vsel.8	 x6, x5, x6, r3:r2
	vldb	 x8, [p0], m1;		vshift	x5, x11, x3, r7
	vsel.8	 x6, x6, x5, r17:r16
	vmov	bmll2, x6
	vshift	x6, x8, x10, r18
	vshift	x8, x2, x1, r7
	vmov	bmlh2, x4
	mova	r20, #8;		vldb	 x4, [p0], m3;		vsel.8	 x6, x6, x8, r1:r0
	vldb	 x6, [p0], m1;		vshift	x5, x0, x8, r20
	mova	r19, #52;		vsel.8	 x6, x6, x5, r3:r2
	vshift	x5, x11, x3, r19
	vsel.8	 x4, x6, x5, r17:r16
	nop	
	vmov	bmlh1, x4
	vshift	x2, x2, x1, r19
	vshift	x5, x10, x6, r20
	mova	r22, #32;		vldb	 x11, [p0], m2;		vsel.8	 x2, x5, x2, r1:r0
	mova	r24, #56;		vldb	 x2, [p0], m1;		vshift	x5, x0, x8, r22
	vshift	x0, x0, x8, r24
	mova	r21, #12;		vsel.8	 x2, x2, x5, r3:r2
	vshift	x5, x3, x7, r21
	vsel.8	 x2, x2, x5, r17:r16
	vshift	x5, x10, x6, r22
	vmov	bmlh3, x2
	vshift	x9, x1, x2, r21
	vsel.8	 x5, x5, x9, r1:r0
	mova	r23, #36;		vsel.8	 x0, x5, x0, r3:r2
	vldb	 x10, [p0], m2;		vshift	x5, x3, x7, r23
	vldb	 x0, [p0], m1;		vsel.8	 x0, x0, x5, r17:r16
	vmov	bmhl0, x0
	vshift	x0, x10, x6, r24
	vshift	x10, x1, x2, r23
	vmov	bmlh4, x4
	mova	r25, #60;		vsel.8	 x5, x0, x10, r1:r0
	mova	r26, #16;		vldb	 x4, [p0], m3;		vshift	x1, x1, x2, r25
	vldb	 x9, [p0], m1;		vshift	x9, x8, x0, r26
	vsel.8	 x5, x5, x9, r3:r2
	vshift	x9, x3, x7, r25
	mova	r28, #40;		vsel.8	 x4, x5, x9, r17:r16
	vshift	x8, x8, x0, r28
	vmov	bmhl1, x4
	vmov	bmhl3, x4
	vshift	x5, x6, x9, r26
	vldb	 x4, [p0], m2;		vsel.8	 x1, x5, x1, r1:r0
	mova	r27, #20;		vsel.8	 x8, x1, x8, r3:r2
	vldb	 x5, [p0], m1;		vshift	x1, x7, x11, r27
	vsel.8	 x4, x8, x1, r17:r16
	vshift	x1, x6, x9, r28
	vmov	x9, bmlh0
	vmov	bmhl2, x4
	vmov	bmhh0, x4
	vmov	x4, bmll4
	vshift	x2, x2, x5, r27
	vsel.8	 x2, x1, x2, r1:r0
	movxm	r0, #-65536
	vshift	x1, x3, x7, r6
	vsel.8	 x0, x2, x0, r3:r2
	vshift	x2, x7, x11, r4
	vsel.8	 x0, x0, x2, r17:r16
	vmov	x2, bmll1
	vshift	x2, x2, x4, r18
	vmov	bmhl4, x0
	vmov	x0, bmlh2
	vsel.8	 x6, x1, x2, r1:r0
	vshift	x5, x4, x0, r20
	vmov	x2, bmll3
	movx	r3, #-16;		vshift	x1, x2, x9, r7
	vsel.8	 x8, x6, x1, r3:r2
	vshift	x1, x3, x7, r7
	vshift	x3, x3, x7, r19
	vmov	x6, bmll4
	vsel.8	 x1, x1, x5, r1:r0
	vshift	x5, x2, x9, r19
	vmov	x2, bmlh4
	vsel.8	 x1, x1, x5, r3:r2
	vshift	x5, x4, x0, r22
	vmov	x4, bmlh0
	vsel.8	 x3, x3, x5, r1:r0
	vshift	x5, x9, x2, r21
	vshift	x9, x7, x11, r21
	vsel.8	 x3, x3, x5, r3:r2
	vshift	x5, x6, x0, r24
	vmov	x6, bmll2
	vsel.8	 x5, x9, x5, r1:r0
	vshift	x9, x4, x2, r23
	vshift	x2, x0, x10, r26
	vsel.8	 x5, x5, x9, r3:r2
	vmov	x9, bmll0
	vshift	x9, x7, x11, r23
	vst	 x9, [p1], #64;		vsel.8	 x2, x9, x2, r1:r0
	vmov	x8, bmhl3
	vst	 x8, [p1], #64;		vmov	x6, bmlh4
	vst	 x6, [p1], #64;		vshift	x9, x4, x6, r25
	vshift	x1, x0, x10, r28
	vst	 x1, [p1], #64;		vmov	x4, bmlh1
	vmov	x0, bmlh3
	vsel.8	 x2, x2, x9, r3:r2
	vshift	x4, x7, x11, r25
	vst	 x4, [p1], #64;		vsel.8	 x4, x4, x1, r1:r0
	vshift	x1, x6, x8, r27
	vmov	x3, bmhh0
	vst	 x3, [p1], #64;		vsel.8	 x4, x4, x1, r3:r2
	vshift	x1, x11, x3, r27
	vmov	x0, bmhl0
	vst	 x0, [p1], #64;		vldb	 x6, [p0], m0;		vsel.8	 x1, x1, x10, r1:r0
	vst	 x5, [p1], #64;		vmov	x0, bmhl1
	vst	 x0, [p1], #64;		vldb	 x10, [p0, #0];		vshift	x2, x6, x8, r4
	vst	 x2, [p1], #64;		vsel.8	 x2, x1, x2, r3:r2
	vmov	x0, bmhl2
	vst	 x0, [p1], #64;		vshift	x4, x11, x3, r4
	vst	 x4, [p1], #64;		vmov	x0, bmhl4
	vst	 x0, [p1], #64;		vshift	x6, x10, x6, r5
	ret	lr;		vsel.8	 x4, x4, x6, r1:r0
	vshift	x6, x8, x10, r6                 //  Delay Slot 5
	vst	 x2, [p1], #64;		vsel.8	 x2, x4, x6, r3:r2 //  Delay Slot 4
	vst	 x0, [p1, #0]                   //  Delay Slot 3
	vst	 x2, [p1, #64]                  //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end2:
	.size	gqd_sbg_4de0f01f, .Lfunc_end2-gqd_sbg_4de0f01f
                                        // -- End function
	.section	.text.gqd_sbp_98fe3f67,"ax",@progbits
	.globl	gqd_sbp_98fe3f67                // -- Begin function gqd_sbp_98fe3f67
	.p2align	4
	.type	gqd_sbp_98fe3f67,@function
gqd_sbp_98fe3f67:                       // @gqd_sbp_98fe3f67
// %bb.0:                               // %entry
	nopa	;		nopb	;		movs	p3, p0;		movxm	m0, #1556;		nopv	
	padda	 [p3], m0
	lda	 r0, [p3], #24
	lda	 r1, [p3], #24
	lda	 r2, [p3], #24;		movs	p4, p1;		movx	r18, #0;		mov	p1, p2
	lda	 r3, [p3], #24;		movs	p2, p4;		movxm	m0, #3072
	lda	 r4, [p3], #24;		movs	p5, p1;		vbcst.16	 x0, r18
	lda	 r5, [p3], #24;		paddb	 [p5], #192;		padds	 [p4], m0;		mov	m0, #-188
	lda	 r6, [p3], #24;		vst	 x0, [p5], m0
	lda	 r7, [p3], #24;		st	 r0, [p4], #4;		mov	p0, p4
	lda	 r16, [p3], #24;		st	 r1, [p4], #4
	lda	 r17, [p3], #24;		st	 r2, [p4], #4
	lda	 r0, [p3], #24;		st	 r3, [p4], #4
	lda	 r1, [p3], #24;		st	 r4, [p4], #4
	lda	 r2, [p3], #24;		st	 r5, [p4], #4
	lda	 r3, [p3], #24;		st	 r6, [p4], #4
	lda	 r4, [p3], #24;		st	 r7, [p4], #4
	lda	 r5, [p3], #24;		st	 r16, [p4], #4
	lda	 r6, [p3], #24;		st	 r17, [p4], #4
	lda	 r7, [p3], #24;		st	 r0, [p4], #4
	lda	 r16, [p3], #24;		st	 r1, [p4], #4
	lda	 r17, [p3], #24;		st	 r2, [p4], #4
	lda	 r0, [p3], #24;		st	 r3, [p4], #4
	lda	 r1, [p3], #24;		st	 r4, [p4], #4
	lda	 r2, [p3], #24;		st	 r5, [p4], #4
	lda	 r3, [p3], #24;		st	 r6, [p4], #4
	lda	 r4, [p3], #24;		st	 r7, [p4], #4
	lda	 r5, [p3], #24;		st	 r16, [p4], #4
	lda	 r6, [p3], #24;		st	 r17, [p4], #4
	lda	 r7, [p3], #24;		st	 r0, [p1, #0]
	lda	 r18, [p3], #24;		st	 r1, [p5], #4;		movxm	m0, #1608
	lda	 r16, [p3], m0;		st	 r2, [p5], #4
	lda	 r17, [p3], #24;		st	 r3, [p5], #4
	lda	 r1, [p3], #24;		st	 r4, [p5], #4
	lda	 r2, [p3], #24;		st	 r5, [p5], #4
	lda	 r3, [p3], #24;		st	 r6, [p5], #4
	lda	 r4, [p3], #24;		st	 r7, [p5], #4
	lda	 r5, [p3], #24;		st	 r18, [p5], #4
	lda	 r6, [p3], #24;		st	 r16, [p5], #4
	lda	 r7, [p3], #24;		st	 r17, [p4], #4
	lda	 r18, [p3], #24;		st	 r1, [p4], #4
	lda	 r16, [p3], #24;		st	 r2, [p4], #4
	lda	 r17, [p3], #24;		st	 r3, [p4], #4
	lda	 r1, [p3], #24;		st	 r4, [p4], #4
	lda	 r2, [p3], #24;		st	 r5, [p4], #4
	lda	 r3, [p3], #24;		st	 r6, [p4], #4
	lda	 r4, [p3], #24;		st	 r7, [p4], #4
	lda	 r5, [p3], #24;		st	 r18, [p4], #4
	lda	 r6, [p3], #24;		st	 r16, [p4], #4
	lda	 r7, [p3], #24;		st	 r17, [p4], #4
	lda	 r18, [p3], #24;		st	 r1, [p4], #4
	lda	 r16, [p3], #24;		st	 r2, [p4], #4
	lda	 r17, [p3], #24;		st	 r3, [p4], #4
	lda	 r1, [p3], #24;		st	 r4, [p4], #4
	lda	 r2, [p3], #24;		st	 r5, [p4], #4
	lda	 r3, [p3], #24;		st	 r6, [p4], #4
	lda	 r4, [p3], #24;		st	 r7, [p4], #4
	lda	 r5, [p3], #24;		st	 r18, [p4], #4
	lda	 r6, [p3], #24;		st	 r16, [p4], #4
	lda	 r7, [p3], #24;		st	 r17, [p5], #4
	lda	 r18, [p3], #24;		st	 r1, [p5], #4
	lda	 r16, [p3], m0;		st	 r2, [p5], #4
	lda	 r17, [p3], #24;		st	 r3, [p5], #4
	lda	 r1, [p3], #24;		st	 r4, [p5], #4
	lda	 r2, [p3], #24;		st	 r5, [p5], #4
	lda	 r3, [p3], #24;		st	 r6, [p5], #4
	lda	 r4, [p3], #24;		st	 r7, [p5], #4
	lda	 r5, [p3], #24;		st	 r18, [p5], #4
	lda	 r6, [p3], #24;		st	 r16, [p5], #4
	lda	 r7, [p3], #24;		st	 r17, [p4], #4
	lda	 r18, [p3], #24;		st	 r1, [p4], #4
	lda	 r16, [p3], #24;		st	 r2, [p4], #4
	lda	 r17, [p3], #24;		st	 r3, [p4], #4
	lda	 r1, [p3], #24;		st	 r4, [p4], #4
	lda	 r2, [p3], #24;		st	 r5, [p4], #4
	lda	 r3, [p3], #24;		st	 r6, [p4], #4
	lda	 r4, [p3], #24;		st	 r7, [p4], #4
	lda	 r5, [p3], #24;		st	 r18, [p4], #4
	lda	 r6, [p3], #24;		st	 r16, [p4], #4
	lda	 r7, [p3], #24;		st	 r17, [p4], #4
	lda	 r18, [p3], #24;		st	 r1, [p4], #4
	lda	 r16, [p3], #24;		st	 r2, [p4], #4
	lda	 r17, [p3], #24;		st	 r3, [p4], #4
	lda	 r1, [p3], #24;		st	 r4, [p4], #4
	lda	 r2, [p3], #24;		st	 r5, [p4], #4
	lda	 r3, [p3], #24;		st	 r6, [p4], #4
	lda	 r4, [p3], #24;		st	 r7, [p4], #4
	lda	 r5, [p3], #24;		st	 r18, [p4], #4
	lda	 r6, [p3], #24;		st	 r16, [p4], #4
	lda	 r7, [p3], #24;		st	 r17, [p5], #4
	lda	 r18, [p3], #24;		st	 r1, [p5], #4
	lda	 r16, [p3], m0;		st	 r2, [p5], #4
	lda	 r17, [p3], #24;		st	 r3, [p5], #4
	lda	 r1, [p3], #24;		st	 r4, [p5], #4
	lda	 r2, [p3], #24;		st	 r5, [p5], #4
	lda	 r3, [p3], #24;		st	 r6, [p5], #4
	lda	 r4, [p3], #24;		st	 r7, [p5], #4
	lda	 r5, [p3], #24;		st	 r18, [p5], #4
	lda	 r6, [p3], #24;		st	 r16, [p5], #4
	lda	 r7, [p3], #24;		st	 r17, [p4], #4
	lda	 r18, [p3], #24;		st	 r1, [p4], #4
	lda	 r16, [p3], #24;		st	 r2, [p4], #4
	lda	 r17, [p3], #24;		st	 r3, [p4], #4
	lda	 r1, [p3], #24;		st	 r4, [p4], #4
	lda	 r2, [p3], #24;		st	 r5, [p4], #4
	lda	 r3, [p3], #24;		st	 r6, [p4], #4
	lda	 r4, [p3], #24;		st	 r7, [p4], #4
	lda	 r5, [p3], #24;		st	 r18, [p4], #4
	lda	 r6, [p3], #24;		st	 r16, [p4], #4
	lda	 r7, [p3], #24;		st	 r17, [p4], #4
	lda	 r18, [p3], #24;		st	 r1, [p4], #4
	lda	 r16, [p3], #24;		st	 r2, [p4], #4
	lda	 r17, [p3], #24;		st	 r3, [p4], #4
	lda	 r1, [p3], #24;		st	 r4, [p4], #4
	lda	 r2, [p3], #24;		st	 r5, [p4], #4
	lda	 r3, [p3], #24;		st	 r6, [p4], #4
	lda	 r4, [p3], #24;		st	 r7, [p4], #4
	lda	 r5, [p3], #24;		st	 r18, [p4], #4
	lda	 r6, [p3], #24;		st	 r16, [p4], #4
	lda	 r7, [p3], #24;		st	 r17, [p5], #4
	lda	 r18, [p3], #24;		st	 r1, [p5], #4
	lda	 r16, [p3], m0;		st	 r2, [p5], #4
	lda	 r17, [p3], #24;		st	 r3, [p5], #4
	lda	 r1, [p3], #24;		st	 r4, [p5], #4
	lda	 r2, [p3], #24;		st	 r5, [p5], #4
	lda	 r3, [p3], #24;		st	 r6, [p5], #4
	lda	 r4, [p3], #24;		st	 r7, [p5], #4
	lda	 r5, [p3], #24;		st	 r18, [p5], #4
	lda	 r6, [p3], #24;		st	 r16, [p5], #4
	lda	 r7, [p3], #24;		st	 r17, [p4], #4
	lda	 r18, [p3], #24;		st	 r1, [p4], #4
	lda	 r16, [p3], #24;		st	 r2, [p4], #4
	lda	 r17, [p3], #24;		st	 r3, [p4], #4
	lda	 r1, [p3], #24;		st	 r4, [p4], #4
	lda	 r2, [p3], #24;		st	 r5, [p4], #4
	lda	 r3, [p3], #24;		st	 r6, [p4], #4
	lda	 r4, [p3], #24;		st	 r7, [p4], #4
	lda	 r5, [p3], #24;		st	 r18, [p4], #4
	lda	 r6, [p3], #24;		st	 r16, [p4], #4
	lda	 r7, [p3], #24;		st	 r17, [p4], #4
	lda	 r18, [p3], #24;		st	 r1, [p4], #4
	lda	 r16, [p3], #24;		st	 r2, [p4], #4
	lda	 r17, [p3], #24;		st	 r3, [p4], #4
	lda	 r19, [p3], #24;		st	 r4, [p4], #4
	lda	 r2, [p3], #24;		st	 r5, [p4], #4
	lda	 r3, [p3], #24;		st	 r6, [p4], #4
	lda	 r4, [p3], #24;		st	 r7, [p4], #4
	lda	 r5, [p3], #24;		st	 r18, [p4], #4
	lda	 r6, [p3], #24;		st	 r16, [p4], #4
	lda	 r7, [p3], #24;		st	 r17, [p5], #4
	lda	 r1, [p3], #24;		st	 r19, [p5], #4
	lda	 r16, [p3], m0;		st	 r2, [p5], #4
	lda	 r17, [p3], #24;		st	 r3, [p5], #4
	lda	 r18, [p3], #24;		st	 r4, [p5], #4
	lda	 r2, [p3], #24;		st	 r5, [p5], #4
	lda	 r3, [p3], #24;		st	 r6, [p5], #4
	lda	 r4, [p3], #24;		st	 r7, [p5], #8;		mov	dj0, #192
	lda	 r5, [p3], #24;		st	 r1, [p1, dj0]
	lda	 r6, [p3], #24;		st	 r16, [p5], #4
	lda	 r17, [p3], #24;		st	 r17, [p4], #4
	lda	 r18, [p3], #24;		st	 r18, [p4], #4
	lda	 r2, [p3], #24;		st	 r2, [p4], #4
	lda	 r3, [p3], #24;		st	 r3, [p4], #4
	lda	 r4, [p3], #24;		st	 r4, [p4], #4
	lda	 r5, [p3], #24;		st	 r5, [p4], #4
	lda	 r6, [p3], #24;		st	 r6, [p4], #4
	lda	 r17, [p3], #24;		st	 r17, [p4], #4
	lda	 r18, [p3], #24;		st	 r18, [p4], #4
	lda	 r2, [p3], #24;		st	 r2, [p4], #4
	lda	 r3, [p3], #24;		st	 r3, [p4], #4
	lda	 r4, [p3], #24;		st	 r4, [p4], #4
	lda	 r5, [p3], #24;		st	 r5, [p4], #4
	lda	 r6, [p3], #24;		st	 r6, [p4], #4
	lda	 r2, [p3], #24;		st	 r17, [p4], #4
	lda	 r3, [p3], #24;		st	 r18, [p4], #4
	lda	 r4, [p3], #24;		st	 r2, [p4], #4
	lda	 r5, [p3], #24;		st	 r3, [p4], #4
	lda	 r6, [p3], #24;		st	 r4, [p4, #0]
	lda	 r2, [p3], #24;		st	 r5, [p4, #4]
	lda	 r3, [p3], #24;		st	 r6, [p5], #4
	lda	 r0, [p3, #0];		st	 r2, [p5], #4
	lda	 r1, [p3, #24];		st	 r3, [p5], #4
	st	 r4, [p5], #4
	st	 r5, [p5], #4
	st	 r6, [p5], #4;		j	#gqd_sbs_79b8abcc
	st	 r2, [p5], #4                   //  Delay Slot 5
	st	 r3, [p5], #4                   //  Delay Slot 4
	st	 r0, [p5, #0]                   //  Delay Slot 3
	st	 r1, [p5, #4]                   //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end3:
	.size	gqd_sbp_98fe3f67, .Lfunc_end3-gqd_sbp_98fe3f67
                                        // -- End function
	.section	.text.gqd_sb_fae53f03,"ax",@progbits
	.globl	gqd_sb_fae53f03                 // -- Begin function gqd_sb_fae53f03
	.p2align	4
	.type	gqd_sb_fae53f03,@function
gqd_sb_fae53f03:                        // @gqd_sb_fae53f03
// %bb.0:                               // %entry
	j	#gqd_sbp_98fe3f67
	nop	                                //  Delay Slot 5
	nop	                                //  Delay Slot 4
	nop	                                //  Delay Slot 3
	nop	                                //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end4:
	.size	gqd_sb_fae53f03, .Lfunc_end4-gqd_sb_fae53f03
                                        // -- End function
	.section	.text.gqd_prepl_92a75326,"ax",@progbits
	.globl	gqd_prepl_92a75326              // -- Begin function gqd_prepl_92a75326
	.p2align	4
	.type	gqd_prepl_92a75326,@function
gqd_prepl_92a75326:                     // @gqd_prepl_92a75326
// %bb.0:                               // %entry
	nopa	;		nopb	;		nops	;		movxm	r0, #-65536;		nopv	
	movxm	r3, #-16777216
	movxm	m1, #2176
	mova	r6, #24;		nopb	;		movxm	m2, #2240
	mova	r7, #48;		movxm	m3, #-11456
	mova	r16, #8;		movxm	m6, #4608
	mova	r17, #32;		movxm	m7, #2304
	mova	r18, #56;		movxm	m0, #-9152
	mova	r19, #16;		movxm	ls, #.LBB5_1
	mova	r5, #-256;		movxm	le, #.L_LEnd2
	mova	r4, #0;		movxm	m4, #-11328
	mova	r1, #-1;		or	 r2, r4, r4;		mov	r20, r4
	mova	r25, #2;		vldb	 x10, [p0], #192;		or	 r21, r1, r1;		mov	r22, r5
	mova	r24, #40;		movs	p2, p0;		or	 r23, r1, r1;		add.nc	lc, r25, #0
.LBB5_1:                                // %for.body
                                        // =>This Inner Loop Header: Depth=1
	movxm	m5, #2048
	padda	 [p2], m5
	vlda	 x0, [p2], #64
	vldb	 x6, [p2], #64
	vlda	 x11, [p2], m1
	vldb	 x7, [p2], #64
	vlda	 x3, [p2], m2
	nop	
	vldb	 x0, [p2], #64
	vlda	 x8, [p2], #64
	nop	
	vmov	bmll0, x0
	vshift	x8, x6, x11, r6
	vldb	 x0, [p2], m1;		vshift	x4, x7, x3, r7
	vlda	 x1, [p2], #64;		vsel.8	 x4, x8, x4, r1:r0
	vldb	 x7, [p2, #0];		vmov	bmll2, x0
	vshift	x1, x0, x8, r16
	vlda	 x2, [p2, #64];		vsel.8	 x0, x4, x1, r3:r2
	movxm	m5, #2368
	paddb	 [p2], #64;		vmov	bmll1, x0
	vldb	 x9, [p2], m1;		vmov	x4, x6
	vlda	 x5, [p2], #64;		vmov	bmhl0, x4
	vldb	 x1, [p2], m3;		vshift	x9, x1, x7, r17
	vshift	x1, x8, x0, r16
	vmov	bmll3, x2
	vmov	x2, x0
	vsel.8	 x0, x1, x9, r21:r20
	vmov	bmll4, x0
	vshift	x0, x7, x9, r17
	vshift	x5, x5, x1, r18
	vsel.8	 x0, x0, x5, r23:r22
	vldb	 x5, [p2], m5;		movxm	m5, #4672
	vmov	bmlh0, x0
	vmov	x0, bmll0
	vmov	bmll0, x2
	vshift	x0, x0, x6, r6
	vmov	x6, x11
	vlda	 x0, [p2], m2;		vshift	x11, x4, x11, r16
	vldb	 x4, [p2], m5;		vsel.8	 x0, x10, x0, r5:r4
	vmov	bmlh4, x0
	vshift	x0, x10, x5, r7
	vsel.8	 x0, x0, x11, r5:r4
	vmov	x11, x8
	vmov	bmlh1, x0
	vshift	x10, x6, x0, r16
	vshift	x3, x3, x4, r17
	vsel.8	 x10, x10, x3, r1:r0
	vmov	x3, bmll2
	vshift	x3, x3, x8, r18
	vsel.8	 x8, x10, x3, r3:r2
	vlda	 x10, [p2], m2;		vshift	x10, x7, x9, r19
	vldb	 x8, [p2], m3;		vshift	x3, x11, x2, r18
	vmov	x7, x11
	vshift	x11, x6, x0, r18
	vsel.8	 x2, x3, x10, r21:r20
	vmov	bmlh3, x8
	vmov	x3, bmll4
	vmov	bmlh2, x2
	vshift	x2, x1, x8, r24
	vmov	bmll2, x8
	vmov	x8, bmlh4
	vshift	x8, x9, x10, r19
	vlda	 x8, [p2], m6;		vst	 x8, [p1], #64;		vsel.8	 x2, x8, x2, r23:r22
	vmov	bmlh4, x2
	vmov	x2, bmll1
	vmov	x2, bmhl0
	vst	 x2, [p1], #64;		vshift	x2, x2, x6, r18
	vmov	x3, bmll0
	vst	 x3, [p1], #64;		vldb	 x2, [p2], m7;		vshift	x7, x7, x3, r24
	vshift	x1, x5, x8, r17
	vsel.8	 x2, x1, x2, r5:r4
	vlda	 x11, [p2], m6;		vmov	x1, bmlh0
	vmov	bmll1, x2
	vldb	 x7, [p0, #0];		vmov	x1, bmlh1
	vst	 x1, [p1], #64;		vmov	x1, bmlh3
	vst	 x1, [p1], #64;		vshift	x4, x4, x2, r19
	vsel.8	 x4, x11, x4, r1:r0
	vsel.8	 x1, x4, x7, r3:r2
	vst	 x1, [p1], #64;		vshift	x4, x3, x11, r24
	vsel.8	 x9, x4, x9, r21:r20
	vlda	 x8, [p2], m0;		vshift	x4, x8, x7, r19
	vldb	 x5, [p2], m6;		vmov	x8, bmlh2
	vshift	x8, x6, x0, r24
	vst	 x8, [p1], #64;		vmov	x6, bmlh4
	vsel.8	 x4, x4, x8, r5:r4
	vmov	x6, bmll1
	vst	 x6, [p1], #64;		vmov	x6, bmll2
	vst	 x6, [p1], #64;		vshift	x6, x6, x8, r6
	vlda	 x2, [p2], m7;		vshift	x0, x0, x5, r24
	vsel.8	 x6, x10, x6, r23:r22
	vldb	 x1, [p2], m7;		vsel.8	 x0, x0, x2, r1:r0
	vlda	 x6, [p2], m4;		vshift	x2, x3, x11, r6
	vst	 x1, [p1], #64;		vsel.8	 x0, x0, x2, r3:r2
	vst	 x9, [p1], #64;		vmov	x6, bmll3
	vst	 x6, [p1], #64;		vshift	x6, x6, x10, r7
	vshift	x2, x11, x2, r6
	vsel.8	 x2, x2, x6, r21:r20
	vst	 x4, [p1], #64;		vshift	x10, x10, x1, r7
	vst	 x0, [p1], #64;		vshift	x4, x8, x6, r16
	movs	p0, p2;		vsel.8	 x0, x10, x4, r23:r22
	vst	 x2, [p1], #64
.L_LEnd2:
	nopa	;		nopb	;		vst	 x0, [p1], #64;		nopx	;		vmov	x10, x7;		nopv	
// %bb.2:                               // %for.cond.cleanup
	nopa	;		ret	lr
	nop	                                //  Delay Slot 5
	nop	                                //  Delay Slot 4
	nop	                                //  Delay Slot 3
	nop	                                //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end5:
	.size	gqd_prepl_92a75326, .Lfunc_end5-gqd_prepl_92a75326
                                        // -- End function
	.section	.text.gqd_preph_9ee3fdbc,"ax",@progbits
	.globl	gqd_preph_9ee3fdbc              // -- Begin function gqd_preph_9ee3fdbc
	.p2align	4
	.type	gqd_preph_9ee3fdbc,@function
gqd_preph_9ee3fdbc:                     // @gqd_preph_9ee3fdbc
// %bb.0:                               // %entry
	nopa	;		nopb	;		nops	;		movxm	r2, #-65536;		nopv	
	nopa	;		movxm	r5, #-16777216
	movxm	dj7, #4604
	movxm	dj0, #6904
	movxm	dj1, #6908
	movxm	dj2, #9208
	movxm	dj3, #9212
	mova	r6, #24;		movxm	dj4, #11512
	mova	r7, #48;		movxm	ls, #.LBB6_1
	mova	r16, #8;		movxm	le, #.L_LEnd3
	mova	r17, #32;		movxm	dj5, #11516
	mova	r4, #2;		paddxm	 [sp], #64
	mova	r0, #0;		or	 r19, r8, r8;		add.nc	lc, r4, #0
	mova	r1, #128;		or	 r20, r0, r0;		vbcst.8	 x11, r0
	mova	r3, #-1;		or	 r4, r0, r0;		vbcst.32	 x4, r0
	mova	r1, #-256;		or	 r21, r3, r3;		vbcst.8	 x2, r1
	mova	r18, #56;		paddb	 [p0], #192;		or	 r22, r1, r1;		mov	r23, r3;		st	 r9, [sp, #-64] // 4-byte Folded Spill
.LBB6_1:                                // %for.body
                                        // =>This Inner Loop Header: Depth=1
	mova	dj6, #-152;		nopb	;		nopxm	;		nops	
	lda	 r24, [p0, dj6]
	mova	dj6, #-148
	lda	 r25, [p0, dj6]
	movxm	dj6, #2152
	lda	 r26, [p0, dj6];		movxm	dj6, #2156
	lda	 r27, [p0, dj6]
	movxm	dj6, #4456
	lda	 r28, [p0, dj6];		movxm	dj6, #4460
	lda	 r29, [p0, dj6];		movxm	dj6, #6760
	vsel.8	 x8, x11, x2, r25:r24
	lda	 r24, [p0, dj6];		movxm	dj6, #6764
	lda	 r25, [p0, dj6];		movxm	dj6, #9064
	vsel.8	 x10, x11, x2, r27:r26
	lda	 r26, [p0, dj6];		movxm	dj6, #9068
	vshift	x0, x4, x10, r6
	vshift	x1, x10, x4, r6
	lda	 r27, [p0, dj6];		movxm	dj6, #11368
	vsel.8	 x0, x8, x0, r1:r0
	vsel.8	 x3, x11, x2, r29:r28
	vshift	x6, x4, x3, r7
	vmov	bmll0, x0
	vsel.8	 x5, x1, x6, r3:r2
	vsel.8	 x7, x11, x2, r25:r24
	lda	 r24, [p0, dj6];		movxm	dj6, #11372
	lda	 r25, [p0, dj6];		vshift	x9, x4, x7, r16
	mova	dj6, #-104;		vshift	x8, x7, x4, r16
	lda	 r28, [p0, dj6];		vsel.8	 x0, x5, x9, r5:r4
	mova	dj6, #-100;		vsel.8	 x10, x11, x2, r27:r26
	lda	 r29, [p0, dj6];		movxm	dj6, #2200
	vmov	bmll1, x0
	vshift	x0, x4, x10, r17
	vshift	x1, x10, x4, r17
	lda	 r26, [p0, dj6];		movxm	dj6, #2204
	vsel.8	 x0, x8, x0, r21:r20
	lda	 r27, [p0, dj6];		movxm	dj6, #4504
	vmov	bmll2, x0
	vsel.8	 x3, x11, x2, r25:r24
	lda	 r24, [p0, dj6];		movxm	dj6, #4508
	vshift	x3, x4, x3, r18
	lda	 r25, [p0, dj6];		movxm	dj6, #6808
	vsel.8	 x6, x11, x2, r29:r28
	vsel.8	 x0, x1, x3, r23:r22
	lda	 r28, [p0, dj6];		movxm	dj6, #6812
	lda	 r29, [p0, dj6];		movxm	dj6, #9112
	vmov	bmll3, x0
	vsel.8	 x5, x11, x2, r27:r26
	lda	 r26, [p0, dj6];		movxm	dj6, #9116
	vshift	x7, x4, x5, r6
	vshift	x8, x5, x4, r6
	lda	 r27, [p0, dj6];		movxm	dj6, #11416
	vsel.8	 x9, x6, x7, r1:r0
	vsel.8	 x10, x11, x2, r25:r24
	lda	 r24, [p0, dj6];		movxm	dj6, #11420
	vshift	x10, x4, x10, r7
	lda	 r25, [p0, dj6];		vsel.8	 x0, x11, x2, r29:r28
	mova	dj6, #-56;		vsel.8	 x8, x8, x10, r3:r2
	lda	 r28, [p0, dj6];		vshift	x1, x4, x0, r16
	mova	dj6, #-52;		vshift	x3, x0, x4, r16
	lda	 r29, [p0, dj6];		movxm	dj6, #2248
	vsel.8	 x8, x8, x1, r5:r4
	vsel.8	 x6, x11, x2, r27:r26
	lda	 r30, [p0, dj6];		movxm	dj6, #2252
	vshift	x5, x4, x6, r17
	vshift	x7, x6, x4, r17
	lda	 r31, [p0, dj6];		movxm	dj6, #4552
	vsel.8	 x3, x3, x5, r21:r20
	lda	 r26, [p0, dj6];		movxm	dj6, #4556
	lda	 r27, [p0, dj6];		movxm	dj6, #6856
	vsel.8	 x10, x11, x2, r25:r24
	lda	 r24, [p0, dj6];		movxm	dj6, #6860
	vshift	x10, x4, x10, r18
	lda	 r25, [p0, dj6];		movxm	dj6, #9160
	vsel.8	 x7, x7, x10, r23:r22
	vsel.8	 x0, x11, x2, r29:r28
	vsel.8	 x1, x11, x2, r31:r30
	lda	 r30, [p0, dj6];		movxm	dj6, #9164
	vshift	x6, x4, x1, r6
	vshift	x10, x1, x4, r6
	lda	 r31, [p0, dj6];		movxm	dj6, #11464
	vsel.8	 x5, x0, x6, r1:r0
	vsel.8	 x0, x11, x2, r27:r26
	lda	 r28, [p0, dj6];		movxm	dj6, #11468
	vshift	x0, x4, x0, r7
	lda	 r29, [p0, dj6];		movxm	dj6, #2296
	vsel.8	 x1, x11, x2, r25:r24
	vsel.8	 x10, x10, x0, r3:r2
	lda	 r26, [p0, dj6];		movxm	dj6, #2300
	vmov	x0, bmll0
	vshift	x6, x4, x1, r16
	vshift	x1, x1, x4, r16
	lda	 r27, [p0, dj6];		movxm	dj6, #4600
	vsel.8	 x10, x10, x6, r5:r4
	lda	 r24, [p0, #-8];		vmov	x0, bmll1
	lda	 r25, [p0, #-4];		vst	 x0, [p1], #64;		vsel.8	 x0, x11, x2, r31:r30
	vst	 x0, [p1], #64;		vshift	x6, x4, x0, r17
	vshift	x0, x0, x4, r17
	vsel.8	 x1, x1, x6, r21:r20
	vmov	x6, bmll2
	lda	 r8, [p0, dj2];		vmov	x6, bmll3
	lda	 r9, [p0, dj3];		vst	 x6, [p1], #64;		vsel.8	 x6, x11, x2, r29:r28
	lda	 r30, [p0, dj6];		vst	 x6, [p1], #64;		vsel.8	 x9, x11, x2, r25:r24
	lda	 r31, [p0, dj7];		vst	 x9, [p1], #64;		vshift	x6, x4, x6, r18
	vsel.8	 x0, x0, x6, r23:r22
	vsel.8	 x8, x11, x2, r27:r26
	lda	 r28, [p0, dj0];		vst	 x8, [p1], #64;		vshift	x6, x4, x8, r6
	lda	 r29, [p0, dj1];		vshift	x3, x8, x4, r6
	vst	 x3, [p1], #64;		vsel.8	 x8, x11, x2, r9:r8
	vsel.8	 x9, x9, x6, r1:r0
	lda	 r24, [p0, dj4];		vsel.8	 x7, x11, x2, r31:r30
	lda	 r25, [p0, dj5];		vst	 x7, [p1], #64;		vshift	x7, x4, x7, r7
	vsel.8	 x3, x3, x7, r3:r2
	vshift	x7, x4, x8, r17
	vst	 x5, [p1], #64;		vsel.8	 x5, x11, x2, r29:r28
	vst	 x10, [p1], #64;		vshift	x1, x8, x4, r17
	vst	 x1, [p1], #64;		vshift	x10, x4, x5, r16
	vshift	x6, x5, x4, r16
	vsel.8	 x0, x11, x2, r25:r24
	vst	 x0, [p1], #64;		vsel.8	 x6, x6, x7, r21:r20
	vsel.8	 x3, x3, x10, r5:r4
	vst	 x9, [p1], #64;		vshift	x0, x4, x0, r18
	vst	 x3, [p1], #64;		vsel.8	 x1, x1, x0, r23:r22
	vst	 x6, [p1], #64
.L_LEnd3:
	nopa	;		paddb	 [p0], #192;		vst	 x1, [p1], #64;		nopxm	;		nopv	
// %bb.2:                               // %for.cond.cleanup
	lda	 r9, [sp, #-64];		nopb	;		nopxm	 // 4-byte Folded Reload
	ret	lr
	nop	                                //  Delay Slot 5
	nop	                                //  Delay Slot 4
	nop	                                //  Delay Slot 3
	paddxm	 [sp], #-64                     //  Delay Slot 2
	mov	r8, r19                         //  Delay Slot 1
.Lfunc_end6:
	.size	gqd_preph_9ee3fdbc, .Lfunc_end6-gqd_preph_9ee3fdbc
                                        // -- End function
	.section	.text.gqd_prep_000d0068,"ax",@progbits
	.globl	gqd_prep_000d0068               // -- Begin function gqd_prep_000d0068
	.p2align	4
	.type	gqd_prep_000d0068,@function
gqd_prep_000d0068:                      // @gqd_prep_000d0068
// %bb.0:                               // %entry
	nopa	;		nopb	;		paddxm	 [sp], #64;		nops	
	mova	r1, #384;		jl	#gqd_prepl_92a75326
	st	 p6, [sp, #-60];		mul	r0, r0, r1 // 4-byte Folded Spill Delay Slot 5
	mov	p6, p0                          //  Delay Slot 4
	st	 lr, [sp, #-64];		mov	m1, r0  // 4-byte Folded Spill Delay Slot 3
	padda	 [p6], m1;		st	 p7, [sp, #-56];		movxm	m0, #3072 // 4-byte Folded Spill Delay Slot 2
	movs	p7, p1;		paddb	 [p1], m0;		mov	p0, p6 //  Delay Slot 1
	lda	 p6, [sp, #-60];		nopx	        // 4-byte Folded Reload
	lda	 lr, [sp, #-64]                 // 4-byte Folded Reload
	lda	 p7, [sp, #-56]                 // 4-byte Folded Reload
	j	#gqd_preph_9ee3fdbc
	nop	                                //  Delay Slot 5
	nop	                                //  Delay Slot 4
	movs	p0, p6;		movxm	m0, #5120       //  Delay Slot 3
	paddb	 [p7], m0;		paddxm	 [sp], #-64 //  Delay Slot 2
	movs	p1, p7                          //  Delay Slot 1
.Lfunc_end7:
	.size	gqd_prep_000d0068, .Lfunc_end7-gqd_prep_000d0068
                                        // -- End function
	.section	.text.gqd_iq3sg_41a5616f,"ax",@progbits
	.globl	gqd_iq3sg_41a5616f              // -- Begin function gqd_iq3sg_41a5616f
	.p2align	4
	.type	gqd_iq3sg_41a5616f,@function
gqd_iq3sg_41a5616f:                     // @gqd_iq3sg_41a5616f
// %bb.0:                               // %entry
	movxm	dj5, #1024
	movxm	r16, #52428
	nopx	;		mov	r0, p3
	mova	dn0, #7;		movxm	m1, #-1728
	movs	dn1, dn0;		vbcst.32	 x0, r0
	mova	dj1, #256;		movs	m4, m1;		mov	r0, p4
	mova	dc0, #0;		movs	dj4, dj1;		vbcst.32	 x2, r0
	movs	dc4, dc0;		movxm	r0, #1028
	movs	dn4, dn1;		vsel.32	 x2, x0, x2, r16
	vldb.2d	 x10, [p0], d4;		vbcst.16	 x0, r0
	movs	dc1, dc0;		movxm	r0, #2056
	vldb.2d	 x8, [p1], d1;		vmov	bmll1, x0
	vbcst.16	 x0, r0
	vmov	bmll2, x0
	vmov	x4, bmll1
	mova	r1, #296;		movxm	dj6, #1088
	mova	dj0, #128;		vmov	x4, bmll2;		vmul	dm0, x10, x4,r1
	movs	dj2, dj0;		movxm	m0, #1152
	mova	m2, #-864;		movs	dn2, dn1;		mov	dc2, dc0;		vmac	dm0, dm0, x8, x4,r1
	vldb.2d	 wl10, [p2], d2;		movxm	ls, #.LBB8_1
	movxm	le, #.L_LEnd4
	mova	r2, #32;		mov	crunpacksize, #0
	mova	r0, #64;		add.nc	lc, r2, #-1
	vbcst.8	 x0, r0
	vmov	x5, bmll0
	vadd.32	 x5, x2, x5
	vextract.64	 r3:r2, x10, #0, vaddsign1
	vldb.4x16.lo	 wl7, wl5;		vextract.64	 r5:r4, x10, #1, vaddsign1
	vldb.4x16.hi	 wh7, wl5;		vmov	x3, bmhh0
	vldb.4x16.lo	 wl9, wh5;		vadd.32	 x11, x2, x3
	vldb.4x16.hi	 wh9, wh5;		vextract.64	 r17:r16, x10, #2, vaddsign1
	movs	m3, m1;		vldb.4x16.lo	 wl8, wl11;		vextract.64	 r7:r6, x10, #3, vaddsign1
	movs	dj3, dj1;		vldb.4x16.hi	 wh8, wl11;		vmov	x8, bmhl0
	movs	dn3, dn1;		vldb.4x16.lo	 wl10, wh11;		vadd.32	 x5, x2, x8
	movs	dc3, dc1;		vldb.4x16.hi	 wh10, wh11;		vmov	x1, bmlh0
	mova	r0, #24;		vldb.4x16.hi	 wh3, wh5;		movs	dc1, dc4;		vadd.32	 x1, x2, x1
.LBB8_1:                                // %for.body
                                        // =>This Inner Loop Header: Depth=1
	vldb.4x16.hi	 wh9, wl5
	vldb.4x16.lo	 wl9, wl5
	vldb.4x16.lo	 wl3, wh5
	vldb.2d	 x11, [p0], d1
	vldb.4x16.hi	 wh5, wh1
	vldb.2d	 x8, [p1], d3
	vldb.4x16.lo	 wl5, wh1;		vshuffle	x7, x7, x9, r0
	vunpack	x10, wl10, unpacksign0
	vldb.4x16.hi	 wh9, wl1;		vmov	x4, bmll1
	vldb.4x16.lo	 wl9, wl1
	vunpack	x3, wl3, unpacksign0;		vmov	x4, bmll2;		vmul	dm4, x11, x4,r1
	vunpack	x1, wl7, unpacksign0;		vshuffle	x10, x8, x10, r0
	mov	r18, r2;		vmac	dm0, dm4, x8, x4,r1
	vunpack	x8, wl8, unpacksign0;		mov	r19, r3
	vshuffle	x3, x9, x3, r0
	vaddsub.8	 x10, x0, x10, r7:r6
	vshuffle	x8, x9, x5, r0
	vaddsub.8	 x3, x0, x3, r17:r16
	vst	 x10, [p5, dj6];		vmov	x7, bmll0
	vadd.32	 x7, x2, x7
	vst	 x3, [p5, dj5];		vldb.2d	 wl3, [p2], d2;		vmov	x5, bmhl0
	vldb.4x16.hi	 wh9, wh7;		vmov	x10, bmhh0
	vldb.4x16.lo	 wl9, wh7;		vadd.32	 x4, x2, x10
	vldb.4x16.hi	 wh7, wl7;		vmov	x11, bmlh0
	vldb.4x16.hi	 wh10, wh4;		vadd.32	 x5, x2, x5
	vldb.4x16.lo	 wl10, wh4;		vaddsub.8	 x6, x0, x8, r5:r4
	vldb.4x16.hi	 wh8, wl4;		vaddsub.8	 x4, x0, x1, r19:r18
	vldb.4x16.lo	 wl8, wl4;		vadd.32	 x1, x2, x11
	vldb.4x16.lo	 wl7, wl7;		vextract.64	 r3:r2, x3, #0, vaddsign1
	vst	 x6, [p5, #64];		vextract.64	 r7:r6, x3, #3, vaddsign1
	vst.2d	 x4, [p5], d0;		vextract.64	 r17:r16, x3, #2, vaddsign1
.L_LEnd4:
	nopa	;		vldb.4x16.hi	 wh3, wh5;		nops	;		nopx	;		vextract.64	 r5:r4, x3, #1, vaddsign1;		nopv	
// %bb.2:
	nopa	;		vldb.4x16.lo	 wl2, wl1;		nopxm	;		nops	
	vldb.4x16.hi	 wh2, wl1
	vldb.4x16.lo	 wl4, wh1
	vldb.4x16.hi	 wh4, wh1
	vldb.4x16.lo	 wl6, wl5
	vldb.4x16.hi	 wh6, wl5
	vldb.4x16.lo	 wl4, wh5
	vunpack	x1, wl1, unpacksign0
	vunpack	x2, wl2, unpacksign0
	vunpack	x4, wl4, unpacksign0
	vunpack	x6, wl6, unpacksign0;		vshuffle	x1, x7, x9, r0
	vshuffle	x2, x2, x4, r0
	vmov	wh4, wh3
	vshuffle	x4, x6, x4, r0
	vshuffle	x6, x8, x10, r0
	vaddsub.8	 x8, x0, x1, r3:r2
	movs	p0, p5;		ret	lr;		vaddsub.8	 x2, x0, x2, r5:r4
	vst.2d	 x8, [p0], d0;		vaddsub.8	 x4, x0, x4, r17:r16 //  Delay Slot 5
	vst	 x2, [p5, #64];		vaddsub.8	 x0, x0, x6, r7:r6 //  Delay Slot 4
	vst	 x4, [p5, dj5]                  //  Delay Slot 3
	vst	 x0, [p5, dj6]                  //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end8:
	.size	gqd_iq3sg_41a5616f, .Lfunc_end8-gqd_iq3sg_41a5616f
                                        // -- End function
	.section	.text.gqd_iq3s_e7549aaf,"ax",@progbits
	.globl	gqd_iq3s_e7549aaf               // -- Begin function gqd_iq3s_e7549aaf
	.p2align	4
	.type	gqd_iq3s_e7549aaf,@function
gqd_iq3s_e7549aaf:                      // @gqd_iq3s_e7549aaf
// %bb.0:                               // %entry
	nopa	;		nopb	;		nops	;		movxm	r0, #-15552;		nopv	
	mov	crrnd, #12
	movxm	ls, #.LBB9_1
	mova	m0, #-224;		mov	dc0, #0
	mova	dn0, #1;		mov	dj0, #256
	vlda.2d	 wl11, [p1], d0;		vldb.unpack	 x10, unpacksign0, [p0], #32;		movxm	le, #.L_LEnd5
	vldb.unpack	 x3, unpacksign0, [p0], #32;		mov	crunpacksize, #1
	vbcst.16	 x0, r0
	mova	r3, #16;		movxm	r0, #17152
	vldb.unpack	 x11, unpacksign0, [p0], #32;		add.nc	lc, r3, #-1
	vbcst.16	 x2, r0
	vmov	x1, x0
	mova	r0, #52;		vldb.unpack	 x10, unpacksign0, [p0], #32;		vextbcst.128	 x8, x11, #0
	mova	r1, #53;		vldb.unpack	 x3, unpacksign0, [p0], #32;		vshuffle	x6, x8, x8, r0
	vldb.unpack	 x11, unpacksign0, [p0], #32;		vshuffle	x7, x8, x8, r1
	mova	r2, #828;		vldb.unpack	 x10, unpacksign0, [p0], #32;		vextbcst.128	 x9, x11, #1
	vldb.unpack	 x3, unpacksign0, [p0], #32;		vshuffle	x4, x9, x9, r0;		vmul.f	dm0, y3, y0, r2
	vldb.unpack	 x11, unpacksign0, [p0], #32;		vshuffle	x5, x9, x9, r1
	vldb.unpack	 x10, unpacksign0, [p0], #32;		vadd.16	 x8, x10, x2
	vldb.unpack	 x3, unpacksign0, [p0], #32;		vadd.16	 x9, x3, x2;		vmul.f	dm1, y2, y0, r2
	vldb.unpack	 x11, unpacksign0, [p0], #32;		vadd.16	 x8, x11, x2
	vldb.unpack	 x10, unpacksign0, [p0], #32;		vadd.16	 x9, x10, x2;		vmac.f	dm2, dm0, y4, y3, r2
	vldb.unpack	 x3, unpacksign0, [p0], #32;		vadd.16	 x8, x3, x2
	vadd.16	 x9, x11, x2;		vmac.f	dm3, dm1, y4, y2, r2
	vadd.16	 x8, x10, x2
	vadd.16	 x9, x3, x2;		vmac.f	dm4, dm0, y4, y3, r2
	mova	r26, #0;		vadd.16	 x8, x11, x2
	vst.push.576.conv.bfp16ebs8.fp32	 dm2, [p2, sf, r26];		vldb.unpack	 x6, unpacksign0, [p0], #32;		vadd.16	 x9, x10, x2;		vmac.f	dm2, dm1, y4, y2, r2
	vst.flush.512.conv	 [p2, sf, r26];		vldb.unpack	 x7, unpacksign0, [p0], #32;		vadd.16	 x8, x3, x2
	vst.push.576.conv.bfp16ebs8.fp32	 dm3, [p2, sf, r26];		vadd.16	 x9, x11, x2;		vmac.f	dm3, dm0, y4, y3, r2
	vst.flush.512.conv	 [p2, sf, r26];		vadd.16	 x8, x10, x2
.LBB9_1:                                // %for.body
                                        // =>This Inner Loop Header: Depth=1
	vlda.2d	 wl11, [p1], d0;		vldb.unpack	 x10, unpacksign0, [p0], #32;		vst.push.576.conv.bfp16ebs8.fp32	 dm4, [p2, sf, r26];		nopx	;		vadd.16	 x9, x3, x2;		vmac.f	dm4, dm1, y4, y2, r2
	nopa	;		vldb.unpack	 x3, unpacksign0, [p0], #32;		vst.flush.512.conv	 [p2, sf, r26];		nopxm	;		nopv	
	vst.push.576.conv.bfp16ebs8.fp32	 dm2, [p2, sf, r26];		nopx	;		vmac.f	dm0, dm0, y4, y3, r2
	vst.flush.512.conv	 [p2, sf, r26];		vadd.16	 x10, x6, x2
	vst.push.576.conv.bfp16ebs8.fp32	 dm3, [p2, sf, r26];		vldb.unpack	 x11, unpacksign0, [p0], #32;		vadd.16	 x11, x7, x2
	vst.flush.512.conv	 [p2, sf, r26]
	vst.push.576.conv.bfp16ebs8.fp32	 dm4, [p2, sf, r26];		vmac.f	dm1, dm1, y5, y2, r2
	vst.flush.512.conv	 [p2, sf, r26];		vldb.unpack	 x10, unpacksign0, [p0], #32;		vextbcst.128	 x8, x11, #0
	vldb.unpack	 x3, unpacksign0, [p0], #32;		vshuffle	x6, x8, x8, r0
	vldb.unpack	 x11, unpacksign0, [p0], #32;		vshuffle	x7, x8, x8, r1
	vst.push.576.conv.bfp16ebs8.fp32	 dm0, [p2, sf, r26];		vldb.unpack	 x10, unpacksign0, [p0], #32;		vextbcst.128	 x9, x11, #1
	vldb.unpack	 x3, unpacksign0, [p0], #32;		vshuffle	x4, x9, x9, r0;		vmul.f	dm0, y3, y0, r2
	vldb.unpack	 x11, unpacksign0, [p0], #32;		vshuffle	x5, x9, x9, r1
	vst.flush.512.conv	 [p2, sf, r26];		vldb.unpack	 x10, unpacksign0, [p0], #32;		vadd.16	 x8, x10, x2
	vst.push.576.conv.bfp16ebs8.fp32	 dm1, [p2, sf, r26];		vldb.unpack	 x3, unpacksign0, [p0], #32;		vadd.16	 x9, x3, x2;		vmul.f	dm1, y2, y0, r2
	vst.flush.512.conv	 [p2, sf, r26];		vldb.unpack	 x11, unpacksign0, [p0], #32;		vadd.16	 x8, x11, x2
	vldb.unpack	 x10, unpacksign0, [p0], #32;		vadd.16	 x9, x10, x2;		vmac.f	dm2, dm0, y4, y3, r2
	vldb.unpack	 x3, unpacksign0, [p0], #32;		vadd.16	 x8, x3, x2
	vadd.16	 x9, x11, x2;		vmac.f	dm3, dm1, y4, y2, r2
	vadd.16	 x8, x10, x2
	vadd.16	 x9, x3, x2;		vmac.f	dm4, dm0, y4, y3, r2
	vadd.16	 x8, x11, x2
	vst.push.576.conv.bfp16ebs8.fp32	 dm2, [p2, sf, r26];		vldb.unpack	 x6, unpacksign0, [p0], #32;		vadd.16	 x9, x10, x2;		vmac.f	dm2, dm1, y4, y2, r2
	vst.flush.512.conv	 [p2, sf, r26];		vldb.unpack	 x7, unpacksign0, [p0], #32;		vadd.16	 x8, x3, x2
	vst.push.576.conv.bfp16ebs8.fp32	 dm3, [p2, sf, r26];		vadd.16	 x9, x11, x2;		vmac.f	dm3, dm0, y4, y3, r2
.L_LEnd5:
	nopa	;		nopb	;		vst.flush.512.conv	 [p2, sf, r26];		nopx	;		vadd.16	 x8, x10, x2;		nopv	
// %bb.2:                               // %for.cond.cleanup
	nopa	;		nopb	;		vst.push.576.conv.bfp16ebs8.fp32	 dm4, [p2, sf, r26];		nopx	;		vadd.16	 x9, x3, x2;		vmac.f	dm4, dm1, y4, y2, r2
	vst.flush.512.conv	 [p2, sf, r26];		nopx	
	vst.push.576.conv.bfp16ebs8.fp32	 dm2, [p2, sf, r26];		vmac.f	dm0, dm0, y4, y3, r2
	vst.flush.512.conv	 [p2, sf, r26];		vadd.16	 x10, x6, x2
	vst.push.576.conv.bfp16ebs8.fp32	 dm3, [p2, sf, r26];		vadd.16	 x11, x7, x2
	vst.flush.512.conv	 [p2, sf, r26]
	vst.push.576.conv.bfp16ebs8.fp32	 dm4, [p2, sf, r26];		vmac.f	dm1, dm1, y5, y2, r2
	vst.flush.512.conv	 [p2, sf, r26]
	nop	
	nop	
	vst.push.576.conv.bfp16ebs8.fp32	 dm0, [p2, sf, r26]
	nop	
	nop	
	vst.flush.512.conv	 [p2, sf, r26]
	vst.push.576.conv.bfp16ebs8.fp32	 dm1, [p2, sf, r26];		ret	lr
	vst.flush.512.conv	 [p2, sf, r26]  //  Delay Slot 5
	nop	                                //  Delay Slot 4
	nop	                                //  Delay Slot 3
	nop	                                //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end9:
	.size	gqd_iq3s_e7549aaf, .Lfunc_end9-gqd_iq3s_e7549aaf
                                        // -- End function
	.section	.text.gqd_dq_83f98891,"ax",@progbits
	.globl	gqd_dq_83f98891                 // -- Begin function gqd_dq_83f98891
	.p2align	4
	.type	gqd_dq_83f98891,@function
gqd_dq_83f98891:                        // @gqd_dq_83f98891
// %bb.0:                               // %entry
	nopa	;		nopb	;		nops	;		paddxm	 [sp], #64;		nopv	
	st	 r8, [sp, #-48];		nopb	;		nopx	 // 4-byte Folded Spill
	st	 p6, [sp, #-36]                 // 4-byte Folded Spill
	st	 r9, [sp, #-44]                 // 4-byte Folded Spill
	st	 r10, [sp, #-40]                // 4-byte Folded Spill
	st	 p7, [sp, #-32];		jl	#gqd_prep_000d0068 // 4-byte Folded Spill
	st	 p2, [sp, #-64]                 // 4-byte Folded Spill Delay Slot 5
	st	 p4, [sp, #-60]                 // 4-byte Folded Spill Delay Slot 4
	st	 lr, [sp, #-52];		mov	r9, p3  // 4-byte Folded Spill Delay Slot 3
	st	 p5, [sp, #-56];		mov	r0, r1  // 4-byte Folded Spill Delay Slot 2
	movs	p6, p1;		or	 r8, r1, r1;		mov	r10, p0 //  Delay Slot 1
	nopa	;		nopb	;		nops	;		jl	#gqd_sbg_4de0f01f;		nopv	
	nopa	;		nopx	                //  Delay Slot 5
	nop	                                //  Delay Slot 4
	movs	p7, p6;		movxm	m0, #2048       //  Delay Slot 3
	padda	 [p7], m0                       //  Delay Slot 2
	movs	p1, p7;		or	 r0, r8, r8;		mov	p0, r10 //  Delay Slot 1
	lda	 p3, [sp, #-60];		nopb	;		nops	;		nopxm	;		nopv	 // 4-byte Folded Reload
	lda	 p4, [sp, #-56];		nopx	        // 4-byte Folded Reload
	jl	#gqd_iq3sg_41a5616f
	nop	                                //  Delay Slot 5
	movs	p0, p6;		movxm	m0, #3072       //  Delay Slot 4
	movs	p2, p7;		mov	p1, p6          //  Delay Slot 3
	movs	p5, r9;		movxm	m1, #5120       //  Delay Slot 2
	paddb	 [p1], m1;		padds	 [p0], m0 //  Delay Slot 1
	lda	 p2, [sp, #-64];		nopx	        // 4-byte Folded Reload
	lda	 p7, [sp, #-32]                 // 4-byte Folded Reload
	lda	 r10, [sp, #-40]                // 4-byte Folded Reload
	lda	 r9, [sp, #-44]                 // 4-byte Folded Reload
	lda	 lr, [sp, #-52]                 // 4-byte Folded Reload
	lda	 r8, [sp, #-48]                 // 4-byte Folded Reload
	lda	 p6, [sp, #-36]                 // 4-byte Folded Reload
	j	#gqd_iq3s_e7549aaf
	movx	r0, #9                          //  Delay Slot 5
	lshl	 r0, r8, r0;		mov	p0, r9  //  Delay Slot 4
	mov	m0, r0                          //  Delay Slot 3
	paddb	 [p6], m0;		paddxm	 [sp], #-64 //  Delay Slot 2
	movs	p1, p6                          //  Delay Slot 1
.Lfunc_end10:
	.size	gqd_dq_83f98891, .Lfunc_end10-gqd_dq_83f98891
                                        // -- End function
	.section	.text.gqd_pack_63529334,"ax",@progbits
	.globl	gqd_pack_63529334               // -- Begin function gqd_pack_63529334
	.p2align	4
	.type	gqd_pack_63529334,@function
gqd_pack_63529334:                      // @gqd_pack_63529334
// %bb.0:                               // %entry
	mova	m0, #144;		nopxm	
	mova	dj0, #128;		mov	dn0, #14
	mova	dn4, #7;		movxm	dj4, #-1776
	mova	dc4, #0;		movxm	ls, #.LBB11_1
	mova	r0, #960;		movs	dc0, dc4;		movxm	le, #.L_LEnd6
	nopa	;		vldb.3d.128	 wh2, [p0], d0;		nops	;		nopx	;		add.nc	lc, r0, #-7;		nopv	
	nopa	;		vldb.3d.128	 wh2, [p0], d0;		nops	;		nopxm	;		nopv	
	nopa	;		vldb.3d.128	 wh2, [p0], d0;		nops	;		nopxm	;		nopv	
	nopa	;		vldb.3d.128	 wh2, [p0], d0;		nops	;		nopxm	;		nopv	
	nopa	;		vldb.3d.128	 wh2, [p0], d0;		nops	;		nopxm	;		nopv	
	nopa	;		vldb.3d.128	 wh2, [p0], d0;		nops	;		nopxm	;		nopv	
	nopa	;		vldb.3d.128	 wh2, [p0], d0;		nops	;		nopxm	;		nopv	
.LBB11_1:                               // %for.body
                                        // =>This Inner Loop Header: Depth=1
.L_LEnd6:
	nopa	;		vldb.3d.128	 wh2, [p0], d0;		vst.128	 wh2, [p1], #16;		nopxm	;		nopv	
// %bb.2:                               // %for.cond.cleanup
	vst.128	 wh2, [p1], #16
	vst.128	 wh2, [p1], #16
	vst.128	 wh2, [p1], #16;		ret	lr
	vst.128	 wh2, [p1], #16                 //  Delay Slot 5
	vst.128	 wh2, [p1], #16                 //  Delay Slot 4
	vst.128	 wh2, [p1], #16                 //  Delay Slot 3
	vst.128	 wh2, [p1], #16                 //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end11:
	.size	gqd_pack_63529334, .Lfunc_end11-gqd_pack_63529334
                                        // -- End function
	.section	.text.gqd_mm_f97b9f1a,"ax",@progbits
	.globl	gqd_mm_f97b9f1a                 // -- Begin function gqd_mm_f97b9f1a
	.p2align	4
	.type	gqd_mm_f97b9f1a,@function
gqd_mm_f97b9f1a:                        // @gqd_mm_f97b9f1a
// %bb.0:                               // %entry
	mova	r1, #32;		mov	dn1, #7
	mova	r1, #0;		movs	p5, p2;		nopx	;		add.nc	lc, r1, #-1
	vlda.conv.fp32.bf16	 cmh1, [p5, #64];		or	 r25, r1, r1;		mov	r24, r1
	vlda.fill.512	 [p0, lf0, r24];		vldb.fill.512	 [p1, lf1, r25];		mov	dj3, #0
	vlda.pop.576	 ex1, [p0, lf0, r24];		vldb.pop.576	 ex8, [p1, lf1, r25];		movxm	m1, #2304
	vlda.pop.576	 ex11, [p0, lf0, r24];		vldb.pop.576	 ex10, [p1, lf1, r25];		movs	p3, p2;		mov	dj1, #256
	vlda.pop.576	 ex9, [p0, lf0, r24];		vldb.pop.576	 ex2, [p1, lf1, r25];		movs	m2, m1;		mov	dn2, dn1
	vlda.pop.576	 ex0, [p0, lf0, r24];		vldb.pop.576	 ex7, [p1, lf1, r25];		movs	dc2, dj3;		mov	dj2, dj1
	vlda.2d.conv.fp32.bf16	 cml1, [p3], d2;		vldb.pop.576	 ex3, [p1, lf1, r25]
	vlda.pop.576	 ex1, [p0, lf0, r24];		vldb.pop.576	 ex5, [p1, lf1, r25]
	vlda.conv.fp32.bf16	 cml2, [p5, #128];		vldb.pop.576	 ex4, [p1, lf1, r25];		movxm	m4, #2048
	vlda.conv.fp32.bf16	 cmh2, [p5, #192];		vldb.pop.576	 ex8, [p1, lf1, r25];		movx	r0, #780;		padds	 [p5], m4
	vlda.conv.fp32.bf16	 cml2, [p5], #64;		vldb.fill.512	 [p1, lf1, r25];		vmac.f	dm0, dm1, ex1, ex8, r0
	vlda.conv.fp32.bf16	 cmh2, [p5], #64;		vldb.pop.576	 ex10, [p1, lf1, r25]
	vlda.conv.fp32.bf16	 cml2, [p5, #0];		vldb.pop.576	 ex6, [p1, lf1, r25]
	vlda.conv.fp32.bf16	 cmh2, [p5, #64];		vldb.pop.576	 ex11, [p1, lf1, r25];		mov	p5, p3;		vmac.f	dm3, dm2, ex1, ex10, r0
	vlda.pop.576	 ex0, [p0, lf0, r24];		vldb.pop.576	 ex1, [p1, lf1, r25];		vmac.f	dm3, dm0, ex9, ex2, r0
	vlda.pop.576	 ex7, [p0, lf0, r24];		vldb.pop.576	 ex3, [p1, lf1, r25];		vmac.f	dm2, dm2, ex11, ex8, r0
	vlda.pop.576	 ex9, [p0, lf0, r24];		vldb.pop.576	 ex0, [p1, lf1, r25];		vmac.f	dm1, dm3, ex9, ex7, r0
	vlda.fill.512	 [p0, lf0, r24];		vldb.pop.576	 ex5, [p1, lf1, r25];		vmac.f	dm3, dm2, ex11, ex10, r0
	vlda.pop.576	 ex2, [p0, lf0, r24];		vldb.pop.576	 ex4, [p1, lf1, r25];		vmac.f	dm3, dm2, ex0, ex2, r0
	vlda.pop.576	 ex7, [p0, lf0, r24];		vmac.f	dm1, dm3, ex1, ex3, r0
	vlda.pop.576	 ex8, [p0, lf0, r24];		vmac.f	dm3, dm3, ex0, ex7, r0
	vlda.pop.576	 ex9, [p0, lf0, r24];		movxm	m3, #-9216;		vmac.f	dm3, dm1, ex1, ex5, r0
	vlda.pop.576	 ex10, [p0, lf0, r24];		movs	dn3, dn1;		mov	dc3, dj3;		vmac.f	dm1, dm3, ex0, ex3, r0
	vlda.pop.576	 ex2, [p0, lf0, r24];		padds.2d	 [p1], d3;		vmac.f	dm1, dm3, ex0, ex5, r0
	vlda.pop.576	 ex7, [p0, lf0, r24];		nopb	;		movs	m0, dj3;		movxm	dj0, #-1152;		vmac.f	dm3, dm1, ex7, ex4, r0
	vlda.pop.576	 ex6, [p0, lf0, r24];		movs	dn0, dn1;		mov	dc0, dj3;		vmac.f	dm1, dm1, ex9, ex4, r0
	padds.2d	 [p0], d0;		vmac.f	dm1, dm3, ex7, ex8, r0
	vmac.f	dm3, dm1, ex9, ex8, r0
	vmac.f	dm1, dm1, ex7, ex10, r0
	movxm	ls, #.LBB12_1;		vmac.f	dm3, dm3, ex2, ex10, r0
	movs	p4, p2;		movxm	le, #.L_LEnd7;		vmac.f	dm1, dm1, ex2, ex6, r0
	movs	dc1, dj3;		mov	crrnd, #12;		vmac.f	dm3, dm3, ex7, ex6, r0
.LBB12_1:                               // %_ZN3aie41block_vector_restrict_input_buffer_streamI9bfp16ebs8Lj64EL15aie_dm_resource6EE3popEv.exit1053.i
                                        // =>This Inner Loop Header: Depth=1
	vlda.conv.fp32.bf16	 cmh1, [p5, #64];		nopb	;		nops	;		or	 r25, r1, r1;		mov	r24, r1;		vmac.f	dm0, dm1, ex9, ex11, r0
	vlda.fill.512	 [p0, lf0, r24];		vldb.fill.512	 [p1, lf1, r25];		vmac.f	dm3, dm3, ex8, ex11, r0
	vlda.pop.576	 ex1, [p0, lf0, r24];		vldb.pop.576	 ex8, [p1, lf1, r25];		vmac.f	dm0, dm3, ex9, ex1, r0
	vlda.pop.576	 ex11, [p0, lf0, r24];		vldb.pop.576	 ex10, [p1, lf1, r25];		vmac.f	dm3, dm1, ex8, ex1, r0
	vlda.pop.576	 ex9, [p0, lf0, r24];		vldb.pop.576	 ex2, [p1, lf1, r25];		vmac.f	dm3, dm0, ex2, ex3, r0
	vlda.pop.576	 ex0, [p0, lf0, r24];		vldb.pop.576	 ex7, [p1, lf1, r25];		vmac.f	dm0, dm3, ex10, ex3, r0
	vlda.2d.conv.fp32.bf16	 cml1, [p3], d2;		vldb.pop.576	 ex3, [p1, lf1, r25];		vmac.f	dm3, dm3, ex10, ex0, r0
	vlda.pop.576	 ex1, [p0, lf0, r24];		vldb.pop.576	 ex5, [p1, lf1, r25];		vmac.f	dm0, dm0, ex2, ex0, r0
	vlda.conv.fp32.bf16	 cml2, [p5, #128];		vldb.pop.576	 ex4, [p1, lf1, r25];		vmac.f	dm1, dm3, ex6, ex5, r0
	vlda.conv.fp32.bf16	 cmh2, [p5, #192];		vldb.pop.576	 ex8, [p1, lf1, r25];		padds	 [p5], m4;		vmac.f	dm3, dm0, ex7, ex5, r0
	vlda.conv.fp32.bf16	 cml2, [p5], #64;		vldb.fill.512	 [p1, lf1, r25];		vmac.f	dm0, dm1, ex1, ex8, r0
	vlda.conv.fp32.bf16	 cmh2, [p5], #64;		vldb.pop.576	 ex10, [p1, lf1, r25];		vmac.f	dm3, dm3, ex7, ex4, r0
	vlda.conv.fp32.bf16	 cml2, [p5, #0];		vldb.pop.576	 ex6, [p1, lf1, r25];		vmac.f	dm0, dm0, ex6, ex4, r0
	vlda.conv.fp32.bf16	 cmh2, [p5, #64];		vldb.pop.576	 ex11, [p1, lf1, r25];		mov	p5, p3;		vmac.f	dm3, dm2, ex1, ex10, r0
	vlda.pop.576	 ex0, [p0, lf0, r24];		vldb.pop.576	 ex1, [p1, lf1, r25];		vmac.f	dm3, dm0, ex9, ex2, r0
	vlda.pop.576	 ex7, [p0, lf0, r24];		vldb.pop.576	 ex3, [p1, lf1, r25];		vst.2d.conv.bf16.fp32	 cml3, [p4], d1;		vmac.f	dm2, dm2, ex11, ex8, r0
	vlda.pop.576	 ex9, [p0, lf0, r24];		vldb.pop.576	 ex0, [p1, lf1, r25];		vst.conv.bf16.fp32	 cmh3, [p2, #64];		vmac.f	dm1, dm3, ex9, ex7, r0
	vlda.fill.512	 [p0, lf0, r24];		vldb.pop.576	 ex5, [p1, lf1, r25];		vst.conv.bf16.fp32	 cml3, [p2, #128];		vmac.f	dm3, dm2, ex11, ex10, r0
	vlda.pop.576	 ex2, [p0, lf0, r24];		vldb.pop.576	 ex4, [p1, lf1, r25];		vst.conv.bf16.fp32	 cmh3, [p2, #192];		vmac.f	dm3, dm2, ex0, ex2, r0
	vlda.pop.576	 ex7, [p0, lf0, r24];		padds	 [p2], m4;		vmac.f	dm1, dm3, ex1, ex3, r0
	vlda.pop.576	 ex8, [p0, lf0, r24];		vst.conv.bf16.fp32	 cml1, [p2], #64;		vmac.f	dm3, dm3, ex0, ex7, r0
	vlda.pop.576	 ex9, [p0, lf0, r24];		vst.conv.bf16.fp32	 cmh1, [p2], #64;		vmac.f	dm3, dm1, ex1, ex5, r0
	vlda.pop.576	 ex10, [p0, lf0, r24];		vst.conv.bf16.fp32	 cml0, [p2, #0];		vmac.f	dm1, dm3, ex0, ex3, r0
	vlda.pop.576	 ex2, [p0, lf0, r24];		padds.2d	 [p1], d3;		vmac.f	dm1, dm3, ex0, ex5, r0
	vlda.pop.576	 ex7, [p0, lf0, r24];		vst.conv.bf16.fp32	 cmh0, [p2, #64];		mov	p2, p4;		vmac.f	dm3, dm1, ex7, ex4, r0
	vlda.pop.576	 ex6, [p0, lf0, r24];		vmac.f	dm1, dm1, ex9, ex4, r0
	padds.2d	 [p0], d0;		vmac.f	dm1, dm3, ex7, ex8, r0
	vmac.f	dm3, dm1, ex9, ex8, r0
	vmac.f	dm1, dm1, ex7, ex10, r0
	vmac.f	dm3, dm3, ex2, ex10, r0
	vmac.f	dm1, dm1, ex2, ex6, r0
.L_LEnd7:
	nopa	;		nopb	;		nops	;		nopxm	;		vmac.f	dm3, dm3, ex7, ex6, r0
// %bb.2:                               // %_ZN12_GLOBAL__N_112mac_fc77a13cILi64ELi128EEEvPK9bfp16ebs8PKvPU3AS7K8bfloat16PU3AS7S6_.exit
	nopa	;		nopb	;		nops	;		nopxm	;		vmac.f	dm0, dm1, ex9, ex11, r0
	vmac.f	dm3, dm3, ex8, ex11, r0
	vmac.f	dm0, dm3, ex9, ex1, r0
	vmac.f	dm3, dm1, ex8, ex1, r0
	vmac.f	dm3, dm0, ex2, ex3, r0
	vmac.f	dm0, dm3, ex10, ex3, r0
	vmac.f	dm3, dm3, ex10, ex0, r0
	vmac.f	dm0, dm0, ex2, ex0, r0
	vmac.f	dm1, dm3, ex6, ex5, r0
	vmac.f	dm3, dm0, ex7, ex5, r0
	nop	
	vmac.f	dm3, dm3, ex7, ex4, r0
	vmac.f	dm0, dm0, ex6, ex4, r0
	nop	
	nop	
	vst.2d.conv.bf16.fp32	 cml3, [p4], d1
	vst.conv.bf16.fp32	 cmh3, [p2, #64]
	vst.conv.bf16.fp32	 cml3, [p2, #128]
	vst.conv.bf16.fp32	 cmh3, [p2, #192]
	padds	 [p2], m4
	vst.conv.bf16.fp32	 cml1, [p2], #64;		ret	lr
	vst.conv.bf16.fp32	 cmh1, [p2], #64 //  Delay Slot 5
	vst.conv.bf16.fp32	 cml0, [p2, #0] //  Delay Slot 4
	nop	                                //  Delay Slot 3
	vst.conv.bf16.fp32	 cmh0, [p2, #64];		mov	p2, p4 //  Delay Slot 2
	nop	                                //  Delay Slot 1
.Lfunc_end12:
	.size	gqd_mm_f97b9f1a, .Lfunc_end12-gqd_mm_f97b9f1a
                                        // -- End function
	.ident	"clang version 22.0.0 (https://github.com/Xilinx/llvm-aie ec5614f1a4d6f55751b81c75b9514a1cd5c414cf)"
	.section	".note.GNU-stack","",@progbits
	.addrsig
