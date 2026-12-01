# Подключение к базе данных.
# Берём SQLite: база — это обычный файл на диске (warehouse.db),
# отдельный сервер не нужен, а данные переживают перезапуск приложения.

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Строка подключения: "sqlite:///" + путь к файлу.
# "./warehouse.db" — файл появится в папке, откуда запущен сервер.
DATABASE_URL = "sqlite:///./warehouse.db"

# engine — объект, который знает, КАК подключаться к базе (драйвер, путь).
# check_same_thread=False — особенность только SQLite: по умолчанию она запрещает
# использовать соединение из другого потока, а FastAPI обрабатывает обычные
# (не async) эндпоинты в пуле потоков. Без этого флага получим ошибку.
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

# SessionLocal — "фабрика" сессий. Сессия — это рабочий сеанс с базой:
# через неё читаем и меняем объекты, а db.commit() сохраняет изменения разом.
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Родительский класс для всех моделей. Через Base.metadata
    SQLAlchemy знает обо всех таблицах и может их создать."""


def get_db():
    """Зависимость (dependency) для FastAPI.

    На каждый HTTP-запрос открываем новую сессию, отдаём её в эндпоинт (yield),
    а после ответа гарантированно закрываем (finally) — даже если была ошибка.
    В тестах эту функцию подменим, чтобы работать с отдельной тестовой базой.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
