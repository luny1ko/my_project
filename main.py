from fastapi import FastAPI, Request, Form, Response, Cookie, Depends
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
import psycopg2
import uvicorn
from psycopg2.extras import RealDictCursor
import datetime
from typing import Optional

app = FastAPI()

# Подключаем шаблоны и статику (для картинок)
templates = Jinja2Templates(directory="templates")
# Картинка logo.png должна лежать в той же папке, где main.py
# Мы "монтируем" текущую папку как /static, чтобы брать оттуда logo.png
app.mount("/static", StaticFiles(directory="."), name="static")

# --- Настройки БД ---
DB_CONFIG = {
    "host": "localhost",
    "database": "KR1",
    "user": "postgres",
    "password": "1234",  # <-- ПАРОЛЬ СЮДА
    "port": "5432"
}


def get_db_connection():
    conn = psycopg2.connect(**DB_CONFIG, cursor_factory=RealDictCursor)
    return conn


# --- Роуты (Страницы) ---

@app.get("/")
def read_root():
    return RedirectResponse(url="/login")


# 1. Страница входа (GET)
@app.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


# 1. Обработка входа (POST)
@app.post("/login")
def login_handle(
        request: Request,
        response: Response,
        login: str = Form(...),
        password: str = Form(...)
):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # Ищем пользователя
            cursor.execute('SELECT "Id", "Password", "FirstName" FROM "Employee" WHERE "Login" = %s', (login,))
            user = cursor.fetchone()

            if not user:
                return templates.TemplateResponse("login.html", {"request": request, "error": "Пользователь не найден"})

            if user['Password'] != password:
                return templates.TemplateResponse("login.html", {"request": request, "error": "Неверный пароль"})

            # Если всё ок, переходим к заказам
            # Устанавливаем куку, чтобы запомнить вход (простой вариант)
            redirect = RedirectResponse(url="/orders", status_code=303)
            redirect.set_cookie(key="user_id", value=str(user['Id']))
            return redirect
    finally:
        conn.close()


# 2. Список заказов (Главная страница)
@app.get("/orders")
def orders_page(request: Request, user_id: Optional[str] = Cookie(None)):
    if not user_id: return RedirectResponse(url="/login")

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            today = datetime.date.today()
            # Запрос: Сотрудники + кол-во заказов на сегодня
            query = """
                SELECT e."Id", e."LastName", e."FirstName", p."Name" as "PositionName", COUNT(o."Id") as "OrderCount"
                FROM "Employee" e
                JOIN "Position" p ON e."PositionId" = p."Id"
                LEFT JOIN "Order" o ON e."Id" = o."EmployeeId" AND o."Date" = %s
                GROUP BY e."Id", e."LastName", e."FirstName", p."Name"
                ORDER BY e."LastName"
            """
            cursor.execute(query, (today,))
            employees = cursor.fetchall()

            return templates.TemplateResponse("orders.html", {
                "request": request,
                "employees": employees
            })
    finally:
        conn.close()


# 3. Детали (Записи конкретного сотрудника)
@app.get("/orders/{emp_id}")
def details_page(request: Request, emp_id: int, user_id: Optional[str] = Cookie(None)):
    if not user_id: return RedirectResponse(url="/login")

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            today = datetime.date.today()
            query = """
                SELECT o."Date", c."LastName" || ' ' || c."FirstName" as "ClientName", s."Name" as "ServiceName"
                FROM "Order" o
                JOIN "Client" c ON o."ClientId" = c."Id"
                JOIN "OrderService" os ON o."Id" = os."OrderId"
                JOIN "Service" s ON os."ServiceId" = s."Id"
                WHERE o."EmployeeId" = %s AND o."Date" = %s
            """
            cursor.execute(query, (emp_id, today))
            orders = cursor.fetchall()

            return templates.TemplateResponse("details.html", {
                "request": request,
                "orders": orders,
                "today": today
            })
    finally:
        conn.close()


# 4. Страница создания заявки (GET - показать форму)
@app.get("/create_order")
def create_order_page(request: Request, user_id: Optional[str] = Cookie(None)):
    if not user_id: return RedirectResponse(url="/login")

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # Получаем списки для выпадающих меню
            cursor.execute('SELECT "Id", "LastName", "FirstName" FROM "Client"')
            clients = cursor.fetchall()

            cursor.execute('SELECT "Id", "Name", "Price" FROM "Service"')
            services = cursor.fetchall()

            cursor.execute('SELECT "Id", "LastName", "FirstName" FROM "Employee"')
            employees = cursor.fetchall()

            return templates.TemplateResponse("create_order.html", {
                "request": request,
                "clients": clients,
                "services": services,
                "employees": employees,
                "today": datetime.date.today()
            })
    finally:
        conn.close()


# 4. Обработка создания заявки (POST)
@app.post("/create_order")
def create_order_handle(
        client_id: int = Form(...),
        service_id: int = Form(...),
        employee_id: int = Form(...),
        date_str: str = Form(...),
        user_id: Optional[str] = Cookie(None)
):
    if not user_id: return RedirectResponse(url="/login")

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # 1. Создаем заказ
            cursor.execute(
                'INSERT INTO "Order" ("ClientId", "Date", "EmployeeId", "Accepted") VALUES (%s, %s, %s, %s) RETURNING "Id"',
                (client_id, date_str, employee_id, True)
            )
            new_order_id = cursor.fetchone()['Id']

            # 2. Добавляем услугу
            cursor.execute(
                'INSERT INTO "OrderService" ("OrderId", "ServiceId") VALUES (%s, %s)',
                (new_order_id, service_id)
            )
            conn.commit()

        return RedirectResponse(url="/orders", status_code=303)
    except Exception as e:
        print(e)
        conn.rollback()
        return "Ошибка создания заказа"
    finally:
        conn.close()