from datetime import timedelta

from app import worker
from app.models import Submission
from app.worker import claim_job, now, process_job


def echo_runner(language, code, stdin, tl, ml):
    """Fake runner: prints the input back, so 'expected = input' tests pass."""
    return {"status": "ok", "stdout": stdin.replace("IN", "OUT"), "stderr": "",
            "exit_code": 0, "time_ms": 5}


def broken_runner(*args):
    raise ConnectionError("runner down")


def add_submission(db, user, problem):
    sub = Submission(user_id=user.id, problem_id=problem.id, language="python", code="print(1)")
    db.add(sub)
    db.commit()
    return sub


def test_empty_queue(db):
    assert claim_job(db) is None


def test_full_flow_queued_running_finished(db, make_user, problem):
    student = make_user("s1@example.com")
    sub = add_submission(db, student, problem)

    job_id = claim_job(db)
    assert job_id == sub.id
    db.refresh(sub)
    assert sub.status == "running" and sub.attempts == 1
    assert claim_job(db) is None  # nobody else can take a running job

    def runner(language, code, stdin, tl, ml):
        return {"status": "ok", "stdout": stdin.replace("IN", "OUT"), "stderr": "",
                "exit_code": 0, "time_ms": 5}
    process_job(db, job_id, runner)
    db.refresh(sub)
    assert sub.status == "finished" and sub.verdict == "accepted"
    assert (sub.passed_count, sub.total_count, sub.score) == (10, 10, 100.0)
    assert len(sub.results) == 10


def test_internal_error_is_retried_then_given_up(db, make_user, problem):
    sub = add_submission(db, make_user("s2@example.com"), problem)
    for attempt in range(1, worker.MAX_ATTEMPTS + 1):
        job_id = claim_job(db)
        assert job_id == sub.id
        process_job(db, job_id, broken_runner)
        db.refresh(sub)
        if attempt < worker.MAX_ATTEMPTS:
            assert sub.status == "queued"  # retried, not blamed on the student
    assert sub.status == "finished" and sub.verdict == "internal_error"


def test_stuck_job_is_recovered(db, make_user, problem):
    sub = add_submission(db, make_user("s3@example.com"), problem)
    claim_job(db)  # a worker takes it... and then "dies"
    sub.locked_at = now() - timedelta(seconds=worker.STUCK_SECONDS + 10)
    db.commit()
    assert claim_job(db) == sub.id  # recovered and taken again
    db.refresh(sub)
    assert sub.attempts == 2


def test_jobs_are_taken_in_order(db, make_user, problem):
    a = add_submission(db, make_user("a@example.com"), problem)
    b = add_submission(db, make_user("b@example.com"), problem)
    assert claim_job(db) == a.id
    assert claim_job(db) == b.id
