"""Chaos test over real gRPC processes: write a batch, kill a random node
mid-run, keep going, then verify no acknowledged write ever reads back stale.

    python -m scripts.chaos --ops 10000

Consistency here means no reversion: after the failure, every acknowledged
write is still readable at a version at least as new as when it was acked. A
newer value from a later write is fine; going backwards or losing data is not.
"""

import argparse
import random
import subprocess
import sys
import time

from kvstore import vclock
from kvstore.coordinator import Coordinator, QuorumError
from kvstore.grpc_transport import GrpcTransport
from kvstore.hashring import HashRing
from kvstore.topology import default_topology


def start_nodes(node_ids, addresses):
    procs = {}
    for node_id in node_ids:
        port = addresses[node_id].split(":")[1]
        procs[node_id] = subprocess.Popen(
            [sys.executable, "-m", "scripts.run_node", node_id, port],
            stdout=subprocess.DEVNULL)
    time.sleep(1.5)  # let the servers bind
    return procs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ops", type=int, default=10000)
    parser.add_argument("--keys", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    node_ids, addresses = default_topology(3)
    procs = start_nodes(node_ids, addresses)

    client = Coordinator(HashRing(node_ids), GrpcTransport(addresses), n=2, r=1, w=2)
    rng = random.Random(args.seed)
    acked = {}
    fail_at = rng.randint(args.ops // 4, 3 * args.ops // 4)
    killed = None

    try:
        for i in range(args.ops):
            if i == fail_at:
                killed = rng.choice(node_ids)
                procs[killed].kill()
                print(f"[chaos] killed {killed} at op {i}")

            key = f"k{rng.randint(0, args.keys)}"
            if rng.random() < 0.5:
                try:
                    acked[key] = client.put(key, f"v{i}")
                except QuorumError:
                    pass
            else:
                client.get(key)

        reversions = 0
        for key, clock in acked.items():
            _, ctx = client.get(key)
            if not vclock.descends(ctx, clock):
                reversions += 1

        print(f"[chaos] ops={args.ops} killed={killed} "
              f"acked_writes={len(acked)} reversions={reversions}")
        print("PASS" if reversions == 0 else "FAIL")
        return 0 if reversions == 0 else 1
    finally:
        for p in procs.values():
            p.terminate()


if __name__ == "__main__":
    sys.exit(main())
