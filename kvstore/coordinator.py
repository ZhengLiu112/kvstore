"""Coordinator: routes client requests to the right replicas and enforces the
quorum. With W + R > N a read set and a write set always overlap, so a read
sees the latest acknowledged write.

Defaults match a 3-node cluster with replication factor 2: N=2, W=2, R=1. A
write must reach both replicas; a read needs one. That survives a single node
failure with no data loss on reads — the surviving replica still holds every
acknowledged write.
"""

from kvstore import vclock
from kvstore.node import NodeUnavailable
from kvstore.storage import Version, reconcile


class QuorumError(Exception):
    pass


class Coordinator:
    def __init__(self, ring, transport, node_id="coordinator", n=2, r=1, w=2):
        self.ring = ring
        self.transport = transport
        self.node_id = node_id
        self.n = n
        self.r = r
        self.w = w
        self._counter = 0

    def _stamp(self, context):
        # The coordinator's own counter is monotonic, so a write always
        # descends its previous ones even when the client didn't read first.
        context = dict(context or {})
        self._counter = max(self._counter, context.get(self.node_id, 0)) + 1
        context[self.node_id] = self._counter
        return context

    def put(self, key, value, context=None):
        clock = self._stamp(context)
        version = Version(value=value, clock=clock)
        acks = self._replicate(key, version)
        if acks < self.w:
            raise QuorumError(f"put {key}: {acks} acks < W={self.w}")
        return clock

    def delete(self, key, context=None):
        clock = self._stamp(context)
        version = Version(value="", clock=clock, tombstone=True)
        acks = self._replicate(key, version)
        if acks < self.w:
            raise QuorumError(f"delete {key}: {acks} acks < W={self.w}")
        return clock

    def get(self, key):
        replicas = self.ring.preference_list(key, self.n)
        replies = []
        for node_id in replicas:
            try:
                replies.append((node_id, self.transport.get(node_id, key)))
            except NodeUnavailable:
                continue
        if len(replies) < self.r:
            raise QuorumError(f"get {key}: {len(replies)} replies < R={self.r}")

        versions = reconcile([v for _, vs in replies for v in vs])
        self._read_repair(key, replicas, replies, versions)

        context = {}
        for v in versions:
            context = vclock.merge(context, v.clock)
        values = [v.value for v in versions if not v.tombstone]
        return values, context

    def _replicate(self, key, version):
        acks = 0
        for node_id in self.ring.preference_list(key, self.n):
            try:
                self.transport.put(node_id, key, version)
                acks += 1
            except NodeUnavailable:
                continue
        return acks

    def _read_repair(self, key, replicas, replies, latest):
        # Push the reconciled versions to any replica that returned something
        # older, and to replicas that answered with nothing.
        answered = {node_id: vs for node_id, vs in replies}
        for node_id in replicas:
            current = answered.get(node_id)
            if current is None or reconcile(current + latest) != current:
                for v in latest:
                    try:
                        self.transport.put(node_id, key, v)
                    except NodeUnavailable:
                        continue
