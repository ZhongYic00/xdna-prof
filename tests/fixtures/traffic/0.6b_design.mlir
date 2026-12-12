aie.objectfifo.pool @l3d_A0__cons__pool(%mem_tile_0_1) {contiguous, depth = 47 : i32, fifoName = "l3d_A0"} : memref<10240xui8> {
aie.route_endpoint @l3d_A0__prod__dma(%shim_noc_tile_0_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_A0"}
aie.objectfifo.pool @l3d_a0__cons0__pool(%tile_0_4) {depth = 2 : i32, fifoName = "l3d_a0"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_a0__cons1__pool(%tile_0_5) {depth = 2 : i32, fifoName = "l3d_a0"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_A1__cons__pool(%mem_tile_1_1) {contiguous, depth = 47 : i32, fifoName = "l3d_A1"} : memref<10240xui8> {
aie.route_endpoint @l3d_A1__prod__dma(%shim_noc_tile_1_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_A1"}
aie.objectfifo.pool @l3d_a1__cons0__pool(%tile_1_4) {depth = 2 : i32, fifoName = "l3d_a1"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_a1__cons1__pool(%tile_1_5) {depth = 2 : i32, fifoName = "l3d_a1"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_A2__cons__pool(%mem_tile_2_1) {contiguous, depth = 47 : i32, fifoName = "l3d_A2"} : memref<10240xui8> {
aie.route_endpoint @l3d_A2__prod__dma(%shim_noc_tile_2_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_A2"}
aie.objectfifo.pool @l3d_a2__cons0__pool(%tile_2_4) {depth = 2 : i32, fifoName = "l3d_a2"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_a2__cons1__pool(%tile_2_5) {depth = 2 : i32, fifoName = "l3d_a2"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_A3__cons__pool(%mem_tile_3_1) {contiguous, depth = 47 : i32, fifoName = "l3d_A3"} : memref<10240xui8> {
aie.route_endpoint @l3d_A3__prod__dma(%shim_noc_tile_3_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_A3"}
aie.objectfifo.pool @l3d_a3__cons0__pool(%tile_3_4) {depth = 2 : i32, fifoName = "l3d_a3"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_a3__cons1__pool(%tile_3_5) {depth = 2 : i32, fifoName = "l3d_a3"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_A4__cons__pool(%mem_tile_4_1) {contiguous, depth = 47 : i32, fifoName = "l3d_A4"} : memref<10240xui8> {
aie.route_endpoint @l3d_A4__prod__dma(%shim_noc_tile_4_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_A4"}
aie.objectfifo.pool @l3d_a4__cons0__pool(%tile_4_4) {depth = 2 : i32, fifoName = "l3d_a4"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_a4__cons1__pool(%tile_4_5) {depth = 2 : i32, fifoName = "l3d_a4"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_A5__cons__pool(%mem_tile_5_1) {contiguous, depth = 47 : i32, fifoName = "l3d_A5"} : memref<10240xui8> {
aie.route_endpoint @l3d_A5__prod__dma(%shim_noc_tile_5_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_A5"}
aie.objectfifo.pool @l3d_a5__cons0__pool(%tile_5_4) {depth = 2 : i32, fifoName = "l3d_a5"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_a5__cons1__pool(%tile_5_5) {depth = 2 : i32, fifoName = "l3d_a5"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_A6__cons__pool(%mem_tile_6_1) {contiguous, depth = 47 : i32, fifoName = "l3d_A6"} : memref<10240xui8> {
aie.route_endpoint @l3d_A6__prod__dma(%shim_noc_tile_6_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_A6"}
aie.objectfifo.pool @l3d_a6__cons0__pool(%tile_6_4) {depth = 2 : i32, fifoName = "l3d_a6"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_a6__cons1__pool(%tile_6_5) {depth = 2 : i32, fifoName = "l3d_a6"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_A7__cons__pool(%mem_tile_7_1) {contiguous, depth = 47 : i32, fifoName = "l3d_A7"} : memref<10240xui8> {
aie.route_endpoint @l3d_A7__prod__dma(%shim_noc_tile_7_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_A7"}
aie.objectfifo.pool @l3d_a7__cons0__pool(%tile_7_4) {depth = 2 : i32, fifoName = "l3d_a7"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_a7__cons1__pool(%tile_7_5) {depth = 2 : i32, fifoName = "l3d_a7"} : memref<10240xui8> {
aie.objectfifo.pool @l3d_X0__cons__pool(%mem_tile_0_1) {depth = 2 : i32, fifoName = "l3d_X0"} : memref<2176xbf16> {
aie.route_endpoint @l3d_X0__prod__dma(%shim_noc_tile_0_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_X0"}
aie.objectfifo.pool @l3d_x0__cons0__pool(%tile_0_4) {depth = 1 : i32, fifoName = "l3d_x0"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_x0__cons1__pool(%tile_0_5) {depth = 1 : i32, fifoName = "l3d_x0"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_X1__cons__pool(%mem_tile_1_1) {depth = 2 : i32, fifoName = "l3d_X1"} : memref<2176xbf16> {
aie.route_endpoint @l3d_X1__prod__dma(%shim_noc_tile_1_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_X1"}
aie.objectfifo.pool @l3d_x1__cons0__pool(%tile_1_4) {depth = 1 : i32, fifoName = "l3d_x1"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_x1__cons1__pool(%tile_1_5) {depth = 1 : i32, fifoName = "l3d_x1"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_X2__cons__pool(%mem_tile_2_1) {depth = 2 : i32, fifoName = "l3d_X2"} : memref<2176xbf16> {
aie.route_endpoint @l3d_X2__prod__dma(%shim_noc_tile_2_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_X2"}
aie.objectfifo.pool @l3d_x2__cons0__pool(%tile_2_4) {depth = 1 : i32, fifoName = "l3d_x2"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_x2__cons1__pool(%tile_2_5) {depth = 1 : i32, fifoName = "l3d_x2"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_X3__cons__pool(%mem_tile_3_1) {depth = 2 : i32, fifoName = "l3d_X3"} : memref<2176xbf16> {
aie.route_endpoint @l3d_X3__prod__dma(%shim_noc_tile_3_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_X3"}
aie.objectfifo.pool @l3d_x3__cons0__pool(%tile_3_4) {depth = 1 : i32, fifoName = "l3d_x3"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_x3__cons1__pool(%tile_3_5) {depth = 1 : i32, fifoName = "l3d_x3"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_X4__cons__pool(%mem_tile_4_1) {depth = 2 : i32, fifoName = "l3d_X4"} : memref<2176xbf16> {
aie.route_endpoint @l3d_X4__prod__dma(%shim_noc_tile_4_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_X4"}
aie.objectfifo.pool @l3d_x4__cons0__pool(%tile_4_4) {depth = 1 : i32, fifoName = "l3d_x4"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_x4__cons1__pool(%tile_4_5) {depth = 1 : i32, fifoName = "l3d_x4"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_X5__cons__pool(%mem_tile_5_1) {depth = 2 : i32, fifoName = "l3d_X5"} : memref<2176xbf16> {
aie.route_endpoint @l3d_X5__prod__dma(%shim_noc_tile_5_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_X5"}
aie.objectfifo.pool @l3d_x5__cons0__pool(%tile_5_4) {depth = 1 : i32, fifoName = "l3d_x5"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_x5__cons1__pool(%tile_5_5) {depth = 1 : i32, fifoName = "l3d_x5"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_X6__cons__pool(%mem_tile_6_1) {depth = 2 : i32, fifoName = "l3d_X6"} : memref<2176xbf16> {
aie.route_endpoint @l3d_X6__prod__dma(%shim_noc_tile_6_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_X6"}
aie.objectfifo.pool @l3d_x6__cons0__pool(%tile_6_4) {depth = 1 : i32, fifoName = "l3d_x6"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_x6__cons1__pool(%tile_6_5) {depth = 1 : i32, fifoName = "l3d_x6"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_X7__cons__pool(%mem_tile_7_1) {depth = 2 : i32, fifoName = "l3d_X7"} : memref<2176xbf16> {
aie.route_endpoint @l3d_X7__prod__dma(%shim_noc_tile_7_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_X7"}
aie.objectfifo.pool @l3d_x7__cons0__pool(%tile_7_4) {depth = 1 : i32, fifoName = "l3d_x7"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_x7__cons1__pool(%tile_7_5) {depth = 1 : i32, fifoName = "l3d_x7"} : memref<2176xbf16> {
aie.objectfifo.pool @l3d_C0__pool(%tile_0_4) {depth = 2 : i32, fifoName = "l3d_C0"} : memref<64xbf16> {
aie.route_endpoint @l3d_C0__cons__dma(%shim_noc_tile_0_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_C0"}
aie.objectfifo.pool @l3d_C1__pool(%tile_1_4) {depth = 2 : i32, fifoName = "l3d_C1"} : memref<64xbf16> {
aie.route_endpoint @l3d_C1__cons__dma(%shim_noc_tile_1_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_C1"}
aie.objectfifo.pool @l3d_C2__pool(%tile_2_4) {depth = 2 : i32, fifoName = "l3d_C2"} : memref<64xbf16> {
aie.route_endpoint @l3d_C2__cons__dma(%shim_noc_tile_2_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_C2"}
aie.objectfifo.pool @l3d_C3__pool(%tile_3_4) {depth = 2 : i32, fifoName = "l3d_C3"} : memref<64xbf16> {
aie.route_endpoint @l3d_C3__cons__dma(%shim_noc_tile_3_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_C3"}
aie.objectfifo.pool @l3d_C4__pool(%tile_4_4) {depth = 2 : i32, fifoName = "l3d_C4"} : memref<64xbf16> {
aie.route_endpoint @l3d_C4__cons__dma(%shim_noc_tile_4_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_C4"}
aie.objectfifo.pool @l3d_C5__pool(%tile_5_4) {depth = 2 : i32, fifoName = "l3d_C5"} : memref<64xbf16> {
aie.route_endpoint @l3d_C5__cons__dma(%shim_noc_tile_5_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_C5"}
aie.objectfifo.pool @l3d_C6__pool(%tile_6_4) {depth = 2 : i32, fifoName = "l3d_C6"} : memref<64xbf16> {
aie.route_endpoint @l3d_C6__cons__dma(%shim_noc_tile_6_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_C6"}
aie.objectfifo.pool @l3d_C7__pool(%tile_7_4) {depth = 2 : i32, fifoName = "l3d_C7"} : memref<64xbf16> {
aie.route_endpoint @l3d_C7__cons__dma(%shim_noc_tile_7_0) DMA {channelIndex = 0 : i32, fifoName = "l3d_C7"}
aie.objectfifo.pool @l3d_D0__pool(%tile_0_5) {depth = 2 : i32, fifoName = "l3d_D0"} : memref<64xbf16> {
aie.route_endpoint @l3d_D0__cons__dma(%shim_noc_tile_0_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_D0"}
aie.objectfifo.pool @l3d_D1__pool(%tile_1_5) {depth = 2 : i32, fifoName = "l3d_D1"} : memref<64xbf16> {
aie.route_endpoint @l3d_D1__cons__dma(%shim_noc_tile_1_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_D1"}
aie.objectfifo.pool @l3d_D2__pool(%tile_2_5) {depth = 2 : i32, fifoName = "l3d_D2"} : memref<64xbf16> {
aie.route_endpoint @l3d_D2__cons__dma(%shim_noc_tile_2_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_D2"}
aie.objectfifo.pool @l3d_D3__pool(%tile_3_5) {depth = 2 : i32, fifoName = "l3d_D3"} : memref<64xbf16> {
aie.route_endpoint @l3d_D3__cons__dma(%shim_noc_tile_3_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_D3"}
aie.objectfifo.pool @l3d_D4__pool(%tile_4_5) {depth = 2 : i32, fifoName = "l3d_D4"} : memref<64xbf16> {
aie.route_endpoint @l3d_D4__cons__dma(%shim_noc_tile_4_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_D4"}
aie.objectfifo.pool @l3d_D5__pool(%tile_5_5) {depth = 2 : i32, fifoName = "l3d_D5"} : memref<64xbf16> {
aie.route_endpoint @l3d_D5__cons__dma(%shim_noc_tile_5_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_D5"}
aie.objectfifo.pool @l3d_D6__pool(%tile_6_5) {depth = 2 : i32, fifoName = "l3d_D6"} : memref<64xbf16> {
aie.route_endpoint @l3d_D6__cons__dma(%shim_noc_tile_6_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_D6"}
aie.objectfifo.pool @l3d_D7__pool(%tile_7_5) {depth = 2 : i32, fifoName = "l3d_D7"} : memref<64xbf16> {
aie.route_endpoint @l3d_D7__cons__dma(%shim_noc_tile_7_0) DMA {channelIndex = 1 : i32, fifoName = "l3d_D7"}
aie.objectfifo.pool @l3d_cmd0__pool(%tile_0_4) {depth = 2 : i32, fifoName = "l3d_cmd0"} : memref<16xi32> {
aie.objectfifo.pool @l3d_res0__pool(%tile_0_3) {depth = 2 : i32, fifoName = "l3d_res0"} : memref<128xf32> {
aie.objectfifo.pool @l3d_cmd1__pool(%tile_1_4) {depth = 2 : i32, fifoName = "l3d_cmd1"} : memref<16xi32> {
aie.objectfifo.pool @l3d_res1__pool(%tile_1_3) {depth = 2 : i32, fifoName = "l3d_res1"} : memref<128xf32> {
aie.objectfifo.pool @l3d_cmd2__pool(%tile_2_4) {depth = 2 : i32, fifoName = "l3d_cmd2"} : memref<16xi32> {
aie.objectfifo.pool @l3d_res2__pool(%tile_2_3) {depth = 2 : i32, fifoName = "l3d_res2"} : memref<128xf32> {
aie.objectfifo.pool @l3d_cmd3__pool(%tile_3_4) {depth = 2 : i32, fifoName = "l3d_cmd3"} : memref<16xi32> {
aie.objectfifo.pool @l3d_res3__pool(%tile_3_3) {depth = 2 : i32, fifoName = "l3d_res3"} : memref<128xf32> {
aie.objectfifo.pool @l3d_cmd4__pool(%tile_4_4) {depth = 2 : i32, fifoName = "l3d_cmd4"} : memref<16xi32> {
aie.objectfifo.pool @l3d_res4__pool(%tile_4_3) {depth = 2 : i32, fifoName = "l3d_res4"} : memref<128xf32> {
aie.objectfifo.pool @l3d_cmd5__pool(%tile_5_4) {depth = 2 : i32, fifoName = "l3d_cmd5"} : memref<16xi32> {
aie.objectfifo.pool @l3d_res5__pool(%tile_5_3) {depth = 2 : i32, fifoName = "l3d_res5"} : memref<128xf32> {
aie.objectfifo.pool @l3d_cmd6__pool(%tile_6_4) {depth = 2 : i32, fifoName = "l3d_cmd6"} : memref<16xi32> {
aie.objectfifo.pool @l3d_res6__pool(%tile_6_3) {depth = 2 : i32, fifoName = "l3d_res6"} : memref<128xf32> {
aie.objectfifo.pool @l3d_cmd7__pool(%tile_7_4) {depth = 2 : i32, fifoName = "l3d_cmd7"} : memref<16xi32> {
aie.objectfifo.pool @l3d_res7__pool(%tile_7_3) {depth = 2 : i32, fifoName = "l3d_res7"} : memref<128xf32> {
