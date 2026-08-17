"""Launch a local cluster of node processes.

    python -m scripts.run_cluster           # 3 nodes on :50051-50053

Leave it running and point benchmark.py or your own client at the same ports.
"""

import subprocess
import sys
import time

from kvstore.topology import default_topology


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    node_ids, addresses = default_topology(count)

    procs = []
    for node_id in node_ids:
        port = addresses[node_id].split(":")[1]
        procs.append(subprocess.Popen(
            [sys.executable, "-m", "scripts.run_node", node_id, port]))

    print(f"cluster up: {addresses}")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    main()
