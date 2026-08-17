"""Consistent hashing with virtual nodes.

Each physical node is placed at `vnodes` points on the ring so load stays even
and a join/leave only reshuffles keys near the affected points instead of the
whole keyspace. A key's preference list is the next N distinct physical nodes
clockwise from the key's hash.
"""

import bisect
import hashlib


def _hash(key):
    return int.from_bytes(hashlib.md5(key.encode()).digest()[:8], "big")


class HashRing:
    def __init__(self, nodes=(), vnodes=128):
        self.vnodes = vnodes
        self._ring = {}       # point hash -> physical node
        self._points = []     # sorted point hashes
        for node in nodes:
            self.add(node)

    def add(self, node):
        for i in range(self.vnodes):
            point = _hash(f"{node}#{i}")
            self._ring[point] = node
            bisect.insort(self._points, point)

    def remove(self, node):
        for i in range(self.vnodes):
            point = _hash(f"{node}#{i}")
            del self._ring[point]
            self._points.pop(bisect.bisect_left(self._points, point))

    def preference_list(self, key, n):
        """The N distinct nodes responsible for `key`, in priority order."""
        if not self._points:
            return []
        start = bisect.bisect(self._points, _hash(key))
        chosen = []
        for i in range(len(self._points)):
            node = self._ring[self._points[(start + i) % len(self._points)]]
            if node not in chosen:
                chosen.append(node)
                if len(chosen) == n:
                    break
        return chosen

    @property
    def nodes(self):
        return set(self._ring.values())
