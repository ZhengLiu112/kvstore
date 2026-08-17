"""Measure throughput and tail latency.

    python -m scripts.benchmark --ops 20000            # gRPC, needs a running cluster
    python -m scripts.benchmark --transport inproc     # no cluster, logic only

The gRPC run reports the numbers to put on a resume; the in-process run is a
quick check of the store logic with no network in the way.
"""

import argparse
import time

from kvstore.coordinator import Coordinator
from kvstore.hashring import HashRing
from kvstore.topology import default_topology


def build_client(transport_kind, node_ids, addresses, n, r, w):
    if transport_kind == "grpc":
        from kvstore.grpc_transport import GrpcTransport
        transport = GrpcTransport(addresses)
        ring = HashRing(node_ids)
        return Coordinator(ring, transport, n=n, r=r, w=w)

    from kvstore.cluster import Cluster
    return Cluster(node_ids, n=n, r=r, w=w)


def percentile(samples, q):
    samples.sort()
    return samples[int(q * (len(samples) - 1))]


def measure(op, count):
    latencies = []
    start = time.perf_counter()
    for i in range(count):
        t0 = time.perf_counter()
        op(i)
        latencies.append((time.perf_counter() - t0) * 1000)
    elapsed = time.perf_counter() - start
    return count / elapsed, percentile(latencies, 0.50), percentile(latencies, 0.99)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport", choices=["grpc", "inproc"], default="grpc")
    parser.add_argument("--ops", type=int, default=20000)
    parser.add_argument("--nodes", type=int, default=3)
    parser.add_argument("--n", type=int, default=2)
    parser.add_argument("--r", type=int, default=1)
    parser.add_argument("--w", type=int, default=2)
    args = parser.parse_args()

    node_ids, addresses = default_topology(args.nodes)
    client = build_client(args.transport, node_ids, addresses, args.n, args.r, args.w)

    keys = [f"key{i}" for i in range(args.ops)]
    for k in keys[:1000]:  # warm up
        client.put(k, "warm")

    w_tps, w_p50, w_p99 = measure(lambda i: client.put(keys[i], f"v{i}"), args.ops)
    r_tps, r_p50, r_p99 = measure(lambda i: client.get(keys[i]), args.ops)

    print(f"transport={args.transport}  N={args.n} R={args.r} W={args.w}  ops={args.ops}")
    print(f"writes  {w_tps:>10,.0f}/s   p50 {w_p50:6.3f} ms   p99 {w_p99:6.3f} ms")
    print(f"reads   {r_tps:>10,.0f}/s   p50 {r_p50:6.3f} ms   p99 {r_p99:6.3f} ms")


if __name__ == "__main__":
    main()
