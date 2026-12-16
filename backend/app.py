import os
import sqlite3
import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from passlib.context import CryptContext
import jwt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)

# Настройки из переменных окружения (с дефолтами для локального запуска)
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "expenses.db"))
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = int(os.environ.get("TOKEN_EXPIRE_HOURS", "24"))

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

app = FastAPI(title="Мои расходы API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            amount REAL NOT NULL CHECK (amount > 0),
            date TEXT NOT NULL,
            comment TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)

    categories = [
        ("food", "Продукты"),
        ("transport", "Транспорт"),
        ("cafe", "Кафе"),
        ("health", "Здоровье"),
        ("fun", "Развлечения"),
        ("subs", "Подписки"),
        ("edu", "Образование"),
        ("home", "Для дома"),
        ("sport", "Спорт"),
        ("clothes", "Одежда"),
        ("gifts", "Подарки"),
    ]
    cur.executemany(
        "INSERT OR IGNORE INTO categories (code, title) VALUES (?, ?)",
        categories,
    )

    cur.execute("SELECT id FROM users WHERE username = ?", ("test",))
    if cur.fetchone() is None:
        password_hash = pwd_context.hash("test1234")
        cur.execute(
            "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            ("test", "test@example.com", password_hash, datetime.datetime.now().isoformat()),
        )

    cur.execute("SELECT id FROM users WHERE username = ?", ("test",))
    test_user_id = cur.fetchone()["id"]

    cur.execute("SELECT COUNT(*) AS cnt FROM expenses WHERE user_id = ?", (test_user_id,))
    if cur.fetchone()["cnt"] == 0:
        cur.execute("SELECT id, code FROM categories ORDER BY id")
        cat_map = {row["code"]: row["id"] for row in cur.fetchall()}

        sample_expenses = [
            ("food", "Продукты на неделю", 1240, "2025-03-15", "Закупка на неделю"),
            ("transport", "Проездной на месяц", 2500, "2025-03-14", "Метро и автобус"),
            ("cafe", "Кофе в кафе", 320, "2025-03-14", "Утренний кофе"),
            ("subs", "Подписка на облако", 299, "2025-03-13", "Облачное хранилище"),
            ("health", "Витамины", 780, "2025-03-12", "Аптека"),
            ("fun", "Билет в кино", 650, "2025-03-11", "Премьера"),
            ("transport", "Такси до дома", 410, "2025-03-10", "Поздний вечер"),
            ("edu", "Учебник по программированию", 1900, "2025-03-09", "Курс"),
            ("home", "Бытовые средства", 540, "2025-03-07", "Чистящее средство"),
            ("sport", "Абонемент в зал", 3200, "2025-03-06", "Месяц"),
            ("clothes", "Футболка на лето", 1100, "2025-03-05", "Хлопок"),
            ("gifts", "Подарок другу", 1500, "2025-03-04", "День рождения"),
            ("food", "Фрукты и овощи", 860, "2025-03-03", "Рынок"),
            ("cafe", "Пицца на ужин", 890, "2025-03-02", "Доставка"),
            ("health", "Стоматолог", 4500, "2025-03-01", "Профилактика"),
        ]
        for code, title, amount, date, comment in sample_expenses:
            cur.execute(
                """
                INSERT INTO expenses (user_id, category_id, title, amount, date, comment)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (test_user_id, cat_map[code], title, amount, date, comment),
            )

    conn.commit()
    conn.close()


init_db()


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


class ExpenseCreate(BaseModel):
    title: str
    amount: float
    category_code: str
    date: str
    comment: Optional[str] = ""


def create_token(user_id: int, username: str) -> str:
    payload = {
        "sub": str(user_id),
        "username": username,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Требуется авторизация")
    token = authorization.split(" ")[1]
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Неверный или просроченный токен")
    return {"id": int(payload["sub"]), "username": payload["username"]}


@app.post("/api/register")
def register(data: RegisterRequest):
    if len(data.username.strip()) < 2:
        raise HTTPException(status_code=400, detail="Имя пользователя слишком короткое")
    if len(data.password) < 6:
        raise HTTPException(status_code=400, detail="Пароль должен быть не менее 6 символов")
    if "@" not in data.email:
        raise HTTPException(status_code=400, detail="Некорректный email")

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE username = ? OR email = ?", (data.username, data.email))
    if cur.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Пользователь уже существует")

    password_hash = pwd_context.hash(data.password)
    cur.execute(
        "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (data.username, data.email, password_hash, datetime.datetime.now().isoformat()),
    )
    conn.commit()
    user_id = cur.lastrowid
    conn.close()

    token = create_token(user_id, data.username)
    return {"token": token, "username": data.username}


@app.post("/api/login")
def login(data: LoginRequest):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, username, password_hash FROM users WHERE username = ?", (data.username,))
    user = cur.fetchone()
    conn.close()

    if user is None or not pwd_context.verify(data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Неверное имя пользователя или пароль")

    token = create_token(user["id"], user["username"])
    return {"token": token, "username": user["username"]}


@app.get("/api/categories")
def get_categories():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, code, title FROM categories ORDER BY id")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


@app.get("/api/expenses")
def get_expenses(
    category: Optional[str] = None,
    sort: Optional[str] = "date_desc",
    current_user: dict = Depends(get_current_user),
):
    conn = get_db()
    cur = conn.cursor()

    query = """
        SELECT e.id, e.title, e.amount, e.date, e.comment,
               c.code AS category_code, c.title AS category_title
        FROM expenses e
        JOIN categories c ON c.id = e.category_id
        WHERE e.user_id = ?
    """
    params = [current_user["id"]]

    if category:
        query += " AND c.code = ?"
        params.append(category)

    if sort == "sum_desc":
        query += " ORDER BY e.amount DESC"
    elif sort == "sum_asc":
        query += " ORDER BY e.amount ASC"
    else:
        query += " ORDER BY e.date DESC"

    cur.execute(query, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


@app.get("/api/expenses/{expense_id}")
def get_expense(expense_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT e.id, e.title, e.amount, e.date, e.comment,
               c.code AS category_code, c.title AS category_title
        FROM expenses e
        JOIN categories c ON c.id = e.category_id
        WHERE e.id = ? AND e.user_id = ?
        """,
        (expense_id, current_user["id"]),
    )
    row = cur.fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    return dict(row)


