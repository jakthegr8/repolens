"""RepoLens API."""

import os

# ONNX Runtime 1.32, which runs the local embedding model, starts Microsoft's usage-telemetry uploader unless
# this is set before it loads. Every entry point imports this package first, and an explicit setting is kept.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
