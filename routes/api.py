import random
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session, select
from auth import hash_password, check_password, current_user, admin_only
from database import get_session
from models import *

router = APIRouter(prefix="/api")


# ================= Аккаунт (UC-1.1, UC-1.2) =================
@router.post("/register", status_code=201, tags=["Аккаунт"])
def register(data: RegisterIn, session: Session = Depends(get_session)):
    if "@" not in data.email or len(data.password) < 6:
        raise HTTPException(422, "Нужен корректный email и пароль от 6 символов")
    if session.exec(select(User).where(User.email == data.email)).first():
        raise HTTPException(409, "Этот email уже занят, войдите")
    user = User(email=data.email, name=data.name, password_hash=hash_password(data.password))
    session.add(user)
    session.commit()
    return {"message": "Регистрация прошла успешно"}


@router.post("/login", tags=["Аккаунт"])
def login(data: LoginIn, request: Request, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.email == data.email)).first()
    if not user or not check_password(data.password, user.password_hash):
        raise HTTPException(401, "Неверный email или пароль")
    request.session["user_id"] = user.id
    return {"message": "Вход выполнен", "name": user.name, "role": user.role}


@router.post("/logout", tags=["Аккаунт"])
def logout(request: Request):
    request.session.clear()
    return {"message": "Вы вышли"}


# ================= Обучение (UC-2.1, UC-2.3, UC-6.1) =================
def progress_percent(user: User, session: Session) -> int:
    total = len(session.exec(select(Lesson)).all())
    done = len(session.exec(select(Completion).where(Completion.user_id == user.id)).all())
    return round(done * 100 / total) if total else 0


@router.get("/lessons", tags=["Обучение"])
def lessons(user: User = Depends(current_user), session: Session = Depends(get_session)):
    done = {c.lesson_id for c in session.exec(select(Completion).where(Completion.user_id == user.id))}
    items = session.exec(select(Lesson).order_by(Lesson.order_no)).all()
    return {"percent": progress_percent(user, session),
            "lessons": [{"id": l.id, "title": l.title, "topic": l.topic, "done": l.id in done} for l in items]}


