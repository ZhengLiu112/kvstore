import collections

from kvstore.hashring import HashRing


def test_preference_list_returns_distinct_nodes():
    ring = HashRing(["a", "b", "c"], vnodes=64)
    pref = ring.preference_list("some-key", 2)
    assert len(pref) == 2
    assert len(set(pref)) == 2


def test_load_is_roughly_balanced():
    ring = HashRing([f"n{i}" for i in range(4)], vnodes=256)
    counts = collections.Counter(ring.preference_list(f"k{i}", 1)[0]
                                 for i in range(20000))
    assert max(counts.values()) / min(counts.values()) < 1.3


def test_join_only_remaps_a_fraction_of_keys():
    ring = HashRing([f"n{i}" for i in range(3)], vnodes=256)
    before = {i: ring.preference_list(f"k{i}", 1)[0] for i in range(20000)}
    ring.add("n3")
    moved = sum(1 for i in range(20000)
                if ring.preference_list(f"k{i}", 1)[0] != before[i])
    assert 0.15 < moved / 20000 < 0.35


def test_removed_node_disappears():
    ring = HashRing(["a", "b", "c"], vnodes=32)
    ring.remove("b")
    assert ring.nodes == {"a", "c"}
    assert "b" not in ring.preference_list("anything", 3)
