from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .deps import get_current_user, require_role
from .models import Problem, ProblemTestCase, User
from .schemas import (
    BulkTestsIn,
    ProblemIn,
    ProblemStaffListOut,
    ProblemStaffOut,
    ProblemStudentOut,
    ProblemSummaryOut,
    PublicTestOut,
    StaffTestOut,
    TestCaseIn,
)

staff_router = APIRouter(prefix="/staff/problems", tags=["problems (staff)"])
student_router = APIRouter(prefix="/problems", tags=["problems (student)"])

staff_only = require_role("teacher", "admin")


def get_problem_or_404(db: Session, problem_id: int) -> Problem:
    problem = db.get(Problem, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    return problem


# ---------------- STAFF ----------------
@staff_router.post("", response_model=ProblemStaffOut, status_code=201)
def create_problem(
    data: ProblemIn, user: User = Depends(staff_only), db: Session = Depends(get_db)
):
    problem = Problem(**data.model_dump(), created_by=user.id)
    db.add(problem)
    db.commit()
    db.refresh(problem)
    return problem


@staff_router.get("", response_model=list[ProblemStaffListOut])
def list_problems_staff(user: User = Depends(staff_only), db: Session = Depends(get_db)):
    return db.scalars(select(Problem).order_by(Problem.id)).all()


@staff_router.get("/{problem_id}", response_model=ProblemStaffOut)
def get_problem_staff(
    problem_id: int, user: User = Depends(staff_only), db: Session = Depends(get_db)
):
    return get_problem_or_404(db, problem_id)


@staff_router.put("/{problem_id}", response_model=ProblemStaffOut)
def update_problem(
    problem_id: int,
    data: ProblemIn,
    user: User = Depends(staff_only),
    db: Session = Depends(get_db),
):
    problem = get_problem_or_404(db, problem_id)
    for key, value in data.model_dump().items():
        setattr(problem, key, value)
    db.commit()
    db.refresh(problem)
    return problem


@staff_router.post("/{problem_id}/tests", response_model=StaffTestOut, status_code=201)
def add_test(
    problem_id: int,
    data: TestCaseIn,
    user: User = Depends(staff_only),
    db: Session = Depends(get_db),
):
    problem = get_problem_or_404(db, problem_id)
    test = ProblemTestCase(problem_id=problem.id, **data.model_dump())
    db.add(test)
    db.commit()
    db.refresh(test)
    return test


@staff_router.post("/{problem_id}/tests/bulk", response_model=list[StaffTestOut], status_code=201)
def add_tests_bulk(
    problem_id: int,
    data: BulkTestsIn,
    user: User = Depends(staff_only),
    db: Session = Depends(get_db),
):
    problem = get_problem_or_404(db, problem_id)
    tests = [ProblemTestCase(problem_id=problem.id, **t.model_dump()) for t in data.tests]
    db.add_all(tests)
    db.commit()
    for t in tests:
        db.refresh(t)
    return tests


@staff_router.delete("/{problem_id}/tests/{test_id}", status_code=204)
def delete_test(
    problem_id: int,
    test_id: int,
    user: User = Depends(staff_only),
    db: Session = Depends(get_db),
):
    test = db.get(ProblemTestCase, test_id)
    if test is None or test.problem_id != problem_id:
        raise HTTPException(status_code=404, detail="Test case not found")
    db.delete(test)
    db.commit()


@staff_router.post("/{problem_id}/publish", response_model=ProblemStaffOut)
def publish_problem(
    problem_id: int, user: User = Depends(staff_only), db: Session = Depends(get_db)
):
    problem = get_problem_or_404(db, problem_id)
    public = sum(1 for t in problem.tests if t.is_public)
    hidden = len(problem.tests) - public
    missing = []
    if public < 2:
        missing.append(f"Need at least 2 public tests (has {public})")
    if hidden < 8:
        missing.append(f"Need at least 8 hidden tests (has {hidden})")
    if not problem.reference_code or not problem.reference_language:
        missing.append("A reference solution is required")
    # TODO (runner step): also run the reference solution against every test case.
    if missing:
        raise HTTPException(status_code=400, detail=missing)
    problem.status = "published"
    db.commit()
    db.refresh(problem)
    return problem


@staff_router.post("/{problem_id}/archive", response_model=ProblemStaffOut)
def archive_problem(
    problem_id: int, user: User = Depends(staff_only), db: Session = Depends(get_db)
):
    problem = get_problem_or_404(db, problem_id)
    problem.status = "archived"
    db.commit()
    db.refresh(problem)
    return problem


# ---------------- STUDENT ----------------
@student_router.get("", response_model=list[ProblemSummaryOut])
def list_problems(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Problem).where(Problem.status == "published").order_by(Problem.id)
    ).all()


@student_router.get("/{problem_id}", response_model=ProblemStudentOut)
def get_problem(
    problem_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    problem = db.get(Problem, problem_id)
    if problem is None or problem.status != "published":
        raise HTTPException(status_code=404, detail="Problem not found")
    # Built field by field on purpose: hidden tests, the reference solution and
    # marking notes can never end up in this response.
    return ProblemStudentOut(
        id=problem.id,
        title=problem.title,
        statement=problem.statement,
        input_format=problem.input_format,
        output_format=problem.output_format,
        constraints=problem.constraints,
        difficulty=problem.difficulty,
        tags=problem.tags,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        marks=problem.marks,
        starter_code=problem.starter_code,
        public_tests=[PublicTestOut.model_validate(t) for t in problem.tests if t.is_public],
    )