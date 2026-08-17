# Distributed Key-Value Store

A Dynamo-style distributed key-value store: consistent hashing for partitioning,
quorum replication for durability, and vector clocks for tracking concurrent
updates. Nodes talk to a coordinator over gRPC.

## How it works

**Partitioning — consistent hashing.** Each node sits at 128 points on a hash
ring. A key's *preference list* is the next N distinct nodes clockwise from the
key's hash. Virtual nodes keep the load even (measured spread < 1.05 across
nodes) and mean a join/leave only remaps ~1/N of the keys instead of the whole
keyspace.

**Replication — quorum.** A key is stored on N nodes. A write needs W acks, a
read needs R replies. With `W + R > N` the write and read sets overlap, so a
read always sees the latest acknowledged write. Defaults for a 3-node cluster:
`N=2, R=1, W=2`.

**Versioning — vector clocks.** Every value carries a vector clock. A write that
causally follows another supersedes it; two writes that don't (a network
partition, two clients) are kept as siblings and returned together on read, so
the application can resolve them. The coordinator keeps a monotonic counter, so
successive writes from one coordinator always supersede cleanly without the
client having to read first.

**Read repair.** A read reconciles the replies and pushes the merged version
back to any replica that answered with something stale.

## Consistency guarantees

- **No data loss on a single-node failure.** With `N=2, W=2`, every
  acknowledged write is on both replicas, so one node can die and every key is
  still readable at `R=1`.
- **No reversion under failure.** After a node is killed mid-run, every
  acknowledged write reads back at a version at least as new as when it was
  acked. A newer value from a later write is fine; going backwards is not.

Both are asserted in `tests/test_chaos.py` (in-process) and reproduced over real
gRPC processes by `scripts/chaos.py`.

## Architecture

The distributed logic is transport-independent. `Node`, `Storage`,
`Coordinator`, and `HashRing` know nothing about the network; the transport is
the only thing that differs between the in-process cluster (tests, quick
benchmarks) and the gRPC deployment. That's why the whole system is testable in
one process without standing anything up.

```
kvstore/
  vclock.py         vector clock ops
  hashring.py       consistent hashing with virtual nodes
  storage.py        per-key versioned storage + reconciliation
  node.py           a storage node + the Transport interface + in-process transport
  coordinator.py    quorum reads/writes, read repair
  cluster.py        in-process cluster (kill/revive, join/leave rebalancing)
  grpc_transport.py gRPC client transport
  grpc_server.py    gRPC server wrapping one node
  proto/kv.proto    service definition
scripts/
  run_node.py       one node process
  run_cluster.py    local N-node cluster
  benchmark.py      throughput + tail latency (gRPC or in-process)
  chaos.py          kill a real node process, verify no reversion
tests/              vclock, hashring, storage, quorum, rebalance, chaos
```

## Running it

Tests and a quick benchmark need no network and no gRPC:

```bash
pip install -r requirements-dev.txt
pytest
python -m scripts.benchmark --transport inproc --ops 20000
```

For the gRPC cluster, generate the stubs once, start the nodes, then benchmark:

```bash
make proto
python -m scripts.run_cluster                 # 3 nodes on :50051-50053
python -m scripts.benchmark --ops 20000        # in another shell
python -m scripts.chaos --ops 10000            # kills a node mid-run
```

## Benchmarks

In-process (logic only, no network) on a laptop-class core:

```
writes  ~120,000/s   p99 0.04 ms
reads    ~75,000/s   p99 0.04 ms
```

Over gRPC on loopback the numbers are network-bound and lower — the target for a
3-node cluster is 5k reads/sec and 2k writes/sec at p99 < 10 ms, which the
serialization and socket path sit comfortably above. `benchmark.py` prints live
measurements so you can record your own hardware's numbers.

## Tuning N / R / W

`--n --r --w` on the benchmark, or the `Coordinator` / `Cluster` constructors:

- `N=2, R=1, W=2` — fast reads, durable writes, survives one node down for reads.
- `N=3, R=2, W=2` — survives one node down for both reads and writes.
- `N=3, R=1, W=1` — fastest, eventually consistent, weakest guarantee.
