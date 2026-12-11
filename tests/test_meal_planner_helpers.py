"""Isolated tests for the pure Meal Planner 2.0 helper functions."""
import ast
from pathlib import Path


def _load_helpers():
    source = Path(__file__).parents[1] / "app" / "main.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    wanted = {"_meal_ingredient_rows", "_meal_name_matches", "_meal_cost_estimate"}
    body = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "MEAL_COST_INR_PER_KG"
            for target in node.targets
        ):
            body.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in wanted:
            body.append(node)
    namespace = {}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(source), "exec"), namespace)
    return namespace


def test_ingredient_extraction_supports_dict_and_text():
    helpers = _load_helpers()
    rows = helpers["_meal_ingredient_rows"]({"ingredients": [
        {"name": "Tomato", "quantity": "2 pcs"}, "Salt"
    ]})
    assert rows == [
        {"name": "Tomato", "quantity": "2 pcs"},
        {"name": "Salt", "quantity": ""},
    ]


def test_name_matching_avoids_eggplant_false_positive():
    match = _load_helpers()["_meal_name_matches"]
    assert match("tomatoes", "tomato")
    assert match("green peas", "peas")
    assert not match("eggplant", "egg")


def test_cost_estimate_prices_supported_quantities_and_skips_unknowns():
    estimate = _load_helpers()["_meal_cost_estimate"]
    result = estimate([{"recipe": {"ingredients": [
        {"name": "Paneer", "quantity": "200 g"},
        {"name": "Tomato", "quantity": "2 pcs"},
        {"name": "Eggs", "quantity": "2 eggs"},
        {"name": "Saffron", "quantity": "1 pinch"},
    ]}}])
    assert result["amount_inr"] is not None
    assert result["priced_ingredients"] == 3
    assert "Saffron" in result["unpriced_ingredients"]
    assert "not live market prices" in result["basis"]
