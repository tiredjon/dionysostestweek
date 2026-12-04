# Точка входа: здесь создаётся приложение FastAPI и описаны эндпоинты.
# Запуск: uv run uvicorn app.main:app --reload
# Автодокументация (можно тыкать запросы в браузере): http://127.0.0.1:8000/docs

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.models import Product
from app.schemas import ProductCreate, ProductOut

# Создаём таблицы, если их ещё нет (уже существующие не трогает).
# Для тестового задания этого хватает; в реальном проекте для изменения
# структуры базы используют миграции (например, Alembic).
Base.metadata.create_all(engine)

app = FastAPI(title="Warehouse API")


# status_code=201 — "Created": стандартный код ответа, когда что-то создали.
# response_model=ProductOut — FastAPI превратит возвращённый объект в JSON по этой схеме.
@app.post("/products", status_code=201, response_model=ProductOut)
def create_product(data: ProductCreate, db: Session = Depends(get_db)):
    # data — уже проверенное тело запроса (FastAPI разобрал JSON по схеме ProductCreate).
    # db — сессия базы; Depends(get_db) говорит FastAPI: "вызови get_db и передай результат".

    # Артикул должен быть уникальным. Проверяем заранее, чтобы вернуть понятную ошибку.
    # 409 Conflict — запрос корректный, но конфликтует с текущим состоянием данных.
    if db.scalar(select(Product).where(Product.sku == data.sku)):
        raise HTTPException(409, f"Товар с артикулом '{data.sku}' уже существует")

    product = Product(sku=data.sku, name=data.name)  # qty = 0 по умолчанию (см. модель)
    db.add(product)  # помечаем объект для сохранения
    db.commit()  # реально записываем в базу
    db.refresh(product)  # перечитываем из базы, чтобы получить заполненные поля (id, qty)
    return product


# list[ProductOut] — ответ будет JSON-массивом товаров.
@app.get("/products", response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db)):
    # select(Product) — SQL "SELECT * FROM products", сортируем по id (порядок создания).
    # db.scalars(...) возвращает сами объекты Product, а .all() собирает их в список.
    return db.scalars(select(Product).order_by(Product.id)).all()
