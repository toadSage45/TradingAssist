"""Fail if any research/ML/LLM/scraping package is importable (Phase 0.13, gate 4).

Run inside the execution image: ``docker run -i --rm --entrypoint python IMAGE -I - < this``.
Stdlib only, so it also works with ``python -I``.
"""

from __future__ import annotations

import importlib.util
import sys

BANNED = (
    "torch",
    "sentence_transformers",
    "fastembed",
    "transformers",
    "anthropic",
    "groq",
    "google.genai",
    "ollama",
    "openai",
    "curl_cffi",
    "pymupdf",
    "fitz",
    "selenium",
    "playwright",
    "pypdfium2",
    "pdfplumber",
    "rapidocr",
    "onnxruntime",
    "polars",
    "duckdb",
    "pandas",
    "sklearn",
    "lightgbm",
    "yaml",
)


def found() -> list[str]:
    present = []
    for name in BANNED:
        try:
            if importlib.util.find_spec(name) is not None:
                present.append(name)
        except ModuleNotFoundError:  # parent package missing (e.g. google)
            continue
    return present


if __name__ == "__main__":
    bad = found()
    if bad:
        print(f"execution image contains banned packages: {bad}")
        sys.exit(1)
    print("execution image is clean")