@router.post("/lessons/{lesson_id}/complete", tags=["Обучение"])
def complete(lesson_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    if not session.get(Lesson, lesson_id):
        raise HTTPException(404, "Урок не найден")
    exists = session.exec(select(Completion).where(Completion.user_id == user.id,
                                                   Completion.lesson_id == lesson_id)).first()
    if not exists:                                           # повторная отметка ничего не меняет
        session.add(Completion(user_id=user.id, lesson_id=lesson_id))
        session.commit()
    return {"percent": progress_percent(user, session)}


@router.delete("/lessons/{lesson_id}/complete", tags=["Обучение"])
def uncomplete(lesson_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    c = session.exec(select(Completion).where(Completion.user_id == user.id,
                                              Completion.lesson_id == lesson_id)).first()
    if not c:
        raise HTTPException(404, "Урок не был отмечен")
    session.delete(c)
    session.commit()
    return {"percent": progress_percent(user, session)}


# ================= Банк вопросов, администратор (UC-3.1, UC-3.4) =================
@router.get("/questions", tags=["Банк вопросов"])
def questions(admin: User = Depends(admin_only), session: Session = Depends(get_session)):
    return session.exec(select(Question)).all()


@router.post("/questions", status_code=201, tags=["Банк вопросов"])
def create_question(data: QuestionIn, admin: User = Depends(admin_only),
                    session: Session = Depends(get_session)):
    if not 0 <= data.correct < len(data.options) or len(data.options) < 2:
        raise HTTPException(422, "Нужно минимум 2 варианта и верный вариант среди них")
    q = Question(**data.model_dump())
    session.add(q)
    session.commit()
    session.refresh(q)
    return q


@router.patch("/questions/{question_id}", tags=["Банк вопросов"])
def update_question(question_id: int, data: QuestionUpdate, admin: User = Depends(admin_only),
                    session: Session = Depends(get_session)):
    q = session.get(Question, question_id)
    if not q:
        raise HTTPException(404, "Вопрос не найден")
    for key, value in data.model_dump(exclude_unset=True).items():   # только переданные поля
        setattr(q, key, value)
    if not 0 <= q.correct < len(q.options):
        raise HTTPException(422, "Верный вариант должен быть среди вариантов")
    session.add(q)
    session.commit()
    session.refresh(q)
    return q


@router.delete("/questions/{question_id}", tags=["Банк вопросов"])
def delete_question(question_id: int, admin: User = Depends(admin_only),
                    session: Session = Depends(get_session)):
    q = session.get(Question, question_id)
    if not q:
        raise HTTPException(404, "Вопрос не найден")
    if session.exec(select(InterviewItem).where(InterviewItem.question_id == question_id)).first():
        raise HTTPException(409, "Вопрос уже был в собеседованиях — отправьте его в архив (PATCH status=archived)")
    session.delete(q)
    session.commit()
    return {"message": "Вопрос удалён"}


# ================= Собеседование (UC-4.1 ... UC-4.5) =================
QUESTIONS_PER_INTERVIEW = 5


def get_my_interview(interview_id: int, user: User, session: Session) -> Interview:
    iv = session.get(Interview, interview_id)
    if not iv:
        raise HTTPException(404, "Собеседование не найдено")
    if iv.user_id != user.id:
        raise HTTPException(403, "Это чужое собеседование")
    return iv


@router.post("/interviews", status_code=201, tags=["Собеседование"])
def start_interview(data: StartIn, user: User = Depends(current_user),
                    session: Session = Depends(get_session)):
    # есть незавершённое -> продолжаем его
    old = session.exec(select(Interview).where(Interview.user_id == user.id,
                                               Interview.status == "in_progress")).first()
    if old:
        return {"id": old.id, "message": "Продолжаем незавершённое собеседование"}
    # уровень Middle открывается после 80% уроков
    if data.level == "middle" and progress_percent(user, session) < 80:
        raise HTTPException(403, "Middle открывается после прохождения 80% уроков")
    pool = session.exec(select(Question).where(Question.status == "active",
                                               Question.level == data.level)).all()
    if not pool:
        raise HTTPException(404, "Нет вопросов этого уровня")
    chosen = random.sample(pool, min(QUESTIONS_PER_INTERVIEW, len(pool)))
    iv = Interview(user_id=user.id, level=data.level, max_score=len(chosen))
    session.add(iv)
    session.commit()
    session.refresh(iv)
    for q in chosen:
        session.add(InterviewItem(interview_id=iv.id, question_id=q.id))
    session.commit()
    return {"id": iv.id, "message": "Собеседование начато"}


@router.get("/interviews/{interview_id}", tags=["Собеседование"])
def interview_questions(interview_id: int, user: User = Depends(current_user),
                        session: Session = Depends(get_session)):
    iv = get_my_interview(interview_id, user, session)
    items = session.exec(select(InterviewItem).where(InterviewItem.interview_id == iv.id)).all()
    out = []
    for it in items:                                          # верный ответ клиенту не отдаём
        q = session.get(Question, it.question_id)
        out.append({"question_id": q.id, "text": q.text, "options": q.options, "chosen": it.chosen})
    return {"id": iv.id, "level": iv.level, "status": iv.status, "questions": out}


@router.post("/interviews/{interview_id}/answer", tags=["Собеседование"])
def answer(interview_id: int, data: AnswerIn, user: User = Depends(current_user),
           session: Session = Depends(get_session)):
    iv = get_my_interview(interview_id, user, session)
    if iv.status != "in_progress":
        raise HTTPException(409, "Собеседование уже завершено")
    it = session.exec(select(InterviewItem).where(InterviewItem.interview_id == iv.id,
                                                  InterviewItem.question_id == data.question_id)).first()
    if not it:
        raise HTTPException(404, "Такого вопроса нет в этом собеседовании")
    it.chosen = data.chosen                                   # смена ответа -> сохраняется последний
    session.add(it)
    session.commit()
    return {"message": "Ответ сохранён"}


@router.post("/interviews/{interview_id}/finish", tags=["Собеседование"])
def finish(interview_id: int, user: User = Depends(current_user),
           session: Session = Depends(get_session)):
    iv = get_my_interview(interview_id, user, session)
    if iv.status == "finished":
        return {"score": iv.score, "max_score": iv.max_score}
    score = 0
    for it in session.exec(select(InterviewItem).where(InterviewItem.interview_id == iv.id)):
        q = session.get(Question, it.question_id)
        it.is_correct = (it.chosen == q.correct)              # неотвеченные = неверно
        score += it.is_correct
        session.add(it)
    iv.score, iv.status, iv.finished_at = score, "finished", datetime.now()
    session.add(iv)
    session.commit()
    return {"score": iv.score, "max_score": iv.max_score}


@router.get("/interviews/{interview_id}/report", tags=["Собеседование"])
def report(interview_id: int, user: User = Depends(current_user),
           session: Session = Depends(get_session)):
    iv = get_my_interview(interview_id, user, session)
    if iv.status != "finished":
        raise HTTPException(409, "Сначала завершите собеседование")
    topics, items = {}, []
    for it in session.exec(select(InterviewItem).where(InterviewItem.interview_id == iv.id)):
        q = session.get(Question, it.question_id)
        t = topics.setdefault(q.topic, [0, 0])
        t[0] += 1 if it.is_correct else 0
        t[1] += 1
        items.append({"text": q.text, "options": q.options, "chosen": it.chosen,
                      "correct": q.correct, "is_correct": it.is_correct, "explanation": q.explanation})
    by_topic = [{"topic": k, "percent": round(v[0] * 100 / v[1])} for k, v in topics.items()]
    weak = [t["topic"] for t in by_topic if t["percent"] < 60]          # слабая тема < 60%
    recommend = session.exec(select(Lesson).where(Lesson.topic.in_(weak))).all() if weak else []
    return {"score": iv.score, "max_score": iv.max_score, "topics": by_topic, "items": items,
            "recommend": [{"id": l.id, "title": l.title} for l in recommend]}


@router.get("/interviews", tags=["Собеседование"])
def history(user: User = Depends(current_user), session: Session = Depends(get_session)):
    rows = session.exec(select(Interview).where(Interview.user_id == user.id).order_by(Interview.id.desc()))
    return [{"id": i.id, "level": i.level, "status": i.status, "score": i.score,
             "max_score": i.max_score, "started_at": i.started_at} for i in rows]
