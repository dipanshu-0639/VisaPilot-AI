"""Shared Gemini configuration for the planner and spending tips. Keep credentials server-side."""
import os
from pathlib import Path
from dotenv import dotenv_values


def settings() -> tuple[str, str]:
    cfg = dotenv_values(
        Path(__file__).resolve().parents[2] / ".env",
        interpolate=False,
        encoding="utf-8-sig",
    )
    key = os.getenv("GEMINI_API_KEY") or cfg.get("GEMINI_API_KEY")
    model = (
        os.getenv("GEMINI_MODEL") or cfg.get("GEMINI_MODEL") or "gemini-3.1-flash-lite"
    )
    key = (key or "").strip()
    model = model.strip().removeprefix("models/")
    return key, model
