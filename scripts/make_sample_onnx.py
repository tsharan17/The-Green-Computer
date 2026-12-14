"""Write small sample ONNX models for demonstrating the platform (needs numpy and onnx).

    backend/.venv/Scripts/python scripts/make_sample_onnx.py [output_dir]     # default: samples/onnx

The weights are random (seeded), so the files are valid, runnable networks with realistic shapes
and operators but are NOT trained: their outputs mean nothing. Latency, memory, energy and heat do
not depend on the weight values, so the platform's predictions and local runs are still meaningful;
accuracy is not.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

RNG = np.random.default_rng(7)


class Net:
    def __init__(self, name: str, input_name: str, shape: list[int]) -> None:
        self.name, self.nodes, self.inits, self.n = name, [], [], 0
        self.input = helper.make_tensor_value_info(input_name, TensorProto.FLOAT, shape)
        self.cur = input_name

    def _id(self, p: str) -> str:
        self.n += 1
        return f"{p}{self.n}"

    def w(self, shape: list[int], scale: float = 0.1) -> str:
        n = self._id("w")
        self.inits.append(numpy_helper.from_array((RNG.standard_normal(shape) * scale).astype(np.float32), n))
        return n

    def add(self, op: str, inputs: list[str], **attrs) -> str:
        out = self._id(op.lower())
        self.nodes.append(helper.make_node(op, inputs, [out], **attrs))
        self.cur = out
        return out

    def conv(self, cin: int, cout: int, k: int, stride: int = 1, group: int = 1, relu: bool = True) -> None:
        self.add("Conv", [self.cur, self.w([cout, cin // group, k, k]), self.w([cout], 0.01)],
                 kernel_shape=[k, k], strides=[stride, stride], pads=[k // 2] * 4, group=group)  # fmt: skip
        if relu:
            self.add("Relu", [self.cur])

    def dense(self, cin: int, cout: int, relu: bool = False) -> None:
        self.add("Gemm", [self.cur, self.w([cin, cout]), self.w([cout], 0.01)])
        if relu:
            self.add("Relu", [self.cur])

    def save(self, path: Path, out_shape: list[int]) -> None:
        out = helper.make_tensor_value_info(self.cur, TensorProto.FLOAT, out_shape)
        graph = helper.make_graph(self.nodes, self.name, [self.input], [out], self.inits)
        model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
        model.ir_version = 8
        onnx.checker.check_model(model)
        path.write_bytes(model.SerializeToString())


def image_classifier(path: Path) -> None:
    """A small CIFAR-style CNN: 32x32 RGB image, 10 classes (a camera or robot-vision stand-in)."""
    n = Net("tiny_cnn_cifar", "image", [1, 3, 32, 32])
    n.conv(3, 32, 3)
    n.conv(32, 32, 3)
    n.add("MaxPool", [n.cur], kernel_shape=[2, 2], strides=[2, 2])
    n.conv(32, 64, 3)
    n.conv(64, 64, 3)
    n.add("MaxPool", [n.cur], kernel_shape=[2, 2], strides=[2, 2])
    n.conv(64, 128, 3)
    n.add("GlobalAveragePool", [n.cur])
    n.add("Flatten", [n.cur], axis=1)
    n.dense(128, 10)
    n.save(path, [1, 10])


def keyword_spotter(path: Path) -> None:
    """A depthwise-separable CNN on a 49x10 MFCC patch, 12 keywords (an MCU voice-command stand-in)."""
    n = Net("kws_dscnn", "mfcc", [1, 1, 49, 10])
    n.conv(1, 64, 3, stride=2)
    for _ in range(4):
        n.conv(64, 64, 3, group=64)  # depthwise
        n.conv(64, 64, 1)  # pointwise
    n.add("GlobalAveragePool", [n.cur])
    n.add("Flatten", [n.cur], axis=1)
    n.dense(64, 12)
    n.save(path, [1, 12])


def anomaly_autoencoder(path: Path) -> None:
    """A dense autoencoder on 128 sensor readings (an industrial anomaly-detection stand-in)."""
    n = Net("anomaly_autoencoder", "sensors", [1, 128])
    for a, b in [(128, 64), (64, 32), (32, 16), (16, 32), (32, 64)]:
        n.dense(a, b, relu=True)
    n.dense(64, 128)
    n.save(path, [1, 128])


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "samples/onnx")
    out.mkdir(parents=True, exist_ok=True)
    for fn, name in [(image_classifier, "tiny_cnn_cifar"), (keyword_spotter, "kws_dscnn"),
                     (anomaly_autoencoder, "anomaly_autoencoder")]:  # fmt: skip
        fn(out / f"{name}.onnx")
        print("wrote", out / f"{name}.onnx", (out / f"{name}.onnx").stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
