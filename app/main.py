from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.models import Movement, Product
from app.schemas import MovementOut, ProductCreate, ProductOut, QtyIn

Base.metadata.create_all(engine)

app = FastAPI(title="Warehouse API")


@app.post("/products", status_code=201, response_model=ProductOut)
def create_product(data: ProductCreate, db: Session = Depends(get_db)):
    if db.scalar(select(Product).where(Product.sku == data.sku)):
        raise HTTPException(409, f"Товар с артикулом '{data.sku}' уже существует")

    product = Product(sku=data.sku, name=data.name)
    db.add(product)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"Товар с артикулом '{data.sku}' уже существует")
    db.refresh(product)
    return product


@app.get("/products", response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db)):
    return db.scalars(select(Product).order_by(Product.id)).all()


def get_product_or_404(db: Session, sku: str) -> Product:
    product = db.scalar(select(Product).where(Product.sku == sku))
    if product is None:
        raise HTTPException(404, f"Товар с артикулом '{sku}' не найден")
    return product


@app.post("/products/{sku}/receive", response_model=ProductOut)
def receive_product(sku: str, data: QtyIn, db: Session = Depends(get_db)):
    product = get_product_or_404(db, sku)

    db.execute(
        update(Product)
        .where(Product.id == product.id)
        .values(qty=Product.qty + data.qty)
        .execution_options(synchronize_session=False)
    )
    db.add(Movement(product_id=product.id, kind="receive", qty=data.qty))
    db.commit()
    db.refresh(product)
    return product


@app.post("/products/{sku}/ship", response_model=ProductOut)
def ship_product(sku: str, data: QtyIn, db: Session = Depends(get_db)):
    product = get_product_or_404(db, sku)

    result = db.execute(
        update(Product)
        .where(Product.id == product.id, Product.qty >= data.qty)
        .values(qty=Product.qty - data.qty)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount == 0:
        db.rollback()
        db.refresh(product)
        raise HTTPException(
            409,
            f"Недостаточно товара '{sku}': на складе {product.qty}, "
            f"а списать пытаются {data.qty}",
        )

    db.add(Movement(product_id=product.id, kind="ship", qty=data.qty))
    db.commit()
    db.refresh(product)
    return product


@app.get("/products/{sku}/history", response_model=list[MovementOut])
def product_history(sku: str, db: Session = Depends(get_db)):
    product = get_product_or_404(db, sku)
    query = select(Movement).where(Movement.product_id == product.id).order_by(Movement.id)
    return db.scalars(query).all()
