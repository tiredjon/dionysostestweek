from concurrent.futures import ThreadPoolExecutor

import pytest


def get_qty(client, sku):
    products = client.get("/products").json()
    return next(p["qty"] for p in products if p["sku"] == sku)


def test_new_product_has_zero_qty(product):
    assert product == {"sku": "A-100", "name": "Кружка белая", "qty": 0}


def test_receive_increases_qty(client, product):
    response = client.post("/products/A-100/receive", json={"qty": 5})

    assert response.status_code == 200
    assert response.json()["qty"] == 5
    assert get_qty(client, "A-100") == 5


def test_ship_decreases_qty(client, product):
    client.post("/products/A-100/receive", json={"qty": 5})

    response = client.post("/products/A-100/ship", json={"qty": 3})

    assert response.status_code == 200
    assert response.json()["qty"] == 2
    assert get_qty(client, "A-100") == 2


def test_ship_more_than_stock_is_rejected(client, product):
    client.post("/products/A-100/receive", json={"qty": 2})

    response = client.post("/products/A-100/ship", json={"qty": 3})

    assert response.status_code == 409
    assert "Недостаточно товара" in response.json()["detail"]
    assert get_qty(client, "A-100") == 2


def test_duplicate_sku_is_rejected(client, product):
    response = client.post("/products", json={"sku": "A-100", "name": "Другая кружка"})

    assert response.status_code == 409


def test_unknown_product_returns_404(client):
    response = client.post("/products/NOPE/receive", json={"qty": 1})

    assert response.status_code == 404


@pytest.mark.parametrize("bad_qty", [0, -1, 2.5, 5.0, "5", True, None])
def test_invalid_qty_is_rejected(client, product, bad_qty):
    response = client.post("/products/A-100/receive", json={"qty": bad_qty})

    assert response.status_code == 422
    assert get_qty(client, "A-100") == 0


def test_history_records_receive_and_ship(client, product):
    client.post("/products/A-100/receive", json={"qty": 5})
    client.post("/products/A-100/ship", json={"qty": 3})

    response = client.get("/products/A-100/history")

    assert response.status_code == 200
    history = response.json()
    assert [(m["kind"], m["qty"]) for m in history] == [("receive", 5), ("ship", 3)]
    assert history[0]["created_at"].endswith("Z")


def test_rejected_ship_is_not_in_history(client, product):
    client.post("/products/A-100/ship", json={"qty": 1})

    assert client.get("/products/A-100/history").json() == []


def test_history_of_unknown_product_returns_404(client):
    response = client.get("/products/NOPE/history")

    assert response.status_code == 404


def test_concurrent_receives_are_not_lost(client, product):
    with ThreadPoolExecutor(20) as pool:
        codes = list(pool.map(
            lambda _: client.post("/products/A-100/receive", json={"qty": 1}).status_code,
            range(100),
        ))

    assert codes == [200] * 100
    assert get_qty(client, "A-100") == 100


def test_concurrent_ships_never_exceed_stock(client, product):
    client.post("/products/A-100/receive", json={"qty": 10})

    with ThreadPoolExecutor(20) as pool:
        codes = list(pool.map(
            lambda _: client.post("/products/A-100/ship", json={"qty": 1}).status_code,
            range(50),
        ))

    assert codes.count(200) == 10
    assert codes.count(409) == 40
    assert get_qty(client, "A-100") == 0
    assert len(client.get("/products/A-100/history").json()) == 11
