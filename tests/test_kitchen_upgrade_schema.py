"""Regression checks for Mise 8.1 kitchen data additions."""
from sqlalchemy import create_engine, inspect
from app.database import Base
import app.models
from app.schemas import ShoppingItemIn, ShoppingCostIn


def test_shopping_cost_fields_exist_in_fresh_database():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    columns = {c["name"] for c in inspect(engine).get_columns("shopping_list_items")}
    assert {"estimated_cost", "actual_cost", "purchased_at"}.issubset(columns)
    engine.dispose()


def test_shopping_cost_inputs_are_non_negative():
    item = ShoppingItemIn(name="milk", estimated_cost=65.5)
    assert item.estimated_cost == 65.5
    try:
        ShoppingCostIn(actual_cost=-1)
    except Exception:
        return
    raise AssertionError("Negative shopping costs must be rejected")
