from sqlmodel import SQLModel, create_engine, Session, select

engine = create_engine("sqlite:///codeprep.db", echo=False,
                       connect_args={"check_same_thread": False})


def get_session():
    with Session(engine) as session:
        yield session


def create_db():
    import models                                      # чтобы таблицы попали в metadata
    from seed import seed
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)                                  # дозаполняем, если чего-то нет
