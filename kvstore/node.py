"""A storage node and the transport the coordinator uses to reach nodes.

The node knows nothing about the ring, quorums, or other nodes — it just holds
one shard of versioned data. The transport is the only thing that changes
between the in-process cluster (used by the tests and benchmark) and the gRPC
deployment.
"""

import threading

from kvstore.storage import Storage, Version


class Node:
    def __init__(self, node_id):
        self.node_id = node_id
        self.storage = Storage()
        self._lock = threading.Lock()  # gRPC serves puts/gets from a thread pool

    def put(self, key, version):
        with self._lock:
            self.storage.put(key, version)

    def get(self, key):
        with self._lock:
            return list(self.storage.get(key))


class NodeUnavailable(Exception):
    """Raised by a transport when a target node can't be reached."""


class Transport:
    def put(self, node_id, key, version):
        raise NotImplementedError

    def get(self, node_id, key):
        raise NotImplementedError


class InProcessTransport(Transport):
    """Calls node objects directly. `down` models unreachable nodes for the
    chaos tests without spawning real processes."""

    def __init__(self, nodes):
        self.nodes = nodes
        self.down = set()

    def put(self, node_id, key, version):
        if node_id in self.down:
            raise NodeUnavailable(node_id)
        self.nodes[node_id].put(key, version)

    def get(self, node_id, key):
        if node_id in self.down:
            raise NodeUnavailable(node_id)
        return self.nodes[node_id].get(key)
