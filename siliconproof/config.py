"""Configuration, paths, and SubQ API settings for SiliconProof."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
PDF_DIR = DATA_DIR / "pdfs"
SVD_DIR = DATA_DIR / "svd"
REPO_DIR = DATA_DIR / "repos"
RESULTS_DIR = ROOT / "results"
CASES_DIR = ROOT / "cases"
HARNESS_DIR = ROOT / "harness"
WEB_PUBLIC_DIR = ROOT / "web" / "public"

SUBQ_BASE_URL = "https://api.subq.ai/v1"
SAVANT_MODEL = "subq-savant-1.4"
SNAP_MODEL = "subq-snap-1.3"
MAX_CONTEXT_TOKENS = 4_194_304


def ensure_dirs() -> None:
    """Create local data and result directories if missing."""
    for d in (DATA_DIR, PDF_DIR, SVD_DIR, REPO_DIR, RESULTS_DIR, CASES_DIR):
        d.mkdir(parents=True, exist_ok=True)


def get_api_key() -> str | None:
    """Read SUBQ_API_KEY from environment or local .env files."""
    if os.getenv("SUBQ_API_KEY"):
        return os.environ["SUBQ_API_KEY"]
    for env_path in (ROOT / ".env", ROOT.parent / "outside-the-line" / ".env"):
        if env_path.is_file():
            val = dotenv_values(env_path).get("SUBQ_API_KEY")
            if val:
                return val
    return None
