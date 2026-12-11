import json
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import User, PantryItem, UserIngredientPrice
from app.budget import estimate_recipe, resolve


def make_db():
    engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def make_user(db):
    user=User(email="budget@example.com",name="Budget User",password_hash="test")
    db.add(user);db.commit();db.refresh(user)
    return user


def test_catalog_resolves_common_indian_aliases():
    assert resolve("aloo")["key"]=="potato"
    assert resolve("tamatar")["key"]=="tomato"
    assert resolve("rice")["key"]=="rice"


def test_deterministic_cost_and_per_serving():
    db=make_db(); user=make_user(db)
    recipe={"servings":2,"ingredients":[
        {"name":"rice","quantity":"100 g","grams":100},
        {"name":"potato","quantity":"200 g","grams":200}
    ]}
    result=estimate_recipe(recipe,user.id,db)
    assert result["is_complete"] is True
    assert result["total_recipe_cost"]==pytest.approx(13.0)
    assert result["cost_per_serving"]==pytest.approx(6.5)
    db.close()


def test_user_override_takes_precedence():
    db=make_db(); user=make_user(db)
    db.add(UserIngredientPrice(user_id=user.id,ingredient_key="potato",price_per_reference=50,reference_quantity=1,reference_unit="kg"));db.commit()
    result=estimate_recipe({"servings":1,"ingredients":[{"name":"potato","quantity":"200 g","grams":200}]},user.id,db)
    assert result["items"][0]["price_source"]=="user_adjusted"
    assert result["total_recipe_cost"]==pytest.approx(10.0)
    db.close()


def test_pantry_reduces_additional_shopping_not_total_recipe_value():
    db=make_db(); user=make_user(db)
    db.add(PantryItem(user_id=user.id,name="potato",quantity=0.1,unit="kg"));db.commit()
    result=estimate_recipe({"servings":1,"ingredients":[{"name":"potato","quantity":"200 g","grams":200}]},user.id,db)
    assert result["total_recipe_cost"]==pytest.approx(6.0)
    assert result["additional_shopping_cost"]==pytest.approx(3.0)
    assert result["pantry_value_used"]==pytest.approx(3.0)
    db.close()


def test_unknown_ingredient_is_not_assumed_free():
    db=make_db(); user=make_user(db)
    result=estimate_recipe({"servings":1,"ingredients":[{"name":"rare imported spice","quantity":"1 g","grams":1}]},user.id,db)
    assert result["is_complete"] is False
    assert result["total_recipe_cost"]==0
    assert result["unpriced_items"]
    db.close()


import pytest


def test_budget_api_routes_and_authentication_are_declared():
    source=Path(__file__).resolve().parents[1].joinpath("app","main.py").read_text(encoding="utf-8")
    assert '@app.get("/api/budget/prices")' in source
    assert '@app.put("/api/budget/prices/{ingredient_key}")' in source
    assert '@app.post("/api/budget/estimate")' in source
    assert '@app.post("/api/budget/shopping-list")' in source
    assert "budget_per_person" in source
    assert "estimate_recipe(recipe,u.id,db)" in source


def test_price_overrides_are_user_isolated():
    db=make_db(); first=make_user(db)
    second=User(email="other@example.com",name="Other",password_hash="test")
    db.add(second);db.commit();db.refresh(second)
    db.add(UserIngredientPrice(user_id=first.id,ingredient_key="rice",price_per_reference=100,reference_quantity=1,reference_unit="kg"));db.commit()
    recipe={"servings":1,"ingredients":[{"name":"rice","quantity":"100 g","grams":100}]}
    first_result=estimate_recipe(recipe,first.id,db)
    second_result=estimate_recipe(recipe,second.id,db)
    assert first_result["total_recipe_cost"]==pytest.approx(10)
    assert second_result["total_recipe_cost"]==pytest.approx(7)
    db.close()


def test_flexible_mode_accepts_partial_estimate_as_unverified():
    from app.budget import evaluate_budget
    decision=evaluate_budget({"is_complete":False,"cost_per_serving":18.0},100,"flexible")
    assert decision["accepted"] is True
    assert decision["check"]["passed"] is None
    assert decision["check"]["verified"] is False
    assert decision["check"]["status"]=="unverified_partial_estimate"


