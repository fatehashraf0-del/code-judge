"""Run button (public tests + custom input) and server-side autosave."""
import os
import threading
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .compare import outputs_match
from .database import get_db
from .deps import get_current_user, require_role
from .judge import InternalJudgeError, map_verdict
from .models import Draft, Problem, User, utcnow
from .schemas import (CustomRunOut, DraftIn, DraftOut, Language, RunCaseOut, RunIn, RunOut,
                      StaffDraftOut)
from .worker import run_via_runner

router = APIRouter(tags=["run and autosave (student)"])
staff_router = APIRouter(prefix="/staff/problems", tags=["drafts (staff)"])

RUNS_PER_MINUTE = int(os.environ.get("RUNS_PER_MINUTE", "10"))

_lock = threading.Lock()
_in_flight: set[int] = set()
_recent: dict[int, deque] = defaultdict(deque)


def get_run_fn():
    """A dependency, so tests can swap in a fake runner."""
    return run_via_runner


def _begin_run(user_id: int):
    now = time.monotonic()
    with _lock:
        if user_id in _in_flight:
            raise HTTPException(status_code=429, detail="A run is already in progress")
        recent = _recent[user_id]
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= RUNS_PER_MINUTE:
            raise HTTPException(status_code=429,
                                detail=f"Too many runs. The limit is {RUNS_PER_MINUTE} per minute.")
        recent.append(now)
        _in_flight.add(user_id)


def _end_run(user_id: int):
    with _lock:
        _in_flight.discard(user_id)


def _call_runner(run_fn, data: RunIn, stdin: str, problem: Problem) -> dict:
    try:
        out = run_fn(data.language, data.code, stdin, problem.time_limit_ms, problem.memory_limit_mb)
    except Exception:
        raise HTTPException(status_code=503, detail="The code runner is unavailable. Please try again.")
    if out.get("status") == "internal_error":
        raise HTTPException(status_code=503, detail="The code runner had a problem. Please try again.")
    return out


def _published_problem(db: Session, problem_id: int) -> Problem:
    problem = db.get(Problem, problem_id)
    if problem is None or problem.status != "published":
        raise HTTPException(status_code=404, detail="Problem not found")
    return problem


@router.post("/problems/{problem_id}/run", response_model=RunOut)
def run_code(problem_id: int, data: RunIn, user: User = Depends(get_current_user),
             db: Session = Depends(get_db), run_fn=Depends(get_run_fn)):
    problem = _published_problem(db, problem_id)
    public_tests = [t for t in problem.tests if t.is_public]  # hidden tests are never touched here
    _begin_run(user.id)
    try:
        results = []
        for position, test in enumerate(public_tests, start=1):
            out = _call_runner(run_fn, data, test.input_data, problem)
            matched = out["status"] == "ok" and outputs_match(
                out["stdout"], test.expected_output, problem.compare_mode, problem.float_tolerance)
            results.append(RunCaseOut(
                position=position, input_data=test.input_data,
                expected_output=test.expected_output, actual_output=out["stdout"][:5000],
                verdict=map_verdict(out["status"], matched), time_ms=out.get("time_ms", 0),
                stderr=(out.get("stderr") or "")[:2000]))
        custom = None
        if data.custom_input:
            out = _call_runner(run_fn, data, data.custom_input, problem)
            verdict = "completed" if out["status"] == "ok" else map_verdict(out["status"], False)
            custom = CustomRunOut(input_data=data.custom_input, output=out["stdout"][:5000],
                                  verdict=verdict, time_ms=out.get("time_ms", 0),
                                  stderr=(out.get("stderr") or "")[:2000])
        return RunOut(results=results, custom=custom)
    except InternalJudgeError:
        raise HTTPException(status_code=503, detail="The code runner had a problem. Please try again.")
    finally:
        _end_run(user.id)


# ---------------- autosave ----------------
def _find_draft(db: Session, user_id: int, problem_id: int, language: str):
    return db.scalar(select(Draft).where(Draft.user_id == user_id, Draft.problem_id == problem_id,
                                         Draft.language == language))


@router.get("/problems/{problem_id}/draft/{language}", response_model=DraftOut)
def get_draft(problem_id: int, language: Language, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    _published_problem(db, problem_id)
    draft = _find_draft(db, user.id, problem_id, language)
    return DraftOut(code=draft.code if draft else None, updated_at=draft.updated_at if draft else None)


@router.put("/problems/{problem_id}/draft/{language}", response_model=DraftOut)
def save_draft(problem_id: int, language: Language, data: DraftIn,
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _published_problem(db, problem_id)
    for _ in range(2):  # the second round handles two saves racing to create the same row
        draft = _find_draft(db, user.id, problem_id, language)
        if draft:
            draft.code, draft.updated_at = data.code, utcnow()
        else:
            draft = Draft(user_id=user.id, problem_id=problem_id, language=language, code=data.code)
            db.add(draft)
        try:
            db.commit()
            break
        except IntegrityError:
            db.rollback()
    else:
        raise HTTPException(status_code=409, detail="Could not save, please retry")
    return DraftOut(code=draft.code, updated_at=draft.updated_at)


@staff_router.get("/{problem_id}/drafts", response_model=list[StaffDraftOut])
def list_drafts(problem_id: int, user: User = Depends(require_role("teacher", "admin")),
                db: Session = Depends(get_db)):
    rows = db.execute(
        select(Draft, User).join(User, User.id == Draft.user_id)
        .where(Draft.problem_id == problem_id).order_by(Draft.updated_at.desc())
    ).all()
    return [StaffDraftOut(user_id=u.id, full_name=u.full_name, email=u.email, language=d.language,
                          code=d.code, updated_at=d.updated_at) for d, u in rows]
