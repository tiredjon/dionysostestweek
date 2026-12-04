# Схемы (Pydantic) описывают, какой JSON приходит в API и какой уходит.
# Модели (models.py) — это таблицы в базе, а схемы — "контракт" HTTP API.
# FastAPI сам проверяет входящий JSON по схеме и, если что-то не так,
# возвращает 422 с описанием ошибки. Нам не нужно писать эти проверки руками.

from pydantic import BaseModel, ConfigDict, Field


class ProductCreate(BaseModel):
    """Тело запроса POST /products: {"sku": "A-100", "name": "Кружка белая"}."""

    # min_length=1 — запрещаем пустые строки. Без этого "" прошла бы проверку.
    sku: str = Field(min_length=1)
    name: str = Field(min_length=1)


class ProductOut(BaseModel):
    """Как товар выглядит в ответе: {"sku": ..., "name": ..., "qty": ...}.
    Технический id наружу не отдаём — клиенту он не нужен, он работает по sku."""

    # from_attributes=True разрешает собирать схему прямо из ORM-объекта Product
    # (читать product.sku, product.name...), а не только из словаря.
    model_config = ConfigDict(from_attributes=True)

    sku: str
    name: str
    qty: int
