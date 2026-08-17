import random

from kvstore import vclock
from kvstore.cluster import Cluster


def test_no_data_loss_on_single_node_failure():
    cl = Cluster(["n0", "n1", "n2"], n=2, r=1, w=2)
    written = {}
    for i in range(5000):
        cl.put(f"key{i}", f"val{i}")
        written[f"key{i}"] = f"val{i}"
    cl.kill("n1")
    for key, value in written.items():
        values, _ = cl.get(key)
        assert value in values


def test_no_reversion_under_random_failure():
    rng = random.Random(7)
    cl = Cluster(["n0", "n1", "n2"], n=2, r=1, w=2)
    acked = {}
    fail_at = rng.randint(2000, 8000)
    for i in range(10000):
        if i == fail_at:
            cl.kill(rng.choice(["n0", "n1", "n2"]))
        key = f"k{rng.randint(0, 2000)}"
        if rng.random() < 0.5:
            try:
                acked[key] = cl.put(key, f"v{i}")
            except Exception:
                pass
        else:
            cl.get(key)
    for key, clock in acked.items():
        _, ctx = cl.get(key)
        assert vclock.descends(ctx, clock)
