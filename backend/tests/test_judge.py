from types import SimpleNamespace as NS

import pytest

from app.judge import InternalJudgeError, compute_score, judge, map_verdict


def make_problem(**kw):
    base = dict(time_limit_ms=1000, memory_limit_mb=64, compare_mode="ignore_trailing_ws",
                float_tolerance=1e-6, stop_at_first_fail=False,
                public_tests_count_for_score=True, marks=100)
    return NS(**{**base, **kw})


def make_tests(n=4, public=1):
    return [NS(id=i + 1, input_data=f"{i}\n", expected_output=f"{i}\n",
               is_public=i < public, weight=1) for i in range(n)]


def echo(language, code, stdin, tl, ml):
    return {"status": "ok", "stdout": stdin, "stderr": "", "exit_code": 0, "time_ms": 10}


@pytest.mark.parametrize("run_status,matched,verdict", [
    ("ok", True, "accepted"), ("ok", False, "wrong_answer"),
    ("timeout", False, "time_limit_exceeded"), ("memory_limit", False, "memory_limit_exceeded"),
    ("output_limit", False, "output_limit_exceeded"), ("runtime_error", False, "runtime_error"),
])
def test_verdict_mapping(run_status, matched, verdict):
    assert map_verdict(run_status, matched) == verdict


def test_internal_error_is_never_a_student_verdict():
    with pytest.raises(InternalJudgeError):
        map_verdict("internal_error", False)


def test_all_pass():
    out = judge(make_problem(), make_tests(), "python", "x", echo)
    assert (out.verdict, out.passed, out.total, out.score) == ("accepted", 4, 4, 100.0)


def test_wrong_answer_gets_partial_score():
    def run(language, code, stdin, tl, ml):
        r = echo(language, code, stdin, tl, ml)
        if stdin == "3\n":
            r["stdout"] = "wrong\n"
        return r
    out = judge(make_problem(), make_tests(), "python", "x", run)
    assert (out.verdict, out.passed, out.total, out.score) == ("wrong_answer", 3, 4, 75.0)


def test_stop_at_first_fail():
    calls = []

    def run(language, code, stdin, tl, ml):
        calls.append(stdin)
        return {"status": "timeout", "stdout": "", "stderr": "", "exit_code": -9, "time_ms": 1500}
    out = judge(make_problem(stop_at_first_fail=True), make_tests(), "python", "x", run)
    assert len(calls) == 1 and out.total == 4 and out.passed == 0
    assert out.verdict == "time_limit_exceeded" and out.score == 0


def test_public_tests_can_be_excluded_from_score():
    problem = make_problem(public_tests_count_for_score=False)
    tests = make_tests(n=3, public=1)

    def run(language, code, stdin, tl, ml):
        r = echo(language, code, stdin, tl, ml)
        if stdin == "2\n":
            r["stdout"] = "wrong"
        return r
    out = judge(problem, tests, "python", "x", run)
    assert out.score == 50.0  # only the 2 hidden tests count, 1 of them passed


def test_runner_failure_becomes_internal_error():
    def broken(*args):
        raise ConnectionError("runner is down")
    with pytest.raises(InternalJudgeError):
        judge(make_problem(), make_tests(), "python", "x", broken)


def test_problem_without_tests_is_internal_error():
    with pytest.raises(InternalJudgeError):
        judge(make_problem(), [], "python", "x", echo)


def test_zero_weight_gives_zero_score():
    tests = [NS(id=1, input_data="", expected_output="", is_public=False, weight=0)]
    assert compute_score(make_problem(), tests, []) == 0.0
