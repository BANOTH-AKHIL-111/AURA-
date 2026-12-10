"""Verify available stable models with bounded synthetic smoke calls."""
import argparse
import re
from typing import Literal

from dotenv import set_key
from google.genai import errors
from pydantic import BaseModel

from backend.app.core.config import load_settings
from backend.app.core.transport import TRANSPORT_ERRORS
from backend.app.services.analysis import Gemini, ModelUnavailable


class Smoke(BaseModel):
    category: Literal["Hardware", "Network"]


def stable(name):
    return not any(part in name for part in ("preview", "experimental", "-exp", "latest", "deprecated",
                                              "image", "audio", "tts", "live", "robotics", "native"))


def versions(name):
    match = re.search(r"gemini-(\d+)\.(\d+)", name)
    return tuple(map(int, match.groups())) if match else (0, 0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true", help="Write verified model IDs to the ignored .env.")
    args = parser.parse_args()
    settings = load_settings()
    service = Gemini(settings)
    with service.client() as client:
        available = sorted(model.name.removeprefix("models/") for model in client.models.list() if model.name)
    generations = sorted(
        [name for name in available if re.fullmatch(r"gemini-\d+\.\d+-flash(?:-lite)?", name) and stable(name)],
        key=lambda name: (versions(name), "lite" not in name), reverse=True,
    )
    embeddings = [name for name in available if "embedding" in name and stable(name)]
    embeddings.sort(key=lambda name: ("001" not in name, name))
    print("Stable generation candidates:", ", ".join(generations))
    print("Stable embedding candidates:", ", ".join(embeddings))
    flash = embedding = None
    preferred = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.5-flash"]
    candidates = [name for name in preferred if name in generations]
    candidates += [name for name in generations if name not in candidates]
    for model in ([settings.gemini_model] if settings.gemini_model else candidates[:4]):
        try:
            result = service.generate("Return category Hardware for a mouse failure or Network for a router fault.",
                                      {"description": "The USB mouse does not move the pointer."},
                                      Smoke, 2048, model=model)
            if result.category.casefold() != "hardware":
                print(f"Structured output smoke did not match the expected label for {model}")
                continue
            flash = model
            break
        except (errors.APIError, ValueError) as error:
            print(f"Generation probe failed for {model}: {getattr(error, 'code', type(error).__name__)}")
    for model in ([settings.embedding_model] if settings.embedding_model else embeddings[:2]):
        try:
            service.embeddings(["A redacted laptop trackpad is unresponsive."], model=model)
            embedding = model
            break
        except (errors.APIError, ModelUnavailable) as error:
            print(f"Embedding probe failed for {model}: {getattr(error, 'code', type(error).__name__)}")
    if flash:
        print(f"Verified structured generation: {flash}")
    if embedding:
        print(f"Verified 768-dimensional embedding: {embedding}")
    if args.save and flash:
        set_key(".env", "GEMINI_MODEL", flash, quote_mode="never")
    if args.save and embedding:
        set_key(".env", "EMBEDDING_MODEL", embedding, quote_mode="never")
    if not flash or not embedding:
        raise SystemExit("A compatible generation and 768-dimensional embedding pair was not verified.")


if __name__ == "__main__":
    try:
        main()
    except (errors.APIError, ModelUnavailable, OSError, *TRANSPORT_ERRORS) as error:
        raise SystemExit(f"Gemini probe could not finish ({getattr(error, 'code', type(error).__name__)}).") from None
