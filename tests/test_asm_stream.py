from xdna_prof import asm

ASM = """
\t.section\t.text.foo_1,"ax",@progbits
foo_1:                                  // @foo_1
// %bb.0:                               // %entry
\tnopa\t;\t\tmov\tr0, #1
.LBB1_1:                                // %for.body
                                        // =>This Inner Loop Header: Depth=1
\tvlda\t x3, [p1], #64;\tnopb\t;\tnopxm
\tnopa\t;\t\tvst\t x3, [p2], #64
.LBB1_2:                                // %exit
\tnopa\t;\t\tret\tlr
\t.section\t.text.bar_2,"ax",@progbits
bar_2:                                  // @bar_2
\tnopa\t;\t\tnopb\t;\tnopxm\t;\tnopv
"""


def test_stream_order_and_labels():
    st = asm.bundle_stream(ASM)
    names = [f["name"] for f in st["functions"]]
    assert names == ["foo_1", "bar_2"]
    foo = st["functions"][0]
    # the function's own label line is not an instruction bundle
    assert len(foo["bundles"]) == 4
    assert foo["bundles"][0]["slots"]["mv"] == 1
    assert foo["bundles"][1]["slots"]["lda"] == 1
    assert asm.bundle_stream(ASM)["loops"] == [
        {"function": "foo_1", "label": ".LBB1_1", "start": 1, "end": 3, "bundles": 2}]


def test_stream_slot_lanes_and_cfg():
    st = asm.bundle_stream(ASM)
    mod = __import__("xdna_pti.viz", fromlist=["bundle_stream"])
    v = mod.bundle_stream(st, {"loops": [{"function": "foo_1", "ii": 2, "effective_iters": 5}]})
    pl = v["payload"]
    foo = pl["functions"][0]
    # slots become a 7-wide array in slot_order, and the lanes index into it
    assert len(foo["bundles"][1]["slots"]) == len(pl["slot_order"])
    lda = pl["slot_order"].index("lda")
    assert foo["slot_lanes"]["lda"] == [
        b["index"] for b in foo["bundles"] if b["slots"][lda]]
    nodes = {n["id"]: n for n in pl["cfg"]["nodes"]}
    assert foo["name"] in nodes or any(k.startswith("foo_1") for k in nodes)
    kinds = {e["kind"] for e in pl["cfg"]["edges"]}
    assert kinds <= {"next", "loop"}


def test_stream_index_is_continuous():
    st = asm.bundle_stream(ASM)
    mod = __import__("xdna_pti.viz", fromlist=["bundle_stream"])
    v = mod.bundle_stream(st, {"loops": [{"function": "foo_1", "ii": 2, "effective_iters": 5}]})
    fns = v["payload"]["functions"]
    assert fns[0]["start"] == 0 and fns[1]["start"] == fns[0]["count"]
    assert fns[0]["ii"] == 2 and fns[0]["iters"] == 5
    assert fns[0]["bundles"][-1]["index"] == fns[0]["count"] - 1
