"""Fixed-reader random-feature associative memory, not a language model.

Fit byte targets to fixed position keys with ridge regression. Each episode gets
its own readout weights. This deliberately simple baseline tests storage/isolation
and exposes memory to the harness; it does not learn semantic query interpretation.
"""
import hashlib
import io
import numpy as np

WIDTH = 128
MAX_BYTES = 96
READER = 'position-ridge-v1'


def keys(length):
    # Versioned deterministic reader. No changing shared trainable components.
    return np.random.Generator(np.random.PCG64(20260926)).standard_normal(
        (MAX_BYTES, WIDTH))[:length] / WIDTH ** 0.5


def recall(blob, length, reader=READER):
    if reader != READER or not 1 <= length <= MAX_BYTES:
        raise ValueError('Unsupported reader or payload length')
    weights = np.load(io.BytesIO(blob), allow_pickle=False)
    if weights.shape != (WIDTH, 256) or not np.isfinite(weights).all():
        raise ValueError('Invalid learned weights')
    return (keys(length) @ weights).argmax(axis=1).astype(np.uint8).tobytes()


def learn(text):
    raw = text.encode('utf-8')
    if not 1 <= len(raw) <= MAX_BYTES:
        raise ValueError(f'Episode must contain 1–{MAX_BYTES} UTF-8 bytes')
    x = keys(len(raw))
    y = np.eye(256)[np.frombuffer(raw, dtype=np.uint8)]
    weights = (x.T @ np.linalg.solve(x @ x.T + 1e-3 * np.eye(len(raw)), y)).astype('<f4')
    buf = io.BytesIO(); np.save(buf, weights, allow_pickle=False)
    blob = buf.getvalue()
    if recall(blob, len(raw)) != raw:
        raise ValueError('Acquisition failed; no memory committed')
    return blob, len(raw), hashlib.sha256(raw).hexdigest()
