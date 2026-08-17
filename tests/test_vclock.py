from kvstore import vclock


def test_increment_advances_own_entry():
    a = vclock.increment({}, "n1")
    b = vclock.increment(a, "n1")
    assert a == {"n1": 1}
    assert b == {"n1": 2}


def test_descends_is_causal_order():
    a = vclock.increment({}, "n1")
    b = vclock.increment(a, "n1")
    assert vclock.descends(b, a)
    assert not vclock.descends(a, b)


def test_concurrent_when_neither_dominates():
    base = vclock.increment({}, "n1")
    x = vclock.increment(base, "n2")
    y = vclock.increment(base, "n3")
    assert vclock.concurrent(x, y)


def test_merge_takes_pointwise_max():
    x = {"n1": 2, "n2": 1}
    y = {"n1": 1, "n2": 5, "n3": 1}
    assert vclock.merge(x, y) == {"n1": 2, "n2": 5, "n3": 1}
