"""Idempotent seed: python -m twiggy.seed [--zip path]. Downloads the dataset if it is missing."""
import argparse
import io
import json
import os
import urllib.request
import zipfile

from . import config
from .db import Dish, Restaurant, init_db, session_scope

URL = os.getenv("DATASET_URL", "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip")
DATA_DIR = config.ROOT / "data" / "twiggy_genie_v1"
FILES = ("restaurants.json", "dishes.json", "intents.json")


def ensure_dataset(zip_path: str | None = None) -> None:
    if not zip_path and all((DATA_DIR / f).exists() for f in FILES):
        return
    local = zip_path or next((str(p) for p in (config.ROOT / "twiggy_genie_v1.zip",
                                               config.ROOT / "data" / "twiggy_genie_v1.zip") if p.exists()), None)
    if local:
        source = local
    else:
        print(f"Downloading {URL}")
        with urllib.request.urlopen(URL, timeout=60) as response:
            source = io.BytesIO(response.read())
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as archive:
        for name in archive.namelist():
            base = name.rsplit("/", 1)[-1]
            # Only take plain dataset files; skips __MACOSX and blocks path traversal.
            if base and "__MACOSX" not in name and not base.startswith(".") and base.endswith((".json", ".csv", ".md")):
                (DATA_DIR / base).write_bytes(archive.read(name))


def seed(zip_path: str | None = None) -> tuple[int, int]:
    ensure_dataset(zip_path)
    init_db()
    restaurants = json.loads((DATA_DIR / "restaurants.json").read_text(encoding="utf-8"))
    dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    with session_scope() as s:
        if s.query(Dish).count() == len(dishes):
            return len(restaurants), len(dishes)
        for row in restaurants:
            s.merge(Restaurant(**row))
        s.flush()
        for row in dishes:
            s.merge(Dish(**row))
    return len(restaurants), len(dishes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip")
    print("Seeded %d restaurants and %d dishes" % seed(parser.parse_args().zip))