def test_strict_mode_rejects_partial_estimate():
    from app.budget import evaluate_budget
    decision=evaluate_budget({"is_complete":False,"cost_per_serving":18.0},100,"strict")
    assert decision["accepted"] is False
    assert decision["check"]["verified"] is False


def test_flexible_mode_shows_complete_over_budget_estimate():
    from app.budget import evaluate_budget
    decision=evaluate_budget({"is_complete":True,"cost_per_serving":150.0},100,"flexible")
    assert decision["accepted"] is True
    assert decision["check"]["passed"] is False
    assert decision["check"]["status"]=="over_budget"


def test_strict_mode_rejects_complete_over_budget_estimate():
    from app.budget import evaluate_budget
    decision=evaluate_budget({"is_complete":True,"cost_per_serving":150.0},100,"strict")
    assert decision["accepted"] is False


def test_mushroom_has_reference_price():
    from app.budget import resolve
    assert resolve("mushroom")["key"]=="mushroom"
    assert resolve("button mushroom")["key"]=="mushroom"


def test_ginger_and_garlic_paste_are_separate_from_fresh_ingredients():
    assert resolve("fresh ginger")["key"]=="ginger"
    assert resolve("ginger paste")["key"]=="ginger_paste"
    assert resolve("fresh garlic")["key"]=="garlic"
    assert resolve("garlic paste")["key"]=="garlic_paste"


def test_teaspoon_conversion_is_ingredient_specific():
    db=make_db(); user=make_user(db)
    recipe={"servings":1,"ingredients":[
        {"name":"ginger paste","quantity":"1 tsp"},
        {"name":"garlic paste","quantity":"1 tsp"},
        {"name":"turmeric powder","quantity":"1 tsp"}
    ]}
    result=estimate_recipe(recipe,user.id,db)
    by_name={x["name"]:x for x in result["items"]}
    assert by_name["ginger paste"]["normalized_quantity"]==pytest.approx(0.005)
    assert by_name["garlic paste"]["normalized_quantity"]==pytest.approx(0.005)
    assert by_name["turmeric powder"]["normalized_quantity"]==pytest.approx(0.003)
    assert by_name["ginger paste"]["estimated_cost"] > by_name["ginger"]["estimated_cost"] if "ginger" in by_name else True
    db.close()


def test_fractional_spoon_quantities_are_parsed():
    from app.budget import _parse_amount
    assert _parse_amount("1/2 tsp")== (0.5,"tsp")
    assert _parse_amount("1 1/2 tbsp")== (1.5,"tbsp")


def test_reference_costs_include_transparent_planning_ranges():
    db=make_db(); user=make_user(db)
    result=estimate_recipe({"servings":2,"ingredients":[
        {"name":"ginger paste","quantity":"1 tsp"},
        {"name":"garlic paste","quantity":"1 tsp"},
        {"name":"red chilli powder","quantity":"1/2 tsp"},
        {"name":"oil","quantity":"1 tbsp"}
    ]},user.id,db)
    assert result["is_complete"] is True
    assert result["total_recipe_cost_low"] < result["total_recipe_cost"] < result["total_recipe_cost_high"]
    assert result["cost_per_serving_low"] < result["cost_per_serving_high"]
    db.close()


def test_user_custom_price_has_no_invented_market_range():
    db=make_db(); user=make_user(db)
    db.add(UserIngredientPrice(user_id=user.id,ingredient_key="ginger_paste",price_per_reference=500,reference_quantity=1,reference_unit="kg"));db.commit()
    result=estimate_recipe({"servings":1,"ingredients":[{"name":"ginger paste","quantity":"1 tsp"}]},user.id,db)
    line=result["items"][0]
    assert line["estimated_cost_low"]==pytest.approx(line["estimated_cost"])
    assert line["estimated_cost_high"]==pytest.approx(line["estimated_cost"])
    db.close()
