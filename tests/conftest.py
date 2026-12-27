import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
from run_evals import start_server  # noqa: E402

# Tests always use a throwaway SQLite database and the offline planner.
os.environ.pop("ANTHROPIC_API_KEY", None)
BASE_URL = start_server()

import httpx  # noqa: E402


@pytest.fixture(scope="session")
def http():
    with httpx.Client(base_url=BASE_URL, timeout=60) as client:
        yield client


@pytest.fixture
def make_user(http):
    def make(diet="nonveg", allergens=(), city="Bengaluru", budget=500) -> dict:
        response = http.post("/api/eval/token", json={"diet": diet, "allergens": list(allergens),
                                                      "city": city, "budget": budget})
        assert response.status_code == 200, response.text
        return {"Authorization": "Bearer " + response.json()["token"]}
    return make


@pytest.fixture
def chat(http):
    def say(headers: dict, message: str) -> list[dict]:
        body = http.post("/api/chat", headers=headers, json={"message": message}).text
        return [json.loads(line[5:]) for line in body.splitlines() if line.startswith("data:")]
    return say


@pytest.fixture(scope="session")
def dishes():
    return json.loads((ROOT / "data/twiggy_genie_v1/dishes.json").read_text(encoding="utf-8"))
