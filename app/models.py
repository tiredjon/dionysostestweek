# Модели — это описание таблиц базы в виде Python-классов (ORM).
# Один класс = одна таблица, одно поле класса = одна колонка.

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Product(Base):
    """Товар на складе."""

    __tablename__ = "products"

    # Ограничение на уровне самой базы: остаток не может быть отрицательным.
    # Основная проверка будет в коде (с понятным текстом ошибки),
    # а это — страховка: даже при баге в коде база не даст записать минус.
    __table_args__ = (CheckConstraint("qty >= 0", name="qty_not_negative"),)

    # Mapped[int] — тип колонки берётся из аннотации (int -> INTEGER, str -> VARCHAR).
    # Технический id — первичный ключ. Артикул (sku) — бизнес-идентификатор,
    # по нему работает API, поэтому делаем его уникальным и с индексом (быстрый поиск).
    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(unique=True, index=True)
    name: Mapped[str]
    # Остаток. default=0 — у нового товара остаток 0 (требование задания).
    qty: Mapped[int] = mapped_column(default=0)
