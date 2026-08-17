"""Vector clocks. A clock is a plain dict mapping node id to a counter, which
keeps it trivial to serialize (protobuf map<string, int64>) and compare."""


def increment(clock, node):
    updated = dict(clock)
    updated[node] = updated.get(node, 0) + 1
    return updated


def merge(a, b):
    out = dict(a)
    for node, counter in b.items():
        if counter > out.get(node, 0):
            out[node] = counter
    return out


def descends(a, b):
    """True if a is a causal descendant of b: a has seen everything b has."""
    return all(a.get(node, 0) >= counter for node, counter in b.items())


def concurrent(a, b):
    return not descends(a, b) and not descends(b, a)
