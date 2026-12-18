import os

# Safe defaults, so tests also run outside Docker. Inside Docker the real values are used.
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost:5432/test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-test-secret-key-0123456789")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Problem, ProblemTestCase, User
from app.security import hash_password

HIDDEN_INPUTS = [f"HIDDEN_INPUT_{i}" for i in range(8)]
HIDDEN_OUTPUTS = [f"HIDDEN_OUTPUT_{i}" for i in range(8)]


@pytest.fixture()
def session_factory():
    """A fresh in-memory database for every test. Tests never touch the real database."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False)


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def make_user(db):
    def _make(email, role="student", password="password123"):
        user = User(email=email, password_hash=hash_password(password),
                    full_name=email.split("@")[0], role=role)
        db.add(user)
        db.commit()
        return user
    return _make


@pytest.fixture()
def client_for(session_factory):
    """client_for(email) gives a logged-in client. Each client has its own cookies."""
    def override():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override
    clients = []

    def _client(email, password="password123"):
        c = TestClient(app)
        if email:
            assert c.post("/auth/login", json={"email": email, "password": password}).status_code == 200
        clients.append(c)
        return c

    yield _client
    app.dependency_overrides.clear()


@pytest.fixture()
def problem(db, make_user):
    teacher = make_user("author@example.com", "teacher")
    p = Problem(title="Echo", statement="Print the input.", status="published",
                created_by=teacher.id, marks=100)
    db.add(p)
    db.flush()
    for i in range(2):
        db.add(ProblemTestCase(problem_id=p.id, input_data=f"PUBLIC_IN_{i}\n",
                               expected_output=f"PUBLIC_OUT_{i}\n", is_public=True))
    for i in range(8):
        db.add(ProblemTestCase(problem_id=p.id, input_data=HIDDEN_INPUTS[i] + "\n",
                               expected_output=HIDDEN_OUTPUTS[i] + "\n", is_public=False))
    db.commit()
    return p
