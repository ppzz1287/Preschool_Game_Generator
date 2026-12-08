from collections import defaultdict

from contextlib import closing

from hashlib import sha256

import json

from pathlib import Path

import re

import sqlite3

import sys

from time import perf_counter

import numpy as np

import onnxruntime as ort

from tokenizers import Tokenizer

MODEL_REVISION = "75c43b069aac4d136ba6bc1122f995fedcfd2781"

RRF_CONSTANT = 10

WINDOW = 20

TOP_K = 4

PASSAGE_CHARS = 256

OVERLAP = 48

QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："

def passages(text):
    for start in range(0, len(text), PASSAGE_CHARS - OVERLAP):
        if start and len(text) - start <= OVERLAP:
            break
        yield text[start:start + PASSAGE_CHARS]

class Encoder:
    def __init__(self, directory):
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_padding()
        self.tokenizer.enable_truncation(max_length=320)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 6
        self.session = ort.InferenceSession(
            str(directory / "model_quantized.onnx"), sess_options=options,
            providers=["CPUExecutionProvider"],
        )

    def encode(self, texts):
        batch = self.tokenizer.encode_batch(texts)
        inputs = {
            "input_ids": np.array([x.ids for x in batch], dtype=np.int64),
            "attention_mask": np.array([x.attention_mask for x in batch], dtype=np.int64),
            "token_type_ids": np.array([x.type_ids for x in batch], dtype=np.int64),
        }
        required = {x.name for x in self.session.get_inputs()}
        output = self.session.run(None, {key: value for key, value in inputs.items() if key in required})[0]
        vectors = output[:, 0] if output.ndim == 3 else output
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)
