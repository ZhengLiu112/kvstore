"""gRPC transport. This is the only networking layer — it converts between the
plain Version dataclass and its protobuf form and forwards to a node stub. An
RPC failure becomes NodeUnavailable, which is exactly the signal the coordinator
uses to fall back to other replicas.

Generate the stubs first:
    make proto
"""

import grpc

from kvstore.node import NodeUnavailable, Transport
from kvstore.proto import kv_pb2, kv_pb2_grpc
from kvstore.storage import Version


def to_proto(version):
    return kv_pb2.Version(
        value=version.value,
        clock=kv_pb2.Clock(entries=version.clock),
        tombstone=version.tombstone,
    )


def from_proto(proto):
    return Version(value=proto.value, clock=dict(proto.clock.entries),
                   tombstone=proto.tombstone)


class GrpcTransport(Transport):
    def __init__(self, addresses):
        self._stubs = {
            node_id: kv_pb2_grpc.KVNodeStub(grpc.insecure_channel(addr))
            for node_id, addr in addresses.items()
        }

    def put(self, node_id, key, version):
        request = kv_pb2.PutRequest(key=key, version=to_proto(version))
        try:
            self._stubs[node_id].Put(request)
        except grpc.RpcError:
            raise NodeUnavailable(node_id)

    def get(self, node_id, key):
        try:
            reply = self._stubs[node_id].Get(kv_pb2.GetRequest(key=key))
        except grpc.RpcError:
            raise NodeUnavailable(node_id)
        return [from_proto(v) for v in reply.versions]