@app.post("/api/expenses", status_code=201)
def create_expense(data: ExpenseCreate, current_user: dict = Depends(get_current_user)):
    if len(data.title.strip()) < 2:
        raise HTTPException(status_code=400, detail="Название слишком короткое")
    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="Сумма должна быть больше нуля")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT id FROM categories WHERE code = ?", (data.category_code,))
    cat = cur.fetchone()
    if cat is None:
        conn.close()
        raise HTTPException(status_code=400, detail="Неизвестная категория")

    cur.execute(
        """
        INSERT INTO expenses (user_id, category_id, title, amount, date, comment)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (current_user["id"], cat["id"], data.title.strip(), data.amount, data.date, data.comment or ""),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return {"id": new_id, "message": "Запись создана"}


@app.get("/api/me")
def get_me(current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, username, email, created_at FROM users WHERE id = ?", (current_user["id"],))
    user = cur.fetchone()
    conn.close()
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return dict(user)


app.mount("/css", StaticFiles(directory=os.path.join(PROJECT_DIR, "css")), name="css")
app.mount("/js", StaticFiles(directory=os.path.join(PROJECT_DIR, "js")), name="js")
app.mount("/img", StaticFiles(directory=os.path.join(PROJECT_DIR, "img")), name="img")


@app.get("/")
def index_page():
    return FileResponse(os.path.join(PROJECT_DIR, "index.html"))


@app.get("/index.html")
def index_html_page():
    return FileResponse(os.path.join(PROJECT_DIR, "index.html"))


@app.get("/catalog.html")
def catalog_page():
    return FileResponse(os.path.join(PROJECT_DIR, "catalog.html"))


@app.get("/item.html")
def item_page():
    return FileResponse(os.path.join(PROJECT_DIR, "item.html"))


@app.get("/add.html")
def add_page():
    return FileResponse(os.path.join(PROJECT_DIR, "add.html"))


@app.get("/contacts.html")
def contacts_page():
    return FileResponse(os.path.join(PROJECT_DIR, "contacts.html"))


@app.get("/login.html")
def login_page():
    return FileResponse(os.path.join(PROJECT_DIR, "login.html"))


@app.get("/register.html")
def register_page():
    return FileResponse(os.path.join(PROJECT_DIR, "register.html"))


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)