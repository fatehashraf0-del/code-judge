"""Background worker. Run with:  python -m app.worker

The queue is the submissions table itself. Because jobs live in PostgreSQL,
nothing is lost if the system restarts.
"""
import logging
import os
import threading
import time
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import SessionLocal
from .judge import InternalJudgeError, judge
from .models import Problem, Submission, SubmissionResult

log = logging.getLogger("worker")

RUNNER_URL = os.environ.get("RUNNER_URL", "http://runner:8001")
MAX_ATTEMPTS = int(os.environ.get("MAX_ATTEMPTS", "3"))
STUCK_SECONDS = int(os.environ.get("STUCK_SECONDS", "300"))
CONCURRENCY = int(os.environ.get("WORKER_CONCURRENCY", "2"))


def now():
    return datetime.now(timezone.utc)


def run_via_runner(language, code, stdin, time_limit_ms, memory_limit_mb) -> dict:
    response = httpx.post(
        f"{RUNNER_URL}/run",
        json={"language": language, "code": code, "stdin": stdin,
              "time_limit_ms": time_limit_ms, "memory_limit_mb": memory_limit_mb},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()


def _finish_as_internal_error(sub: Submission):
    sub.status = "finished"
    sub.verdict = "internal_error"
    sub.score = None
    sub.finished_at = now()


def requeue_stuck(db: Session):
    """Recover jobs whose worker died in the middle of judging."""
    cutoff = now() - timedelta(seconds=STUCK_SECONDS)
    stuck = db.scalars(
        select(Submission)
        .where(Submission.status == "running", Submission.locked_at < cutoff)
        .with_for_update(skip_locked=True)
    ).all()
    for sub in stuck:
        log.warning("Recovering stuck submission %s", sub.id)
        if sub.attempts >= MAX_ATTEMPTS:
            _finish_as_internal_error(sub)
        else:
            sub.status, sub.locked_at = "queued", None
    db.commit()


def claim_job(db: Session) -> int | None:
    """Take the oldest queued submission. SKIP LOCKED lets several workers
    work in parallel without ever taking the same job."""
    requeue_stuck(db)
    sub = db.scalar(
        select(Submission)
        .where(Submission.status == "queued")
        .order_by(Submission.id)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if sub is None:
        db.rollback()
        return None
    sub.status, sub.locked_at = "running", now()
    sub.attempts += 1
    db.commit()
    return sub.id


def process_job(db: Session, submission_id: int, run_fn=run_via_runner):
    sub = db.get(Submission, submission_id)
    problem = db.get(Problem, sub.problem_id)
    tests = list(problem.tests)
    try:
        outcome = judge(problem, tests, sub.language, sub.code, run_fn)
    except InternalJudgeError as exc:
        log.error("Internal error judging submission %s (attempt %s): %s",
                  sub.id, sub.attempts, exc)
        db.rollback()
        sub = db.get(Submission, submission_id)
        if sub.attempts >= MAX_ATTEMPTS:
            _finish_as_internal_error(sub)
        else:
            sub.status, sub.locked_at = "queued", None  # retry later
        db.commit()
        return

    sub.results.clear()
    for r in outcome.results:
        sub.results.append(SubmissionResult(
            test_case_id=r.test_case_id, position=r.position, is_public=r.is_public,
            verdict=r.verdict, time_ms=r.time_ms, stderr=r.stderr))
    sub.verdict, sub.passed_count, sub.total_count = outcome.verdict, outcome.passed, outcome.total
    sub.score, sub.time_ms = outcome.score, outcome.time_ms
    sub.status, sub.finished_at, sub.locked_at = "finished", now(), None
    db.commit()
    log.info("Submission %s finished: %s (%s/%s)", sub.id, outcome.verdict,
             outcome.passed, outcome.total)


def worker_loop():
    while True:
        try:
            with SessionLocal() as db:
                job_id = claim_job(db)
                if job_id is None:
                    time.sleep(0.5)
                    continue
                process_job(db, job_id)
        except Exception:
            log.exception("Worker loop error")
            time.sleep(2)


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    log.info("Starting %s worker thread(s)", CONCURRENCY)
    for _ in range(CONCURRENCY):
        threading.Thread(target=worker_loop, daemon=True).start()
    while True:
        time.sleep(60)


if __name__ == "__main__":
    main()
