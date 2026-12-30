from contextlib import asynccontextmanager
from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware
import uvicorn
from database import create_db
from routes import api, pages


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db()                      # при запуске создаём таблицы (и заполняем, если пусто)
    yield


app = FastAPI(title="CodePrep", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key="codeprep-учебный-ключ")
app.include_router(api.router)
app.include_router(pages.router)

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
