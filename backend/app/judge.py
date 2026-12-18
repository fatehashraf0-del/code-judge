"""Judging one submission against all test cases.

The runner only gets the INPUT. The expected output stays here, outside the sandbox.
`run_fn` is passed in, so tests can use a fake runner and never start Docker.
"""
from dataclasses import dataclass, field

from .compare import outputs_match


class InternalJudgeError(Exception):
    """The platform failed (not the student). The job is retried."""


RUN_STATUS_TO_VERDICT = {
    "timeout": "time_limit_exceeded",
    "memory_limit": "memory_limit_exceeded",
    "output_limit": "output_limit_exceeded",
    "runtime_error": "runtime_error",
}


def map_verdict(run_status: str, matched: bool) -> str:
    if run_status == "ok":
        return "accepted" if matched else "wrong_answer"
    if run_status in RUN_STATUS_TO_VERDICT:
        return RUN_STATUS_TO_VERDICT[run_status]
    raise InternalJudgeError(f"Runner reported: {run_status}")


@dataclass
class TestResult:
    position: int
    test_case_id: int | None
    is_public: bool
    verdict: str
    time_ms: int
    stderr: str = ""


@dataclass
class Outcome:
    verdict: str
    passed: int
    total: int
    score: float
    time_ms: int
    results: list[TestResult] = field(default_factory=list)


def compute_score(problem, tests, results) -> float:
    """Partial scoring: marks x (weight of passed tests / weight of all counted tests)."""
    counted = [t for t in tests if (not t.is_public) or problem.public_tests_count_for_score]
    total_weight = sum(t.weight for t in counted)
    if total_weight == 0:
        return 0.0
    passed_ids = {r.test_case_id for r in results if r.verdict == "accepted"}
    got = sum(t.weight for t in counted if t.id in passed_ids)
    return round(problem.marks * got / total_weight, 2)


def judge(problem, tests, language: str, code: str, run_fn) -> Outcome:
    if not tests:
        raise InternalJudgeError("The problem has no test cases")
    results: list[TestResult] = []
    for position, test in enumerate(tests, start=1):
        try:
            out = run_fn(language, code, test.input_data,
                         problem.time_limit_ms, problem.memory_limit_mb)
        except InternalJudgeError:
            raise
        except Exception as exc:
            raise InternalJudgeError(f"Runner call failed: {exc}") from exc
        matched = out["status"] == "ok" and outputs_match(
            out["stdout"], test.expected_output, problem.compare_mode, problem.float_tolerance
        )
        verdict = map_verdict(out["status"], matched)
        results.append(TestResult(position, test.id, test.is_public, verdict,
                                  out.get("time_ms", 0), (out.get("stderr") or "")[:2000]))
        if verdict != "accepted" and problem.stop_at_first_fail:
            break

    failed = [r.verdict for r in results if r.verdict != "accepted"]
    return Outcome(
        verdict=failed[0] if failed else "accepted",
        passed=sum(1 for r in results if r.verdict == "accepted"),
        total=len(tests),
        score=compute_score(problem, tests, results),
        time_ms=max(r.time_ms for r in results),
        results=results,
    )
