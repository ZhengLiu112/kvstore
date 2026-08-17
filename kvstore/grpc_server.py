"""gRPC server for one node. Thin: it just unwraps the request, calls the same
Node the in-process cluster uses, and wraps the reply."""

from concurrent import futures

import grpc

from kvstore.grpc_transport import from_proto, to_proto
from kvstore.node import Node
from kvstore.proto import kv_pb2, kv_pb2_grpc


class KVNodeServicer(kv_pb2_grpc.KVNodeServicer):
    def __init__(self, node):
        self.node = node

    def Put(self, request, context):
        self.node.put(request.key, from_proto(request.version))
        return kv_pb2.PutReply()

    def Get(self, request, context):
        versions = self.node.get(request.key)
        return kv_pb2.GetReply(versions=[to_proto(v) for v in versions])


def serve(node_id, port, workers=16):
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=workers))
    kv_pb2_grpc.add_KVNodeServicer_to_server(KVNodeServicer(Node(node_id)), server)
    server.add_insecure_port(f"[::]:{port}")
    server.start()
    return server
