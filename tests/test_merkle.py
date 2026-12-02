import hashlib

from openvote.merkle import leaf_hash, merkle_root, node_hash


def test_empty_tree_is_hash_of_empty_string():
    assert merkle_root([]) == hashlib.sha256(b"").digest()


def test_single_leaf_uses_leaf_prefix():
    assert merkle_root([b"a"]) == hashlib.sha256(b"\x00a").digest()


def test_three_leaves_follow_rfc6962_split():
    a, b, c = leaf_hash(b"a"), leaf_hash(b"b"), leaf_hash(b"c")
    assert merkle_root([b"a", b"b", b"c"]) == node_hash(node_hash(a, b), c)


def test_five_leaves_split_at_four():
    h = [leaf_hash(x) for x in (b"1", b"2", b"3", b"4", b"5")]
    left = node_hash(node_hash(h[0], h[1]), node_hash(h[2], h[3]))
    assert merkle_root([b"1", b"2", b"3", b"4", b"5"]) == node_hash(left, h[4])


def test_order_and_content_change_the_root():
    base = merkle_root([b"a", b"b", b"c"])
    assert merkle_root([b"b", b"a", b"c"]) != base
    assert merkle_root([b"a", b"b", b"x"]) != base
    assert merkle_root([b"a", b"b"]) != base


def test_leaf_and_node_cannot_be_confused():
    a, b = leaf_hash(b"a"), leaf_hash(b"b")
    assert merkle_root([a + b]) != merkle_root([b"a", b"b"])
