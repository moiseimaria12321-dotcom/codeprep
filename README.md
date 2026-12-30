# CodePrep — обучение Python + вопросы для собеседования

FastAPI + SQLModel + SQLite + Jinja2 (то, что проходили на практиках 2–7).

## Запуск
```
cd ~/codeprep
source venv/bin/activate        
python main.py
```
- Сайт: http://127.0.0.1:8000
- Swagger: http://127.0.0.1:8000/docs
- База: файл `codeprep.db` (создаётся и заполняется при первом запуске)
- Администратор: `admin@codeprep.ru` / `admin123`

## Посмотреть базу
```
sqlite3 codeprep.db "SELECT id, text, status FROM question ORDER BY id DESC LIMIT 17;"
```
## Админ пароль и почта
```
{
  "email": "admin@codeprep.ru",
  "password": "admin123"
}
```
## Post questions
```
{
  "text": "Что выведет print(bool(''))",
  "options": ["True", "False", "None", "Ошибку"],
  "correct": 1,
  "topic": "Типы данных",
  "level": "junior",
  "explanation": "Пустая строка считается ложью."
}
```