import pytest

from app import workspace
from app.main import app
from app.workspace import get_run_fn
from tests.conftest import HIDDEN_INPUTS, HIDDEN_OUTPUTS

PAYLOAD = {"language": "python", "code": "print('hi')"}


def echo_runner(language, code, stdin, tl, ml):
    return {"status": "ok", "stdout": stdin.replace("IN", "OUT"), "stderr": "", "exit_code": 0, "time_ms": 7}


@pytest.fixture(autouse=True)
def fresh_limits():
    workspace._recent.clear()
    workspace._in_flight.clear()
    yield
    workspace._recent.clear()
    workspace._in_flight.clear()


@pytest.fixture()
def student(client_for, make_user):
    make_user("s1@example.com")
    return client_for("s1@example.com")


def use_runner(fn):
    app.dependency_overrides[get_run_fn] = lambda: fn


# ---------- Run ----------
def test_run_requires_login(client_for, problem):
    assert client_for(None).post(f"/problems/{problem.id}/run", json=PAYLOAD).status_code == 401


def test_run_shows_only_public_tests(student, problem):
    use_runner(echo_runner)
    body = student.post(f"/problems/{problem.id}/run", json=PAYLOAD)
    assert body.status_code == 200
    data = body.json()
    assert [r["position"] for r in data["results"]] == [1, 2]
    first = data["results"][0]
    assert first["input_data"] == "PUBLIC_IN_0\n" and first["expected_output"] == "PUBLIC_OUT_0\n"
    assert first["actual_output"] == "PUBLIC_OUT_0\n" and first["verdict"] == "accepted"
    assert data["custom"] is None
    for secret in HIDDEN_INPUTS + HIDDEN_OUTPUTS:
        assert secret not in body.text


def test_run_with_custom_input(student, problem):
    use_runner(echo_runner)
    data = student.post(f"/problems/{problem.id}/run",
                        json={**PAYLOAD, "custom_input": "my IN\n"}).json()
    assert data["custom"]["output"] == "my OUT\n" and data["custom"]["verdict"] == "completed"


def test_run_reports_wrong_answer_and_runtime_error(student, problem):
    def mixed(language, code, stdin, tl, ml):
        if "0" in stdin:
            return {"status": "ok", "stdout": "wrong\n", "stderr": "", "exit_code": 0, "time_ms": 1}
        return {"status": "runtime_error", "stdout": "", "stderr": "Traceback: boom", "exit_code": 1, "time_ms": 1}
    use_runner(mixed)
    results = student.post(f"/problems/{problem.id}/run", json=PAYLOAD).json()["results"]
    assert results[0]["verdict"] == "wrong_answer"
    assert results[1]["verdict"] == "runtime_error" and "boom" in results[1]["stderr"]


def test_runner_down_gives_503_and_releases_the_lock(student, problem):
    def broken(*a):
        raise ConnectionError("down")
    use_runner(broken)
    assert student.post(f"/problems/{problem.id}/run", json=PAYLOAD).status_code == 503
    use_runner(echo_runner)  # the student can run again right away
    assert student.post(f"/problems/{problem.id}/run", json=PAYLOAD).status_code == 200


def test_runner_internal_error_gives_503(student, problem):
    use_runner(lambda *a: {"status": "internal_error", "stdout": "", "stderr": "", "exit_code": 125, "time_ms": 0})
    assert student.post(f"/problems/{problem.id}/run", json=PAYLOAD).status_code == 503


def test_run_rate_limit(student, problem, monkeypatch):
    use_runner(echo_runner)
    monkeypatch.setattr(workspace, "RUNS_PER_MINUTE", 2)
    url = f"/problems/{problem.id}/run"
    assert student.post(url, json=PAYLOAD).status_code == 200
    assert student.post(url, json=PAYLOAD).status_code == 200
    assert student.post(url, json=PAYLOAD).status_code == 429


def test_only_one_run_at_a_time(student, problem, db, make_user):
    use_runner(echo_runner)
    from app.models import User
    from sqlalchemy import select
    uid = db.scalar(select(User.id).where(User.email == "s1@example.com"))
    workspace._in_flight.add(uid)
    assert student.post(f"/problems/{problem.id}/run", json=PAYLOAD).status_code == 429


def test_run_validation(student, problem):
    use_runner(echo_runner)
    url = f"/problems/{problem.id}/run"
    assert student.post(url, json={"language": "cobol", "code": "x"}).status_code == 422
    assert student.post(url, json={"language": "python", "code": ""}).status_code == 422
    assert student.post("/problems/9999/run", json=PAYLOAD).status_code == 404


# ---------- Autosave ----------
def test_draft_save_and_restore(student, problem):
    url = f"/problems/{problem.id}/draft/python"
    assert student.get(url).json() == {"code": None, "updated_at": None}
    assert student.put(url, json={"code": "v1"}).status_code == 200
    assert student.get(url).json()["code"] == "v1"
    student.put(url, json={"code": "v2"})
    assert student.get(url).json()["code"] == "v2"  # overwritten, not duplicated


def test_drafts_are_private_per_student(client_for, make_user, problem):
    make_user("a@example.com")
    make_user("b@example.com")
    a, b = client_for("a@example.com"), client_for("b@example.com")
    url = f"/problems/{problem.id}/draft/python"
    a.put(url, json={"code": "a's secret work"})
    assert b.get(url).json()["code"] is None


def test_draft_validation(student, problem):
    assert student.put(f"/problems/{problem.id}/draft/cobol", json={"code": "x"}).status_code == 422
    assert student.put(f"/problems/{problem.id}/draft/python", json={"code": "x" * 70_000}).status_code == 422
    assert student.put("/problems/9999/draft/python", json={"code": "x"}).status_code == 404
    assert student.put(f"/problems/{problem.id}/draft/python", json={"code": ""}).status_code == 200  # empty is allowed


def test_teacher_can_see_drafts_but_student_cannot(client_for, make_user, problem):
    make_user("s1@example.com")
    make_user("t1@example.com", "teacher")
    s, t = client_for("s1@example.com"), client_for("t1@example.com")
    s.put(f"/problems/{problem.id}/draft/python", json={"code": "unfinished()"})
    assert s.get(f"/staff/problems/{problem.id}/drafts").status_code == 403
    drafts = t.get(f"/staff/problems/{problem.id}/drafts").json()
    assert len(drafts) == 1 and drafts[0]["code"] == "unfinished()" and drafts[0]["email"] == "s1@example.com"


# ---------- Problem status ----------
def test_problem_status_not_attempted_attempted_solved(client_for, make_user, problem, db):
    from app.models import Submission, User
    from sqlalchemy import select
    make_user("s1@example.com")
    c = client_for("s1@example.com")
    uid = db.scalar(select(User.id).where(User.email == "s1@example.com"))
    assert c.get("/my/problem-status").json() == {}  # not attempted
    db.add(Submission(user_id=uid, problem_id=problem.id, language="python", code="x",
                      status="finished", verdict="wrong_answer"))
    db.commit()
    assert c.get("/my/problem-status").json() == {str(problem.id): "attempted"}
    db.add(Submission(user_id=uid, problem_id=problem.id, language="python", code="x",
                      status="finished", verdict="accepted"))
    db.commit()
    assert c.get("/my/problem-status").json() == {str(problem.id): "solved"}
    other = make_user("s2@example.com")
    assert client_for("s2@example.com").get("/my/problem-status").json() == {}  # only your own
