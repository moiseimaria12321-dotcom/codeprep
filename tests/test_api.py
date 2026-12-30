"""Автотесты API CodePrep. Запуск из папки проекта: pytest -v
Тесты работают на чистой временной базе, файл codeprep.db не затрагивается."""
import os
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(tempfile.mkdtemp())          # SQLite создаст codeprep.db во временной папке

from fastapi.testclient import TestClient   # noqa: E402
from main import app                        # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:         # with -> запускается lifespan: create_db() + seed()
        yield c


@pytest.fixture(scope="module")
def admin(client):
    c = TestClient(app)
    c.__enter__()
    r = c.post("/api/login", json={"email": "admin@codeprep.ru", "password": "admin123"})
    assert r.status_code == 200
    yield c
    c.__exit__(None, None, None)


def test_register_and_duplicate(client):
    body = {"email": "anna@test.ru", "name": "Анна", "password": "123456"}
    assert client.post("/api/register", json=body).status_code == 201
    assert client.post("/api/register", json=body).status_code == 409


def test_register_validation(client):
    r = client.post("/api/register", json={"email": "bad", "name": "A", "password": "1"})
    assert r.status_code == 422


def test_lessons_require_login():
    with TestClient(app) as c:
        assert c.get("/api/lessons").status_code == 401


def test_login_wrong_password(client):
    r = client.post("/api/login", json={"email": "anna@test.ru", "password": "wrong"})
    assert r.status_code == 401


def test_student_flow():
    with TestClient(app) as c:
        c.post("/api/register", json={"email": "st@test.ru", "name": "St", "password": "123456"})
        r = c.post("/api/login", json={"email": "st@test.ru", "password": "123456"})
        assert r.status_code == 200 and r.json()["role"] == "student"

        # уроки: отметить, повторить, снять
        assert c.post("/api/lessons/1/complete").json()["percent"] == 17
        assert c.post("/api/lessons/1/complete").json()["percent"] == 17
        assert c.delete("/api/lessons/1/complete").json()["percent"] == 0
        assert c.delete("/api/lessons/1/complete").status_code == 404

        # Middle закрыт при 0% уроков
        assert c.post("/api/interviews", json={"level": "middle"}).status_code == 403

        # Junior: старт и повторный старт возвращают то же собеседование
        r = c.post("/api/interviews", json={"level": "junior"})
        assert r.status_code == 201
        iid = r.json()["id"]
        assert c.post("/api/interviews", json={"level": "junior"}).json()["id"] == iid

        # верных ответов в данных для страницы нет
        data = c.get(f"/api/interviews/{iid}").json()
        assert len(data["questions"]) == 5
        assert all("correct" not in q for q in data["questions"])

        # отчёт до завершения -> 409
        assert c.get(f"/api/interviews/{iid}/report").status_code == 409

        # ответить на 3 вопроса и завершить
        for q in data["questions"][:3]:
            assert c.post(f"/api/interviews/{iid}/answer",
                          json={"question_id": q["question_id"], "chosen": 0}).status_code == 200
        res = c.post(f"/api/interviews/{iid}/finish").json()
        assert res["max_score"] == 5
        rep = c.get(f"/api/interviews/{iid}/report")
        assert rep.status_code == 200

        # студент не может вызвать метод администратора
        assert c.get("/api/questions").status_code == 403


def test_admin_question_crud(admin):
    new = {"text": "Что выведет print(bool(''))", "options": ["True", "False", "None", "Ошибку"],
           "correct": 1, "topic": "Типы данных", "level": "junior", "explanation": "Пустая строка ложь."}
    r = admin.post("/api/questions", json=new)
    assert r.status_code == 201
    qid = r.json()["id"]

    bad = dict(new, correct=9)
    assert admin.post("/api/questions", json=bad).status_code == 422

    r = admin.patch(f"/api/questions/{qid}", json={"status": "archived"})
    assert r.status_code == 200 and r.json()["status"] == "archived"

    assert admin.delete(f"/api/questions/{qid}").status_code == 200
    assert admin.delete(f"/api/questions/{qid}").status_code == 404
    assert admin.patch("/api/questions/99999", json={"status": "active"}).status_code == 404
