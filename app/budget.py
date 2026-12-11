"""Deterministic ingredient costing for Mise Budget Kitchen.

Reference prices are estimates, not live retail quotes. User overrides take precedence.
Unknown ingredient prices or unsupported units remain unpriced; they are never treated as free.
"""
from __future__ import annotations
import json, re
from pathlib import Path
from datetime import datetime
from sqlalchemy.orm import Session
from .models import PantryItem, UserIngredientPrice

def normalise(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()

_CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "ingredient_prices_in.json"
_CATALOG = json.loads(_CATALOG_PATH.read_text(encoding="utf-8"))
_ALIAS = {}
for row in _CATALOG:
    for term in [row["key"], row["name"], *row.get("aliases", [])]:
        _ALIAS[normalise(term)] = row

def resolve(name: str):
    n = normalise(name)
    if n in _ALIAS:
        return _ALIAS[n]
    # Conservative alias containment; avoid fuzzy guesses across unrelated items.
    matches = [row for alias,row in _ALIAS.items() if alias and (n == alias or n in alias or alias in n)]
    return matches[0] if len(matches) == 1 else None

# Approximate grams per household measure. These are ingredient-specific
# kitchen conversion assumptions, not universal density constants.
_SPOON_GRAMS = {
    "ginger": {"tsp": 5.0, "tbsp": 15.0},
    "ginger_paste": {"tsp": 5.0, "tbsp": 15.0},
    "garlic": {"tsp": 3.0, "tbsp": 9.0},
    "garlic_paste": {"tsp": 5.0, "tbsp": 15.0},
    "turmeric": {"tsp": 3.0, "tbsp": 9.0},
    "cumin": {"tsp": 2.0, "tbsp": 6.0},
    "chilli_powder": {"tsp": 2.5, "tbsp": 7.5},
    "red_chilli_powder": {"tsp": 2.5, "tbsp": 7.5},
    "garam_masala": {"tsp": 2.0, "tbsp": 6.0},
    "salt": {"tsp": 6.0, "tbsp": 18.0},
    "sugar": {"tsp": 4.0, "tbsp": 12.0},
    "mustard_oil": {"tsp": 4.5, "tbsp": 13.5},
    "cooking_oil": {"tsp": 4.5, "tbsp": 13.5},
    "black_pepper": {"tsp": 2.3, "tbsp": 6.9},
    "coriander_powder": {"tsp": 2.0, "tbsp": 6.0},
}

def _parse_amount(raw: str):
    raw = str(raw or "").lower().strip()
    # Mixed/fraction forms: 1 1/2, 1/2, 0.5
    m = re.search(r"(?<!\w)(\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)\s*(kg|kgs|g|grams?|ml|l|litres?|liters?|cups?|tbsp|tablespoons?|tsp|teaspoons?|pieces?|pcs|eggs?)?", raw)
    if not m:
        return None, None
    token = m.group(1).strip()
    try:
        if " " in token and "/" in token:
            whole, fraction = token.split(None, 1)
            n, d = fraction.split("/")
            amount = float(whole) + float(n) / float(d)
        elif "/" in token:
            n, d = token.split("/")
            amount = float(n) / float(d)
        else:
            amount = float(token)
    except (ValueError, ZeroDivisionError):
        return None, None
    unit = (m.group(2) or "").lower()
    if unit.startswith("tablespoon"): unit = "tbsp"
    elif unit == "tablespoon": unit = "tbsp"
    elif unit.startswith("teaspoon"): unit = "tsp"
    elif unit in ("tablespoons",): unit = "tbsp"
    elif unit in ("teaspoons",): unit = "tsp"
    elif unit in ("cups",): unit = "cup"
    elif unit in ("pieces", "pcs"): unit = "piece"
    elif unit in ("egg", "eggs"): unit = "piece"
    elif unit in ("gram", "grams"): unit = "g"
    elif unit in ("litre", "litres", "liter", "liters"): unit = "l"
    return amount, unit

def _quantity(ingredient: dict, row: dict):
    ref_unit = row["reference_unit"]
    grams = ingredient.get("grams")
    if grams is not None:
        try:
            g = float(grams)
            if g > 0:
                if ref_unit == "kg": return g / 1000
                if ref_unit == "g": return g
        except (TypeError, ValueError):
            pass

    amount, unit = _parse_amount(ingredient.get("quantity"))
    if amount is None or amount <= 0:
        return None
    if ref_unit == "kg":
        if unit == "g": return amount / 1000
        if unit in ("kg", ""): return amount
        if unit in ("tsp", "tbsp"):
            density = _SPOON_GRAMS.get(row["key"])
            if not density: return None
            return amount * density[unit] / 1000
        if unit == "cup":
            # Only use cup conversion for ingredients with a dry-food estimate.
            cup_grams = {"rice": 185, "atta": 120, "poha": 25, "oats": 80,
                         "sugar": 200, "masoor_dal": 190, "moong_dal": 190,
                         "chana_dal": 180, "chickpeas": 180, "rajma": 180}
            return amount * cup_grams[row["key"]] / 1000 if row["key"] in cup_grams else None
        if unit == "piece": return None
    if ref_unit == "litre":
        if unit == "ml": return amount / 1000
        if unit in ("l", ""): return amount
        if unit in ("tsp", "tbsp"):
            ml = 5 if unit == "tsp" else 15
            return amount * ml / 1000
    if ref_unit == "piece" and unit in ("piece", ""): return amount
    if ref_unit == "dozen" and unit == "piece": return amount / 12
    return None

def _get_price(row, user_id, db):
    override=db.query(UserIngredientPrice).filter(
        UserIngredientPrice.user_id==user_id,
        UserIngredientPrice.ingredient_key==row["key"]
    ).first()
    if override:
        value=float(override.price_per_reference)
        return value, value, value, override.reference_quantity, override.reference_unit, "user_adjusted"
    return (float(row["price_low"]), float(row["price"]), float(row["price_high"]),
            float(row.get("reference_quantity",1)), row["reference_unit"], "reference_estimate")

def _unit_factor(unit):
    u=normalise(unit)
    if u in ("kg","kgs"): return ("mass",1000)
    if u in ("g","gram","grams"): return ("mass",1)
    if u in ("l","litre","liter","litres","liters"): return ("volume",1000)
    if u in ("ml","millilitre","milliliter"): return ("volume",1)
    if u in ("piece","pieces","pcs","egg","eggs"): return ("count",1)
    return (None,None)

def _pantry_available(user_id, row, price_unit, db):
    stock= db.query(PantryItem).filter(PantryItem.user_id==user_id,PantryItem.quantity>0).all()
    needed_kind, needed_factor = _unit_factor(price_unit)
    available=0.0
    for item in stock:
        if resolve(item.name) and resolve(item.name)["key"]==row["key"]:
            kind,factor=_unit_factor(item.unit)
            if kind==needed_kind and factor:
                available += float(item.quantity)*factor/needed_factor
    return available

def estimate_recipe(recipe: dict, user_id: int, db: Session):
    servings=max(1,int(recipe.get("servings") or 1))
    lines=[]; total=0.0; total_low=0.0; total_high=0.0
    additional=0.0; additional_low=0.0; additional_high=0.0; unpriced=[]
    for ing in recipe.get("ingredients",[]) or []:
        if not isinstance(ing,dict): 
            unpriced.append({"name":str(ing),"reason":"Ingredient format is not structured"}); continue
        name=str(ing.get("name") or "").strip()
        row=resolve(name)
        if not row:
            unpriced.append({"name":name or "Unknown ingredient","reason":"No matching reference price"}); continue
        amount=_quantity(ing,row)
        if amount is None:
            unpriced.append({"name":name,"reason":"Quantity or unit could not be converted safely"}); continue
        price_low,price,price_high,ref_qty,price_unit,source=_get_price(row,user_id,db)
        if price_unit != row["reference_unit"]:
            # User override units must match the catalogue's canonical unit in v1.
            unpriced.append({"name":name,"reason":"Custom price unit differs from catalogue unit"}); continue
        if ref_qty<=0: 
            unpriced.append({"name":name,"reason":"Invalid reference quantity"}); continue
        scale=amount/ref_qty
        cost_low=scale*price_low; cost=scale*price; cost_high=scale*price_high
        available=_pantry_available(user_id,row,row["reference_unit"],db)
        pantry_qty=min(amount,available)
        pantry_value_low=(pantry_qty/ref_qty)*price_low
        pantry_value=(pantry_qty/ref_qty)*price
        pantry_value_high=(pantry_qty/ref_qty)*price_high
        add_low=max(0.0,cost_low-pantry_value_low)
        add_cost=max(0.0,cost-pantry_value)
        add_high=max(0.0,cost_high-pantry_value_high)
        total_low+=cost_low; total+=cost; total_high+=cost_high
        additional_low+=add_low; additional+=add_cost; additional_high+=add_high
        lines.append({
            "name":name,"quantity":ing.get("quantity",""),"normalized_quantity":round(amount,4),
            "unit":row["reference_unit"],"estimated_cost":round(cost,2),
            "estimated_cost_low":round(cost_low,2),"estimated_cost_high":round(cost_high,2),
            "pantry_quantity":round(pantry_qty,4),"pantry_value":round(pantry_value,2),
            "additional_purchase_cost":round(add_cost,2),
            "additional_purchase_cost_low":round(add_low,2),"additional_purchase_cost_high":round(add_high,2),
            "price_source":source,"reference_price":round(price,2),
            "reference_price_low":round(price_low,2),"reference_price_high":round(price_high,2),
            "reference_quantity":ref_qty
        })
    coverage=(len(lines)/(len(lines)+len(unpriced))*100) if lines or unpriced else 0
    return {
        "currency":"INR","total_recipe_cost":round(total,2),
        "total_recipe_cost_low":round(total_low,2),"total_recipe_cost_high":round(total_high,2),
        "cost_per_serving":round(total/servings,2),
        "cost_per_serving_low":round(total_low/servings,2),"cost_per_serving_high":round(total_high/servings,2),
        "additional_shopping_cost":round(additional,2),
        "additional_shopping_cost_low":round(additional_low,2),
        "additional_shopping_cost_high":round(additional_high,2),
        "pantry_value_used":round(total-additional,2),
        "servings":servings,"items":lines,"unpriced_items":unpriced,
        "coverage_percent":round(coverage,1),
        "is_complete":len(unpriced)==0 and bool(lines),
        "estimate_type":"reference_and_user_adjusted_estimate",
        "price_band_method":"Reference-price planning band: approximately -15% to +20% around the central estimate. User-entered prices use the exact entered price and do not receive a market band.",
        "disclaimer":"Indicative planning estimate, not a live market quote. The range reflects price uncertainty, not a guaranteed retail price. Actual costs vary by shop, location, brand, pack size and preparation loss. Spoon conversions are ingredient-specific approximations."
    }


def evaluate_budget(costing: dict, budget_per_person: float, mode: str) -> dict:
    """Return whether a recipe may be displayed and whether affordability is verified."""
    complete = bool(costing.get("is_complete"))
    if not complete:
        return {
            "accepted": mode == "flexible",
            "check": {
                "budget_per_person": budget_per_person,
                "passed": None,
                "verified": False,
                "status": "unverified_partial_estimate",
                "mode": mode,
            },
            "reason": "Some ingredients or quantities have no supported price; the displayed amount is a partial subtotal.",
        }
    passed = float(costing.get("cost_per_serving", 0)) <= float(budget_per_person)
    accepted = passed or mode == "flexible"
    return {
        "accepted": accepted,
        "check": {
            "budget_per_person": budget_per_person,
            "passed": passed,
            "verified": True,
            "status": "within_budget" if passed else "over_budget",
            "mode": mode,
        },
        "reason": None if passed else "Estimated cost per serving exceeds the selected budget.",
    }
