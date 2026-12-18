from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .deps import get_current_user, require_role
from .models import Problem, Submission, User
from .schemas import (StudentResultOut, SubmissionListItemOut, SubmissionStaffOut,
                      SubmissionStudentOut, SubmitIn)

student_router = APIRouter(tags=["submissions (student)"])
staff_router = APIRouter(prefix="/staff/submissions", tags=["submissions (staff)"])
staff_only = require_role("teacher", "admin")


def student_view(sub: Submission) -> SubmissionStudentOut:
    """Built field by field on purpose, so hidden test data or staff-only fields
    can never end up in a student's response."""
    done = sub.status == "finished"
    error = None
    if done:
        for r in sub.results:
            if r.is_public and r.verdict != "accepted" and r.stderr.strip():
                error = r.stderr[:1000]
                break
    return SubmissionStudentOut(
        id=sub.id, problem_id=sub.problem_id, language=sub.language, status=sub.status,
        verdict=sub.verdict if done else None,
        passed_count=sub.passed_count if done else None,
        total_count=sub.total_count if done else None,
        time_ms=sub.time_ms if done else None,
        error_message=error, created_at=sub.created_at,
        results=[StudentResultOut(position=r.position, is_public=r.is_public,
                                  verdict=r.verdict, time_ms=r.time_ms)
                 for r in sub.results] if done else [],
    )


# ---------------- STUDENT ----------------
@student_router.post("/problems/{problem_id}/submissions", response_model=SubmissionStudentOut,
                     status_code=202)
def submit(problem_id: int, data: SubmitIn, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    problem = db.get(Problem, problem_id)
    if problem is None or problem.status != "published":
        raise HTTPException(status_code=404, detail="Problem not found")
    sub = Submission(user_id=user.id, problem_id=problem_id,
                     language=data.language, code=data.code)
    db.add(sub)
    try:
        db.commit()
    except IntegrityError:  # the database allows only one active submission per problem
        db.rollback()
        raise HTTPException(status_code=409,
                            detail="You already have a submission in progress for this problem")
    db.refresh(sub)
    return student_view(sub)


@student_router.get("/submissions", response_model=list[SubmissionListItemOut])
def my_submissions(problem_id: int | None = None, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    query = select(Submission).where(Submission.user_id == user.id)
    if problem_id is not None:
        query = query.where(Submission.problem_id == problem_id)
    subs = db.scalars(query.order_by(Submission.id.desc()).limit(100)).all()
    return [SubmissionListItemOut(
        id=s.id, problem_id=s.problem_id, language=s.language, status=s.status,
        verdict=s.verdict if s.status == "finished" else None,
        passed_count=s.passed_count if s.status == "finished" else None,
        total_count=s.total_count if s.status == "finished" else None,
        created_at=s.created_at) for s in subs]


@student_router.get("/submissions/{submission_id}", response_model=SubmissionStudentOut)
def get_my_submission(submission_id: int, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    sub = db.get(Submission, submission_id)
    if sub is None or sub.user_id != user.id:
        raise HTTPException(status_code=404, detail="Submission not found")  # not 403: don't reveal it exists
    return student_view(sub)


@student_router.get("/my/problem-status", response_model=dict[str, str])
def my_problem_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """For each problem the student has touched: 'attempted' or 'solved'.
    Problems missing from the answer are 'not attempted'."""
    rows = db.execute(select(Submission.problem_id, Submission.verdict)
                      .where(Submission.user_id == user.id)).all()
    status: dict[str, str] = {}
    for problem_id, verdict in rows:
        key = str(problem_id)
        if verdict == "accepted":
            status[key] = "solved"
        else:
            status.setdefault(key, "attempted")
    return status


# ---------------- STAFF ----------------
@staff_router.get("", response_model=list[SubmissionStaffOut])
def list_submissions_staff(problem_id: int | None = None, user: User = Depends(staff_only),
                           db: Session = Depends(get_db)):
    query = select(Submission)
    if problem_id is not None:
        query = query.where(Submission.problem_id == problem_id)
    return db.scalars(query.order_by(Submission.id.desc()).limit(200)).all()


@staff_router.get("/{submission_id}", response_model=SubmissionStaffOut)
def get_submission_staff(submission_id: int, user: User = Depends(staff_only),
                         db: Session = Depends(get_db)):
    sub = db.get(Submission, submission_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    return sub


@staff_router.post("/{submission_id}/rejudge", response_model=SubmissionStaffOut)
def rejudge(submission_id: int, user: User = Depends(staff_only),
            db: Session = Depends(get_db)):
    sub = db.get(Submission, submission_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    sub.results.clear()
    sub.status, sub.verdict, sub.score, sub.time_ms = "queued", None, None, None
    sub.passed_count, sub.total_count, sub.attempts, sub.locked_at = 0, 0, 0, None
    sub.finished_at = None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409,
                            detail="The student has a newer submission in progress for this problem")
    db.refresh(sub)
    return sub
