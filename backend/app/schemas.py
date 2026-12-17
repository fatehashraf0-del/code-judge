from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=100)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str

    model_config = {"from_attributes": True}


Language = Literal["python", "c", "cpp", "java", "javascript"]
Difficulty = Literal["easy", "medium", "hard"]
CompareMode = Literal["exact", "ignore_trailing_ws", "token", "float"]


class ProblemIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    statement: str = Field(min_length=1, max_length=20000)
    input_format: str = Field(default="", max_length=5000)
    output_format: str = Field(default="", max_length=5000)
    constraints: str = Field(default="", max_length=5000)
    difficulty: Difficulty = "easy"
    tags: list[str] = Field(default_factory=list, max_length=10)
    time_limit_ms: int = Field(default=2000, ge=100, le=10000)
    memory_limit_mb: int = Field(default=256, ge=16, le=1024)
    marks: int = Field(default=100, ge=1, le=1000)
    starter_code: dict[Language, str] = Field(default_factory=dict)
    compare_mode: CompareMode = "ignore_trailing_ws"
    float_tolerance: float = Field(default=1e-6, gt=0)
    stop_at_first_fail: bool = False
    public_tests_count_for_score: bool = True
    reference_language: Language | None = None
    reference_code: str | None = Field(default=None, max_length=50000)
    marking_notes: str = Field(default="", max_length=5000)


class TestCaseIn(BaseModel):
    input_data: str = Field(max_length=1_000_000)
    expected_output: str = Field(max_length=1_000_000)
    is_public: bool = False
    weight: int = Field(default=1, ge=0, le=100)


class BulkTestsIn(BaseModel):
    tests: list[TestCaseIn] = Field(min_length=1, max_length=200)


# ----- What STAFF can see (everything) -----
class StaffTestOut(BaseModel):
    id: int
    input_data: str
    expected_output: str
    is_public: bool
    weight: int

    model_config = {"from_attributes": True}


class ProblemStaffOut(ProblemIn):
    id: int
    status: str
    tests: list[StaffTestOut]

    model_config = {"from_attributes": True}


class ProblemStaffListOut(BaseModel):
    id: int
    title: str
    difficulty: str
    marks: int
    status: str

    model_config = {"from_attributes": True}


# ----- What STUDENTS can see (no hidden tests, no reference code, no marking notes) -----
class PublicTestOut(BaseModel):
    input_data: str
    expected_output: str

    model_config = {"from_attributes": True}


class ProblemSummaryOut(BaseModel):
    id: int
    title: str
    difficulty: str
    tags: list[str]
    marks: int

    model_config = {"from_attributes": True}


class ProblemStudentOut(BaseModel):
    id: int
    title: str
    statement: str
    input_format: str
    output_format: str
    constraints: str
    difficulty: str
    tags: list[str]
    time_limit_ms: int
    memory_limit_mb: int
    marks: int
    starter_code: dict[str, str]
    public_tests: list[PublicTestOut]