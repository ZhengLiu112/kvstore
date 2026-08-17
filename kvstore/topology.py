"""Default 3-node topology shared by the scripts."""

BASE_PORT = 50051


def default_topology(count=3):
    node_ids = [f"n{i}" for i in range(count)]
    addresses = {f"n{i}": f"localhost:{BASE_PORT + i}" for i in range(count)}
    return node_ids, addresses
