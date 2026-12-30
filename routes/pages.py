from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session
from database import get_session
from models import User, Lesson

router = APIRouter()
templates = Jinja2Templates(directory="templates")


def page(request: Request, name: str, session: Session, need_admin=False, **data):
    user_id = request.session.get("user_id")
    user = session.get(User, user_id) if user_id else None
    if name not in ("login.html", "register.html") and not user:
        return RedirectResponse("/login")
    if need_admin and user.role != "admin":
        return RedirectResponse("/")
    return templates.TemplateResponse(request, name, {"user": user, **data})


@router.get("/")
def index(request: Request, session: Session = Depends(get_session)):
    return page(request, "index.html", session)


@router.get("/login")
def login_page(request: Request, session: Session = Depends(get_session)):
    return page(request, "login.html", session)


@router.get("/register")
def register_page(request: Request, session: Session = Depends(get_session)):
    return page(request, "register.html", session)


@router.get("/lesson/{lesson_id}")
def lesson_page(lesson_id: int, request: Request, session: Session = Depends(get_session)):
    return page(request, "lesson.html", session, lesson=session.get(Lesson, lesson_id))


@router.get("/interview")
def interview_page(request: Request, session: Session = Depends(get_session)):
    return page(request, "interview.html", session)


@router.get("/interview/{interview_id}")
def interview_run(interview_id: int, request: Request, session: Session = Depends(get_session)):
    return page(request, "run.html", session, interview_id=interview_id)


@router.get("/report/{interview_id}")
def report_page(interview_id: int, request: Request, session: Session = Depends(get_session)):
    return page(request, "report.html", session, interview_id=interview_id)


@router.get("/admin")
def admin_page(request: Request, session: Session = Depends(get_session)):
    return page(request, "admin.html", session, need_admin=True)
