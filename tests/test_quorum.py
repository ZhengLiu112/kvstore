import pytest

from kvstore.cluster import Cluster
from kvstore.coordinator import QuorumError


def test_put_then_get():
    cl = Cluster(["n0", "n1", "n2"], n=2, r=1, w=2)
    cl.put("user:1", "alice")
    values, _ = cl.get("user:1")
    assert values == ["alice"]


def test_update_carries_context_and_overwrites():
    cl = Cluster(["n0", "n1", "n2"], n=2, r=1, w=2)
    ctx = cl.put("user:1", "alice")
    cl.put("user:1", "alice2", context=ctx)
    values, _ = cl.get("user:1")
    assert values == ["alice2"]


def test_delete_tombstones_the_key():
    cl = Cluster(["n0", "n1", "n2"], n=2, r=1, w=2)
    ctx = cl.put("user:1", "alice")
    cl.delete("user:1", context=ctx)
    values, _ = cl.get("user:1")
    assert values == []


def test_read_still_serves_with_one_replica_down():
    cl = Cluster(["n0", "n1", "n2"], n=2, r=1, w=2)
    cl.put("k", "v")
    for node_id in cl.ring.preference_list("k", 2):
        cl.kill(node_id)
        values, _ = cl.get("k")
        assert values == ["v"]      # R=1, surviving replica answers
        cl.revive(node_id)


def test_write_fails_when_quorum_unreachable():
    cl = Cluster(["n0", "n1", "n2"], n=2, r=1, w=2)
    for node_id in cl.ring.preference_list("k", 2):
        cl.kill(node_id)            # both replicas down -> W=2 impossible
    with pytest.raises(QuorumError):
        cl.put("k", "v")
