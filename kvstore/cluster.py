"""In-process cluster: real nodes, ring, coordinator, and transport wired up in
one process. The tests and the in-process benchmark run against this; the gRPC
deployment reuses the same Node and Coordinator behind a network transport."""

from kvstore.coordinator import Coordinator
from kvstore.hashring import HashRing
from kvstore.node import InProcessTransport, Node
from kvstore.storage import reconcile


class Cluster:
    def __init__(self, node_ids, n=2, r=1, w=2, vnodes=128):
        self.nodes = {nid: Node(nid) for nid in node_ids}
        self.ring = HashRing(node_ids, vnodes=vnodes)
        self.transport = InProcessTransport(self.nodes)
        self.coordinator = Coordinator(self.ring, self.transport, n=n, r=r, w=w)

    def put(self, key, value, context=None):
        return self.coordinator.put(key, value, context)

    def get(self, key):
        return self.coordinator.get(key)

    def delete(self, key, context=None):
        return self.coordinator.delete(key, context)

    def kill(self, node_id):
        self.transport.down.add(node_id)

    def revive(self, node_id):
        self.transport.down.discard(node_id)

    def add_node(self, node_id):
        self.nodes[node_id] = Node(node_id)
        self.ring.add(node_id)
        self._rebalance()

    def remove_node(self, node_id):
        self.ring.remove(node_id)
        self._rebalance()
        del self.nodes[node_id]

    def _rebalance(self):
        """Move every key onto its current preference list after a membership
        change, and drop it from nodes that are no longer responsible."""
        keys = set()
        for node in self.nodes.values():
            keys.update(node.storage.keys())

        for key in keys:
            replicas = set(self.ring.preference_list(key, self.coordinator.n))
            versions = []
            for node in self.nodes.values():
                versions += node.storage.get(key)
            versions = reconcile(versions)

            for node_id, node in self.nodes.items():
                if node_id in replicas:
                    for v in versions:
                        node.put(key, v)
                else:
                    node.storage.drop(key)
