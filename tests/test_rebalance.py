from kvstore.cluster import Cluster


def test_data_survives_node_join():
    cl = Cluster(["n0", "n1", "n2"], n=2, r=1, w=2)
    for i in range(1000):
        cl.put(f"k{i}", f"v{i}")
    cl.add_node("n3")
    for i in range(1000):
        values, _ = cl.get(f"k{i}")
        assert f"v{i}" in values


def test_data_survives_node_removal():
    cl = Cluster(["n0", "n1", "n2", "n3"], n=2, r=1, w=2)
    for i in range(1000):
        cl.put(f"k{i}", f"v{i}")
    cl.remove_node("n1")
    for i in range(1000):
        values, _ = cl.get(f"k{i}")
        assert f"v{i}" in values


def test_keys_land_on_current_preference_list_after_join():
    cl = Cluster(["n0", "n1", "n2"], n=2, r=1, w=2)
    for i in range(500):
        cl.put(f"k{i}", f"v{i}")
    cl.add_node("n3")
    for i in range(500):
        key = f"k{i}"
        holders = {nid for nid, node in cl.nodes.items() if node.storage.get(key)}
        assert holders == set(cl.ring.preference_list(key, 2))
