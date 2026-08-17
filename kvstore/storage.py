"""Per-node local storage.

A key maps to a list of versions. Normally that list has one entry; concurrent
writes that neither dominates leave both as siblings, exactly like Dynamo. A
delete is a tombstone version so it replicates and reconciles like any write.
"""

from dataclasses import dataclass, field

from kvstore import vclock


@dataclass
class Version:
    value: str
    clock: dict = field(default_factory=dict)
    tombstone: bool = False


def reconcile(versions):
    """Collapse a set of versions down to the causally-maximal ones."""
    kept = []
    for v in versions:
        if any(vclock.descends(k.clock, v.clock) and k.clock != v.clock for k in kept):
            continue
        kept = [k for k in kept if not vclock.descends(v.clock, k.clock) or k.clock == v.clock]
        if not any(k.clock == v.clock for k in kept):
            kept.append(v)
    return kept


class Storage:
    def __init__(self):
        self._data = {}

    def get(self, key):
        return self._data.get(key, [])

    def put(self, key, version):
        merged = reconcile(self._data.get(key, []) + [version])
        self._data[key] = merged

    def drop(self, key):
        self._data.pop(key, None)

    def keys(self):
        return list(self._data.keys())
