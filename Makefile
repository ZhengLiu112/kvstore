.PHONY: proto test bench cluster chaos

# Generate gRPC stubs from the .proto. Run once before using the gRPC path.
proto:
	python -m grpc_tools.protoc -I. \
		--python_out=. --grpc_python_out=. kvstore/proto/kv.proto

test:
	pytest -q

cluster:
	python -m scripts.run_cluster

bench:
	python -m scripts.benchmark --ops 20000

chaos:
	python -m scripts.chaos --ops 10000
