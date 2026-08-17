"""Start one node's gRPC server and block.

    python -m scripts.run_node n0 50051
"""

import sys
import time

from kvstore.grpc_server import serve


def main():
    node_id = sys.argv[1]
    port = int(sys.argv[2])
    server = serve(node_id, port)
    print(f"node {node_id} listening on :{port}")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.stop(0)


if __name__ == "__main__":
    main()
