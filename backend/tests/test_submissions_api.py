import json

from app.models import Submission
from app.worker import claim_job, process_job
from tests.conftest import HIDDEN_INPUTS, HIDDEN_OUTPUTS


def judge_everything(db, wrong_on_hidden=False):
    """Run the worker once with a fake runner."""
    def runner(language, code, stdin, tl, ml):
        if wrong_on_hidden and "HIDDEN" in stdin:
            return {"status": "runtime_error", "stdout": "",
                    "stderr": f"ValueError: bad input {stdin}", "exit_code": 1, "time_ms": 3}
        return {"status": "ok", "stdout": stdin.replace("IN", "OUT"), "stderr": "",
                "exit_code": 0, "time_ms": 3}
    job = claim_job(db)
    process_job(db, job, runner)


def test_login_required(client_for, problem):
    anon = client_for(None)
    assert anon.post(f"/problems/{problem.id}/submissions",
                     json={"language": "python", "code": "print(1)"}).status_code == 401
    assert anon.get("/submissions").status_code == 401


def test_student_submits_and_sees_verdict(client_for, make_user, problem, db):
    make_user("s1@example.com")
    c = client_for("s1@example.com")
    r = c.post(f"/problems/{problem.id}/submissions", json={"language": "python", "code": "print(1)"})
    assert r.status_code == 202 and r.json()["status"] == "queued"
    assert r.json()["verdict"] is None
    judge_everything(db)
    body = c.get(f"/submissions/{r.json()['id']}").json()
    assert body["status"] == "finished" and body["verdict"] == "accepted"
    assert (body["passed_count"], body["total_count"]) == (10, 10)


def test_only_one_active_submission_per_problem(client_for, make_user, problem):
    make_user("s1@example.com")
    c = client_for("s1@example.com")
    payload = {"language": "python", "code": "print(1)"}
    assert c.post(f"/problems/{problem.id}/submissions", json=payload).status_code == 202
    assert c.post(f"/problems/{problem.id}/submissions", json=payload).status_code == 409


def test_can_submit_again_after_finished(client_for, make_user, problem, db):
    make_user("s1@example.com")
    c = client_for("s1@example.com")
    payload = {"language": "python", "code": "print(1)"}
    c.post(f"/problems/{problem.id}/submissions", json=payload)
    judge_everything(db)
    assert c.post(f"/problems/{problem.id}/submissions", json=payload).status_code == 202


def test_validation(client_for, make_user, problem):
    make_user("s1@example.com")
    c = client_for("s1@example.com")
    url = f"/problems/{problem.id}/submissions"
    assert c.post(url, json={"language": "cobol", "code": "x"}).status_code == 422
    assert c.post(url, json={"language": "python", "code": ""}).status_code == 422
    assert c.post(url, json={"language": "python", "code": "x" * 70_000}).status_code == 422
    assert c.post("/problems/9999/submissions",
                  json={"language": "python", "code": "x"}).status_code == 404


def test_student_cannot_read_another_students_submission(client_for, make_user, problem):
    make_user("s1@example.com")
    make_user("s2@example.com")
    c1, c2 = client_for("s1@example.com"), client_for("s2@example.com")
    sub_id = c1.post(f"/problems/{problem.id}/submissions",
                     json={"language": "python", "code": "secret_code()"}).json()["id"]
    assert c2.get(f"/submissions/{sub_id}").status_code == 404
    assert c2.get("/submissions").json() == []


def test_student_cannot_use_staff_endpoints(client_for, make_user, problem):
    make_user("s1@example.com")
    c = client_for("s1@example.com")
    assert c.get("/staff/submissions").status_code == 403
    assert c.get("/staff/submissions/1").status_code == 403
    assert c.post("/staff/submissions/1/rejudge").status_code == 403


def test_teacher_sees_code_and_per_test_details(client_for, make_user, problem, db):
    make_user("s1@example.com")
    make_user("t1@example.com", "teacher")
    student, teacher = client_for("s1@example.com"), client_for("t1@example.com")
    sub_id = student.post(f"/problems/{problem.id}/submissions",
                          json={"language": "python", "code": "my_solution()"}).json()["id"]
    judge_everything(db)
    body = teacher.get(f"/staff/submissions/{sub_id}").json()
    assert body["code"] == "my_solution()" and len(body["results"]) == 10


def test_rejudge(client_for, make_user, problem, db):
    make_user("s1@example.com")
    make_user("t1@example.com", "teacher")
    student, teacher = client_for("s1@example.com"), client_for("t1@example.com")
    sub_id = student.post(f"/problems/{problem.id}/submissions",
                          json={"language": "python", "code": "x"}).json()["id"]
    judge_everything(db)
    assert teacher.post(f"/staff/submissions/{sub_id}/rejudge").json()["status"] == "queued"
    judge_everything(db)
    db.expire_all()
    assert db.get(Submission, sub_id).status == "finished"


def test_hidden_test_data_never_reaches_a_student(client_for, make_user, problem, db):
    """The leak test. Every student-accessible response is searched for hidden data,
    including a failing run whose error message contains the hidden input."""
    make_user("s1@example.com")
    c = client_for("s1@example.com")
    sub_id = c.post(f"/problems/{problem.id}/submissions",
                    json={"language": "python", "code": "crash()"}).json()["id"]
    judge_everything(db, wrong_on_hidden=True)

    responses = [
        c.get("/problems"), c.get(f"/problems/{problem.id}"), c.get("/submissions"),
        c.get(f"/submissions/{sub_id}"), c.get(f"/submissions?problem_id={problem.id}"),
        c.get("/problems/9999"), c.get("/submissions/9999"), c.get("/staff/problems/1"),
        c.get("/auth/me"),
    ]
    text = " ".join(r.text for r in responses)
    for secret in HIDDEN_INPUTS + HIDDEN_OUTPUTS:
        assert secret not in text, f"LEAK: {secret}"
    body = c.get(f"/submissions/{sub_id}").json()
    assert body["verdict"] == "runtime_error" and body["passed_count"] == 2  # 2 public passed
    assert body["error_message"] is None  # failures were on hidden tests only
    # the public part of the problem is visible, as it should be
    assert "PUBLIC_IN_0" in c.get(f"/problems/{problem.id}").text
