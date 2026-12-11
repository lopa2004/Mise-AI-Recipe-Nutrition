"""Download the source CSV through the Hugging Face Hub cache."""

from __future__ import annotations

import os
from pathlib import Path
from huggingface_hub import hf_hub_download

DEFAULT_REPO_ID = "annweshadas2004/sous-chef-recipes"
DEFAULT_FILENAME = "processed/sous_chef_final_cleaned.csv"


def download_source_csv(
    repo_id: str | None = None,
    filename: str | None = None,
    cache_dir: str | Path | None = None,
    revision: str | None = None,
) -> Path:
    """Return the cached local path to the CSV; does not download per search.

    Public repositories work without a token. HF_TOKEN is optional and is
    read from the environment for private/gated repositories if access changes.
    """
    repo_id = (repo_id or os.getenv("HF_DATASET_REPO_ID") or DEFAULT_REPO_ID).strip()
    filename = (filename or os.getenv("HF_DATASET_FILENAME") or DEFAULT_FILENAME).strip()
    if not repo_id or not filename:
        raise ValueError("Hugging Face repository ID and CSV filename are required.")

    if cache_dir is None:
        cache_dir = os.getenv("HF_CACHE_DIR") or (Path(__file__).resolve().parents[2] / ".cache" / "huggingface" / "hub")

    token = os.getenv("HF_TOKEN") or None
    local_path = hf_hub_download(
        repo_id=repo_id,
        filename=filename,
        repo_type="dataset",
        revision=revision or os.getenv("HF_DATASET_REVISION") or "main",
        cache_dir=str(Path(cache_dir).expanduser()),
        token=token,
    )
    return Path(local_path)
