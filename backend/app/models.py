from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer,
                        String, Text, UniqueConstraint, text)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20), default="student")  # admin / teacher / student
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Problem(Base):
    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    statement: Mapped[str] = mapped_column(Text)  # Markdown
    input_format: Mapped[str] = mapped_column(Text, default="")
    output_format: Mapped[str] = mapped_column(Text, default="")
    constraints: Mapped[str] = mapped_column(Text, default="")
    difficulty: Mapped[str] = mapped_column(String(10), default="easy")
    tags: Mapped[list] = mapped_column(JSON, default=list)
    time_limit_ms: Mapped[int] = mapped_column(Integer, default=2000)
    memory_limit_mb: Mapped[int] = mapped_column(Integer, default=256)
    marks: Mapped[int] = mapped_column(Integer, default=100)
    starter_code: Mapped[dict] = mapped_column(JSON, default=dict)  # {"python": "..."}
    compare_mode: Mapped[str] = mapped_column(String(20), default="ignore_trailing_ws")
    float_tolerance: Mapped[float] = mapped_column(Float, default=1e-6)
    stop_at_first_fail: Mapped[bool] = mapped_column(Boolean, default=False)
    public_tests_count_for_score: Mapped[bool] = mapped_column(Boolean, default=True)
    reference_language: Mapped[str | None] = mapped_column(String(20), nullable=True)
    reference_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    marking_notes: Mapped[str] = mapped_column(Text, default="")  # for the AI judge, staff only
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft / published / archived
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    tests: Mapped[list["ProblemTestCase"]] = relationship(
        back_populates="problem", cascade="all, delete-orphan", order_by="ProblemTestCase.id"
    )


class ProblemTestCase(Base):
    __tablename__ = "test_cases"

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("problems.id", ondelete="CASCADE"), index=True
    )
    input_data: Mapped[str] = mapped_column(Text)
    expected_output: Mapped[str] = mapped_column(Text)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    weight: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    problem: Mapped["Problem"] = relationship(back_populates="tests")


_ACTIVE = text("status IN ('queued', 'running')")


class Submission(Base):
    """One submission is also one job in the queue (status queued -> running -> finished)."""

    __tablename__ = "submissions"
    __table_args__ = (
        # The database itself guarantees: one active submission per student per problem.
        Index("uq_one_active_submission", "user_id", "problem_id", unique=True,
              postgresql_where=_ACTIVE, sqlite_where=_ACTIVE),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"), index=True)
    language: Mapped[str] = mapped_column(String(20))
    code: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    verdict: Mapped[str | None] = mapped_column(String(30), nullable=True)
    passed_count: Mapped[int] = mapped_column(Integer, default=0)
    total_count: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    results: Mapped[list["SubmissionResult"]] = relationship(
        cascade="all, delete-orphan", order_by="SubmissionResult.position"
    )


class SubmissionResult(Base):
    """Result of one test case. Note: the program's output is NOT stored here."""

    __tablename__ = "submission_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), index=True
    )
    test_case_id: Mapped[int | None] = mapped_column(
        ForeignKey("test_cases.id", ondelete="SET NULL"), nullable=True
    )
    position: Mapped[int] = mapped_column(Integer)
    is_public: Mapped[bool] = mapped_column(Boolean)
    verdict: Mapped[str] = mapped_column(String(30))
    time_ms: Mapped[int] = mapped_column(Integer, default=0)
    stderr: Mapped[str] = mapped_column(Text, default="")  # staff only, and public tests only for students


class Draft(Base):
    """Autosaved work-in-progress code, one per student, problem and language.
    Stored on the server so teachers can see unsubmitted drafts."""

    __tablename__ = "drafts"
    __table_args__ = (UniqueConstraint("user_id", "problem_id", "language", name="uq_draft"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"), index=True)
    language: Mapped[str] = mapped_column(String(20))
    code: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
