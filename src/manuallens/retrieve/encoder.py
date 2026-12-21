"""ColQwen encoder: page images and text queries -> multivectors (n_tokens x 128).

Loaded through sentence-transformers' MultiVectorEncoder, which reproduces the
checkpoint's training-time query format ("Query: " prefix). Heavy imports are lazy so the
rest of the package (and CI) never needs torch on the import path.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

import numpy as np

IMAGE_PAD_TOKEN = "<|image_pad|>"  # Qwen2-VL image-patch token
IMAGE_PAD_FALLBACK_ID = 151655


class MultiVectorQueryEncoder(Protocol):
    def encode_queries(self, texts: Sequence[str]) -> list[np.ndarray]: ...


class MultiVectorEncoderLike(MultiVectorQueryEncoder, Protocol):
    def encode_images(self, paths: Sequence[Path]) -> list[np.ndarray]: ...


def query_key(text: str) -> str:
    """Stable file name for a cached query embedding."""
    return hashlib.sha1(text.strip().encode("utf-8")).hexdigest()[:16]


def _disable_peft_torchao() -> None:
    """Hide an old torchao from peft. peft checks for torchao while attaching ColQwen2's LoRA
    adapter and raises if the installed version is below 0.16 (Kaggle images ship 0.10). We
    never quantize with torchao, so make it look absent: a None entry in sys.modules makes
    importlib.util.find_spec("torchao") return None."""
    import importlib.metadata
    import sys

    try:
        version = importlib.metadata.version("torchao")
    except importlib.metadata.PackageNotFoundError:
        return
    major_minor = tuple(int(x) for x in re.findall(r"\d+", version)[:2])
    if major_minor >= (0, 16):
        return
    if "torchao" not in sys.modules:
        sys.modules["torchao"] = None  # type: ignore[assignment]
    # Belt and braces: also replace peft's check wherever it was imported by name.
    try:
        import peft.import_utils as peft_utils
        import peft.tuners.lora.torchao as lora_torchao
    except ImportError:
        return

    def unavailable() -> bool:
        return False

    peft_utils.is_torchao_available = unavailable
    lora_torchao.is_torchao_available = unavailable


class ColQwenEncoder:
    """Wraps MultiVectorEncoder. `image_tokens_only` keeps just the image-patch vectors of
    each page (drops the prompt/text-template tokens), which roughly halves the index."""

    def __init__(
        self,
        model_name: str,
        device: str | None = None,
        image_tokens_only: bool = True,
        batch_size: int = 4,
    ) -> None:
        import torch
        from sentence_transformers import MultiVectorEncoder

        _disable_peft_torchao()
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        dtype = torch.float16 if self.device.startswith("cuda") else torch.bfloat16
        self.model_name = model_name
        self.batch_size = batch_size
        self.model: Any = MultiVectorEncoder(
            model_name, device=self.device, model_kwargs={"dtype": dtype}
        )
        if image_tokens_only:
            self.model[-1].keep_only_token_ids = [self._image_pad_id()]

    def _image_pad_id(self) -> int:
        try:
            tok = self.model[0].processor.tokenizer
            token_id = tok.convert_tokens_to_ids(IMAGE_PAD_TOKEN)
            return int(token_id) if token_id is not None else IMAGE_PAD_FALLBACK_ID
        except AttributeError:
            return IMAGE_PAD_FALLBACK_ID

    @staticmethod
    def _to_numpy(embs: Sequence[Any]) -> list[np.ndarray]:
        out = []
        for e in embs:
            arr = e.float().cpu().numpy() if hasattr(e, "cpu") else np.asarray(e, np.float32)
            out.append(arr.astype(np.float16))
        return out

    def encode_queries(self, texts: Sequence[str]) -> list[np.ndarray]:
        embs = self.model.encode_query(list(texts), batch_size=16, normalize_embeddings=True)
        return self._to_numpy(embs)

    def encode_images(self, paths: Sequence[Path]) -> list[np.ndarray]:
        from PIL import Image

        images = [Image.open(p).convert("RGB") for p in paths]
        try:
            embs = self.model.encode_document(
                images, batch_size=self.batch_size, normalize_embeddings=True
            )
        finally:
            for im in images:
                im.close()
        return self._to_numpy(embs)


class CachedQueryEncoder:
    """Reads query multivectors precomputed on the GPU box (`<emb_dir>/queries/<key>.npy`);
    falls back to a live encoder when one is given (loaded only on the first cache miss)."""

    def __init__(
        self,
        cache_dir: Path,
        fallback: MultiVectorQueryEncoder | None = None,
        fallback_factory: Any = None,
    ) -> None:
        self.cache_dir = cache_dir
        self._fallback = fallback
        self._factory = fallback_factory
        self.hits = 0
        self.misses = 0

    def _live(self) -> MultiVectorQueryEncoder:
        if self._fallback is None and self._factory is not None:
            self._fallback = self._factory()
        if self._fallback is None:
            raise KeyError("query embedding not cached and no live encoder configured")
        return self._fallback

    def encode_queries(self, texts: Sequence[str]) -> list[np.ndarray]:
        out: list[np.ndarray] = []
        for t in texts:
            path = self.cache_dir / f"{query_key(t)}.npy"
            if path.is_file():
                self.hits += 1
                out.append(np.load(path))
            else:
                self.misses += 1
                emb = self._live().encode_queries([t])[0]
                path.parent.mkdir(parents=True, exist_ok=True)
                np.save(path, emb)
                out.append(emb)
        return out
