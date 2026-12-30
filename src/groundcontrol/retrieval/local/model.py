"""The text part of the local model, loaded with the transformers library (S073)."""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from pathlib import Path

Encoder = Callable[[Sequence[str]], list[list[float]]]
_MAX_TOKENS = 2048


def load_encoder(folder: Path) -> Encoder:
    """Load the model from local files only and return the function that embeds a batch of texts."""
    import torch
    from transformers import AutoConfig, AutoModel, PreTrainedTokenizerFast

    on_gpu = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    device = "cuda" if on_gpu else "cpu"
    if not on_gpu:
        torch.set_num_threads(max(1, (os.cpu_count() or 2) // 2))  # Leave room for the user's work.
    config = AutoConfig.from_pretrained(folder, local_files_only=True)
    config.vision_config = config.audio_config = None
    tokenizer = PreTrainedTokenizerFast.from_pretrained(folder, local_files_only=True)
    # The model gives wrong vectors in float16.
    model = AutoModel.from_pretrained(
        folder, config=config, dtype=torch.bfloat16 if on_gpu else torch.float32, local_files_only=True
    )
    model = model.to(device).eval()

    def encode(texts: Sequence[str]) -> list[list[float]]:
        batch = tokenizer(
            list(texts), return_tensors="pt", padding=True, truncation=True, max_length=_MAX_TOKENS
        ).to(device)
        mask = batch["attention_mask"]
        with torch.inference_mode():
            states = model(input_ids=batch["input_ids"], attention_mask=mask).last_hidden_state.float()
        weights = mask.unsqueeze(-1).float()
        means = (states * weights).sum(1) / weights.sum(1)
        return torch.nn.functional.normalize(means, dim=1).tolist()

    return encode
