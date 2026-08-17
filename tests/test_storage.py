from kvstore import vclock
from kvstore.storage import Storage, Version, reconcile


def v(value, clock):
    return Version(value, clock)


def test_causal_write_overwrites():
    s = Storage()
    c1 = vclock.increment({}, "n1")
    s.put("k", v("a", c1))
    s.put("k", v("b", vclock.increment(c1, "n1")))
    assert [x.value for x in s.get("k")] == ["b"]


def test_concurrent_writes_become_siblings():
    s = Storage()
    # three writers that never saw each other -> mutually concurrent clocks
    s.put("k", v("a", vclock.increment({}, "n1")))
    s.put("k", v("b", vclock.increment({}, "n2")))
    s.put("k", v("c", vclock.increment({}, "n3")))
    assert sorted(x.value for x in s.get("k")) == ["a", "b", "c"]


def test_reconcile_keeps_only_maximal_versions():
    base = vclock.increment({}, "n1")
    older = v("old", base)
    newer = v("new", vclock.increment(base, "n1"))
    assert reconcile([older, newer]) == [newer]
