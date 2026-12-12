"""The overlay replay's setup parsing: what an overlay dispatch has to re-emit."""

from xdna_pti import adapter

DESIGN = """
    aie.runtime_sequence(%arg0: memref<64xi32>) {
      %c0 = arith.constant 0 : i32
      %ctrl = arith.constant 200704 : i32
      %word = arith.constant 218430994 : i32
      aiex.npu.write32(%ctrl, %word) {column = 0 : i32, row = 0 : i32}
      aiex.npu.write32(%ctrl, %word) {column = 3 : i32, row = 4 : i32}
      %0 = aiex.dma_configure_task_for @in0 {
        aie.dma_bd(%arg0 : memref<64xi32> offset = 0 len = 64 sizes = [1, 1, 1, 64] strides = [0, 0, 0, 1])
        aie.end
      }
      aiex.dma_start_task(%0)
    }
"""


def test_shim_counter_writes_are_head_writes():
    """A shim counter's control write (tile row 0) is replayed like a core tile's."""
    setup = adapter.parse_setup(DESIGN)
    assert setup is not None
    rows = [write[2] for write in setup.head if write[0] == "write"]
    assert rows == [0, 4], rows          # (the shim tile's write must not be dropped)
    columns = [write[1] for write in setup.head if write[0] == "write"]
    assert columns == [0, 3]


def test_no_setup_without_a_sequence():
    assert adapter.parse_setup("module { }") is None
