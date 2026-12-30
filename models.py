from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, NaiveDatetime
from sqlmodel import SQLModel, Field, Column, JSON


# ---------- Таблицы БД ----------
class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    name: str
    password_hash: str
    role: str = "student"                      # student / admin


class Lesson(SQLModel, table=True):            # обучение
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    topic: str                                 # тема (общая для уроков и вопросов)
    content: str                               # текст урока (HTML)
    order_no: int


class Completion(SQLModel, table=True):        # какие уроки прошёл ученик
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    lesson_id: int = Field(foreign_key="lesson.id")


class Question(SQLModel, table=True):          # банк вопросов
    id: Optional[int] = Field(default=None, primary_key=True)
    text: str
    options: List[str] = Field(sa_column=Column(JSON))
    correct: int                               # номер верного варианта (с 0)
    topic: str
    level: str = "junior"                      # junior / middle
    explanation: str = ""
    status: str = "active"                     # active / archived


class Interview(SQLModel, table=True):         # сессия собеседования
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    level: str
    status: str = "in_progress"                # in_progress / finished
    score: int = 0
    max_score: int = 0
    started_at: NaiveDatetime = Field(default_factory=datetime.now)
    finished_at: Optional[NaiveDatetime] = None


class InterviewItem(SQLModel, table=True):     # вопрос внутри сессии и ответ на него
    id: Optional[int] = Field(default=None, primary_key=True)
    interview_id: int = Field(foreign_key="interview.id")
    question_id: int = Field(foreign_key="question.id")
    chosen: Optional[int] = None               # выбранный вариант
    is_correct: Optional[bool] = None


# ---------- Модели запросов (для Swagger) ----------
class RegisterIn(BaseModel):
    email: str
    name: str
    password: str


class LoginIn(BaseModel):
    email: str
    password: str


class QuestionIn(BaseModel):
    text: str
    options: List[str]
    correct: int
    topic: str
    level: str = "junior"
    explanation: str = ""


class QuestionUpdate(BaseModel):               # все поля необязательные (как EventUpdate)
    text: Optional[str] = None
    options: Optional[List[str]] = None
    correct: Optional[int] = None
    topic: Optional[str] = None
    level: Optional[str] = None
    explanation: Optional[str] = None
    status: Optional[str] = None


class StartIn(BaseModel):
    level: str = "junior"


class AnswerIn(BaseModel):
    question_id: int
    chosen: int
