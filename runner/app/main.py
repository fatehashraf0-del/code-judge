import os
import threading
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .sandbox import LANGUAGES, run_in_sandbox

app = FastAPI(title="Judge Runner")

# Heavy load makes judging slower. It must not crash anything.
_slots = threading.Semaphore(int(os.environ.get("RUNNER_CONCURRENCY", "4")))


class RunIn(BaseModel):
    language: Literal["python"]
    code: str = Field(max_length=64_000)
    stdin: str = Field(default="", max_length=5_000_000)
    time_limit_ms: int = Field(default=2000, ge=100, le=10_000)
    memory_limit_mb: int = Field(default=256, ge=16, le=1024)


class RunOut(BaseModel):
    status: Literal["ok", "runtime_error", "timeout", "memory_limit",
                    "output_limit", "internal_error"]
    stdout: str
    stderr: str
    exit_code: int | None
    time_ms: int


@app.get("/health")
def health():
    return {"status": "ok", "languages": sorted(LANGUAGES)}


@app.post("/run", response_model=RunOut)
def run(data: RunIn):
    with _slots:
        return run_in_sandbox(data.language, data.code, data.stdin,
                              data.time_limit_ms, data.memory_limit_mb)
