"""Nutrition mapping and recipe validation for Mise 3.0.

Local reference values are approximate and labelled as such. When FDC_API_KEY is
configured, FoodData Central Foundation/SR Legacy search results are used for
ingredient matching and nutrient values where available.
"""
import os, re, httpx, asyncio
from fastapi import HTTPException

# kcal, protein g, carbs g, fat g, fibre g, sugar g, sodium mg per 100 g
LOCAL_FOODS = {
 "chicken breast": (120,22.5,0,2.6,0,0,74),
 "chicken": (165,31,0,3.6,0,0,74),
 "paneer": (265,18,3.5,20,0,2.7,18),
 "tofu": (76,8,1.9,4.8,.3,.6,7),
 "rice cooked": (130,2.7,28,.3,.4,.1,1),
 "rice": (365,7.1,80,.7,1.3,.1,5),
 "potato": (77,2,17,.1,2.2,.8,6),
 "tomato": (18,.9,3.9,.2,1.2,2.6,5),
 "onion": (40,1.1,9.3,.1,1.7,4.2,4),
 "egg": (143,13,.7,9.5,0,.4,142),
 "lentil": (116,9,20,.4,7.9,1.8,2),
 "dal": (116,9,20,.4,7.9,1.8,2),
 "chickpea": (164,8.9,27,2.6,7.6,4.8,7),
 "spinach": (23,2.9,3.6,.4,2.2,.4,79),
 "broccoli": (34,2.8,6.6,.4,2.6,1.7,33),
 "carrot": (41,.9,9.6,.2,2.8,4.7,69),
 "capsicum": (31,1,6,.3,2.1,4.2,4),
 "oats": (389,16.9,66.3,6.9,10.6,.9,2),
 "flour": (364,10,76,1,2.7,.3,2),
 "pasta": (157,5.8,30.9,.9,1.8,.6,1),
 "milk": (61,3.2,4.8,3.3,0,5.1,43),
 "yogurt": (61,3.5,4.7,3.3,0,4.7,46),
 "oil": (884,0,0,100,0,0,0),
 "cheese": (402,25,1.3,33,0,.5,621),
 "mushroom": (22,3.1,3.3,.3,1,.3,5),
 "garlic": (149,6.4,33,.5,2.1,1,17),
 "lemon": (29,1.1,9.3,.3,2.8,2.5,2),
 "beans": (127,8.7,22.8,.5,6.4,.3,1),
 "quinoa": (120,4.4,21.3,1.9,2.8,.9,7),
 "fish": (128,26,0,2.7,0,0,50),
 "apple": (52,.3,13.8,.2,2.4,10.4,1),
 "banana": (89,1.1,22.8,.3,2.6,12.2,1),
 "sugar": (387,0,100,0,0,100,1),
 "butter": (717,.9,.1,81.1,0,.1,11),
 "almond": (579,21.2,21.6,49.9,12.5,4.4,1),
 "coconut milk": (230,2.3,5.5,23.8,2.2,3.3,15),
 "cucumber": (15,.7,3.6,.1,.5,1.7,2),
 "peas": (81,5.4,14.5,.4,5.7,5.7,5),
}
ALIASES = {
 "chicken breast":"chicken", "boneless chicken":"chicken", "chicken thigh":"chicken",
 "paneer cubes":"paneer", "bell pepper":"capsicum",
 "green pepper":"capsicum", "red pepper":"capsicum", "capsicum":"capsicum",
 "chickpeas":"chickpea", "garbanzo beans":"chickpea", "red lentils":"lentil",
 "masoor dal":"dal", "toor dal":"dal", "moong dal":"dal", "urad dal":"dal",
 "eggs":"egg", "tomatoes":"tomato", "potatoes":"potato", "onions":"onion",
 "mushrooms":"mushroom", "carrots":"carrot", "spinach leaves":"spinach",
 "coriander leaves":"coriander", "cilantro":"coriander", "spring onion":"onion",
 "olive oil":"oil", "vegetable oil":"oil", "sunflower oil":"oil",
 "wheat flour":"flour", "all purpose flour":"flour", "maida":"flour",
 "plain yogurt":"yogurt", "curd":"yogurt", "greek yogurt":"yogurt",
 "basmati rice":"rice", "cooked rice":"rice cooked", "white rice":"rice",
 "brown rice":"rice", "pasta cooked":"pasta", "noodles":"pasta",
 "lemon juice":"lemon", "lime":"lemon", "apples":"apple", "bananas":"banana",
  "green peas":"peas", "frozen peas":"peas", "almonds":"almond",
  "whole wheat flour":"flour", "plain flour":"flour", "caster sugar":"sugar",
  "granulated sugar":"sugar", "brown sugar":"sugar", "unsalted butter":"butter",
  "salted butter":"butter", "fresh cream":"milk", "heavy cream":"milk",
  "curd cheese":"cheese", "parmesan":"cheese", "cheddar":"cheese",
  "chicken breast fillet":"chicken breast", "boneless skinless chicken breast":"chicken breast",
  "cooked chicken":"chicken", "raw chicken":"chicken", "cooked potato":"potato",
  "sweet potato":"potato", "bell peppers":"capsicum", "red onion":"onion",
  "white onion":"onion", "yellow onion":"onion", "tomato puree":"tomato",
  "tomato paste":"tomato", "apple slices":"apple",
 "coconut cream":"coconut milk", "coconut milk":"coconut milk",
 "garlic cloves":"garlic", "garlic paste":"garlic", "ginger garlic paste":"garlic",
}
VEGAN_BLOCK = {"paneer","milk","yogurt","cheese","butter","egg","chicken","fish"}
VEGETARIAN_BLOCK = {"chicken","fish"}
NON_VEG_TERMS = {"chicken","fish","prawn","shrimp","mutton","beef","pork","lamb","meat","anchovy","gelatin"}
ALLERGEN_GROUPS = {
 "milk": {"milk","paneer","cheese","butter","yogurt","ghee","cream","whey"},
 "dairy": {"milk","paneer","cheese","butter","yogurt","ghee","cream","whey"},
 "egg": {"egg","mayonnaise"},
 "peanut": {"peanut","groundnut"},
 "nuts": {"almond","cashew","walnut","pistachio","hazelnut","nut"},
 "gluten": {"wheat","flour","maida","pasta","bread","barley","rye"},
 "soy": {"soy","soya","tofu","soy sauce"},
 "fish": {"fish","anchovy"},
 "shellfish": {"prawn","shrimp","crab","lobster"},
}

def clean_name(name):
    s = re.sub(r"\([^)]*\)", " ", str(name or "").lower())
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return " ".join(s.split())

def map_ingredient(name):
    cleaned = clean_name(name)
    if cleaned in ALIASES:
        key = ALIASES[cleaned]
    else:
        key = next((v for alias,v in ALIASES.items() if alias in cleaned), None)
        if not key:
            key = next((k for k in sorted(LOCAL_FOODS,key=len,reverse=True) if k in cleaned), None)
    if key in LOCAL_FOODS:
        return {"input":name,"matched_food":key,"confidence":"medium" if key != cleaned else "high",
                "source":"Mise reference dataset"}
    return {"input":name,"matched_food":None,"confidence":"unmatched","source":None}


# Approximate edible weights for common household measures. These are deliberately
# ingredient-specific; unknown foods are not silently assigned a generic cup weight.
WEIGHT_PER_CUP_G = {
    "rice": 185, "rice cooked": 158, "flour": 125, "oats": 81,
    "sugar": 200, "lentil": 192, "dal": 192, "chickpea": 164,
    "beans": 172, "peas": 145, "paneer": 150, "tofu": 126,
    "tomato": 180, "onion": 160, "potato": 150, "carrot": 128,
    "capsicum": 149, "mushroom": 70, "spinach": 30, "broccoli": 91,
    "cucumber": 104, "cheese": 113, "yogurt": 245, "milk": 244,
     "coconut milk": 240, "oil": 218, "pasta": 140, "almond": 143,
    "apple": 125, "banana": 150, "butter": 227, "sugar": 200,
    "chicken": 140, "chicken breast": 140, "egg": 200, "garlic": 136,
}
WEIGHT_PER_TBSP_G = {
    "oil": 13.5, "sugar": 12.5, "flour": 8, "butter": 14,
    "milk": 15, "yogurt": 15, "coconut milk": 15, "lemon": 15,
     "cheese": 7, "oats": 5, "salt": 18, "paneer": 15,
    "rice": 12, "peas": 10, "tomato": 11, "onion": 10,
    "garlic": 3, "coriander": 2, "spices": 2,
}
WEIGHT_PER_TSP_G = {
    "oil": 4.5, "sugar": 4.2, "flour": 2.7, "salt": 6,
     "butter": 4.7, "lemon": 5, "garlic": 3, "ginger": 2,
    "paneer": 5, "milk": 5, "coriander": 1, "spices": 1,
}
PIECE_WEIGHTS_G = {
    "egg": {"large": 50, "medium": 44, "small": 38, "default": 50},
    "tomato": {"large": 180, "medium": 123, "small": 90, "default": 123},
    "onion": {"large": 200, "medium": 150, "small": 100, "default": 150},
    "potato": {"large": 300, "medium": 170, "small": 110, "default": 170},
    "carrot": {"large": 100, "medium": 61, "small": 40, "default": 61},
    "apple": {"large": 220, "medium": 182, "small": 150, "default": 182},
    "banana": {"large": 136, "medium": 118, "small": 101, "default": 118},
    "lemon": {"large": 100, "medium": 84, "small": 58, "default": 84},
    "capsicum": {"large": 164, "medium": 119, "small": 74, "default": 119},
     "garlic": {"default": 3},
    "paneer": {"large": 30, "medium": 25, "small": 15, "default": 25},
    "chicken": {"large": 150, "medium": 120, "small": 90, "default": 120},
    "chicken breast": {"large": 180, "medium": 150, "small": 100, "default": 150},
    "mushroom": {"large": 25, "medium": 18, "small": 12, "default": 18},
    "broccoli": {"large": 250, "medium": 150, "small": 80, "default": 150},
    "capsicum": {"large": 164, "medium": 119, "small": 74, "default": 119},
}
DENSITY_G_PER_ML = {
    "water": 1.0, "broth": 1.0, "milk": 1.03, "yogurt": 1.03,
    "oil": 0.92, "lemon": 1.03, "coconut milk": 1.0,
}

FDC_NUTRIENT_IDS = (1008, 1003, 1005, 1004, 1079, 2000, 1093)
NUTRIENT_KEYS = ("calories_kcal", "protein_g", "carbs_g", "fat_g",
                 "fibre_g", "sugar_g", "sodium_mg")
_FDC_CACHE = {}


def _canonical_food(name):
    mapped = map_ingredient(name)
    return mapped.get("matched_food")


def _number(value):
    """Parse decimal, common unicode fractions, and simple n/d quantities."""
    s = str(value or "").strip().lower()
    fractions = {"½": 0.5, "⅓": 1/3, "⅔": 2/3, "¼": 0.25,
                 "¾": 0.75, "⅛": 0.125}
    for char, val in fractions.items():
        if char in s:
            prefix = s.split(char, 1)[0].strip()
            try:
                return float(prefix or 0) + val
            except ValueError:
                return val
    match = re.search(r"(\d+\s*/\s*\d+|\d+(?:\.\d+)?)", s)
    if not match:
        return None
    raw = match.group(1).replace(" ", "")
    if "/" in raw:
        a, b = raw.split("/", 1)
        try:
            return float(a) / float(b) if float(b) else None
        except ValueError:
            return None
    return float(raw)


def estimate_grams(item):
    """Return (grams, method, warning) using explicit weights or food-specific household estimates.

    Generic volume-to-weight guesses are intentionally avoided. A missing conversion
    is reported rather than silently assigning an arbitrary mass.
    """
    name = str(item.get("name", "")).strip()
    canonical = _canonical_food(name)
    explicit = item.get("grams")
    if explicit is not None:
        try:
            grams = float(explicit)
            if grams > 0:
                return grams, "recipe-supplied gram estimate", None
        except (TypeError, ValueError):
            pass

    qty = str(item.get("quantity", "") or "").strip().lower()
    amount = _number(qty)
    if amount is None:
        return None, None, "Quantity could not be converted to grams."

    # Normalise common unit spellings while keeping food-specific density/weights.
    if re.search(r"\b(kg|kilograms?)\b", qty):
        return amount * 1000, "kilogram conversion", None
    if re.search(r"\b(mg|milligrams?)\b", qty):
        return amount / 1000, "milligram conversion", None
    if re.search(r"\b(g|grams?)\b", qty):
        return amount, "gram conversion", None
    if re.search(r"\b(oz|ounces?)\b", qty):
        return amount * 28.3495, "ounce conversion", None
    if re.search(r"\b(lb|lbs|pounds?)\b", qty):
        return amount * 453.592, "pound conversion", None

    if re.search(r"\b(l|litres?|liters?)\b", qty):
        density = DENSITY_G_PER_ML.get(canonical or "")
        if density:
            return amount * 1000 * density, "ingredient-specific litre estimate", None
        return None, None, "Volume has no reliable ingredient-specific density conversion."
    if re.search(r"\b(ml|millilitres?|milliliters?)\b", qty):
        density = DENSITY_G_PER_ML.get(canonical or "")
        if density:
            return amount * density, "ingredient-specific millilitre estimate", None
        return None, None, "Volume has no reliable ingredient-specific density conversion."

    if re.search(r"\b(cups?|cup)\b", qty):
        per_cup = WEIGHT_PER_CUP_G.get(canonical or "")
        if per_cup:
            return amount * per_cup, "ingredient-specific cup estimate", None
    if re.search(r"\b(tbsp|tablespoons?)\b", qty):
        per = WEIGHT_PER_TBSP_G.get(canonical or "")
        if per:
            return amount * per, "ingredient-specific tablespoon estimate", None
    if re.search(r"\b(tsp|teaspoons?)\b", qty):
        per = WEIGHT_PER_TSP_G.get(canonical or "")
        if per:
            return amount * per, "ingredient-specific teaspoon estimate", None

    piece_terms = r"\b(pieces?|piece|whole|medium|large|small|eggs?|cloves?|slices?|stalks?|sprigs?)\b"
    if canonical in PIECE_WEIGHTS_G and re.search(piece_terms, qty):
        size = next((s for s in ("large", "medium", "small") if s in qty), "default")
        unit_weight = PIECE_WEIGHTS_G[canonical].get(size)
        if unit_weight:
            return amount * unit_weight, "ingredient-specific piece estimate", None

    return None, None, "This household measure needs an ingredient-specific conversion; item excluded from totals."


def _fdc_nutrients(food):
    """Read nutrient amounts from an FDC search record, preserving missing values."""
    vals = {}
    for entry in food.get("foodNutrients", []) or []:
        nutrient = entry.get("nutrient") or {}
        nid = nutrient.get("id", entry.get("nutrientId", entry.get("id")))
        value = entry.get("amount", entry.get("value"))
        if nid is None or value is None:
            continue
        try:
            vals[int(nid)] = float(value)
        except (TypeError, ValueError):
            continue
    return {key: vals.get(nid) for key, nid in zip(NUTRIENT_KEYS, FDC_NUTRIENT_IDS)}


def _food_tokens(value):
    tokens = set()
    for token in clean_name(value).split():
        if token.endswith("ies") and len(token) > 4:
            token = token[:-3] + "y"
        elif token.endswith("oes") and len(token) > 4:
            token = token[:-2]
        elif token.endswith("s") and len(token) > 3 and not token.endswith("ss"):
            token = token[:-1]
        tokens.add(token)
    return tokens


def _fdc_score(query, food):
    """Conservative lexical ranking; preparation-state mismatches are penalised."""
    q = _food_tokens(query)
    desc = clean_name(food.get("description", ""))
    tokens = _food_tokens(desc)
    if not q or not tokens:
        return 0.0
    overlap = len(q & tokens) / len(q)
    # A result that adds a different food identity should not win just by sharing one token.
    extra_identity = tokens - q - {"raw", "fresh", "cooked", "dried", "frozen", "canned",
                                   "roasted", "fried", "boiled", "chopped", "sliced",
                                   "with", "without", "and", "or"}
    if len(q) == 1 and q.isdisjoint(tokens):
        return 0.0
    if extra_identity:
        overlap -= min(0.35, 0.07 * len(extra_identity))
    state_terms = {"cooked", "raw", "dried", "frozen", "canned", "roasted", "fried", "boiled"}
    requested_state = q & state_terms
    record_state = tokens & state_terms
    if requested_state and record_state and requested_state != record_state:
        overlap -= 0.35
    elif record_state and not requested_state:
        overlap -= 0.05
    if q == tokens:
        overlap = 1.0
    return max(0.0, min(1.0, overlap))


async def _fdc_lookup(client, name, api_key):
    """Search FDC Foundation/SR Legacy records and return a ranked generic match."""
    query = clean_name(name)
    cache_key = query
    if cache_key in _FDC_CACHE:
        return _FDC_CACHE[cache_key]
    url = "https://api.nal.usda.gov/fdc/v1/foods/search"
    response = await client.get(
        url,
        params={"api_key": api_key, "query": query,
                "dataType": ["Foundation", "SR Legacy"], "pageSize": 10}
    )
    response.raise_for_status()
    foods = response.json().get("foods", []) or []
    if not foods:
        _FDC_CACHE[cache_key] = None
        return None
    ranked = sorted(foods, key=lambda f: _fdc_score(query, f), reverse=True)
    food = ranked[0]
    score = _fdc_score(query, food)
    if score < 0.45:
        _FDC_CACHE[cache_key] = None
        return None
    result = {
        "fdc_id": food.get("fdcId"),
        "description": food.get("description"),
        "data_type": food.get("dataType"),
        "match_score": round(max(0, min(1, score)), 2),
        "nutrients": _fdc_nutrients(food)
    }
    _FDC_CACHE[cache_key] = result
    return result


async def analyse_nutrition(ingredients, servings):
    """Calculate recipe nutrition from USDA FDC when configured, otherwise local reference data.

    Values are nutrient amounts per 100 g multiplied by estimated edible ingredient mass.
    Ingredients with unknown mass or no food match are excluded and reported explicitly.
    """
    servings = max(1, int(servings or 1))
    api_key = os.getenv("FDC_API_KEY", "").strip()
    mapped = []
    totals = {key: 0.0 for key in NUTRIENT_KEYS}
    known_counts = {key: 0 for key in NUTRIENT_KEYS}
    matched, unknown, quantity_unknown, warnings = [], [], [], []
    sources = set()
    fdc_failures = []
    fdc_match_count = 0
    local_match_count = 0

    # Resolve USDA candidates concurrently. The previous implementation awaited each
    # ingredient serially (up to 15 seconds apiece), which made one recipe take minutes.
    valid_items = [item for item in ingredients if isinstance(item, dict) and str(item.get("name", "")).strip()]
    lookups = {}
    if api_key and valid_items:
        timeout = httpx.Timeout(3.0, connect=1.5)
        semaphore = asyncio.Semaphore(8)
        async with httpx.AsyncClient(timeout=timeout) as client:
            async def lookup(name):
                async with semaphore:
                    try:
                        return await _fdc_lookup(client, name, api_key)
                    except (httpx.HTTPError, ValueError, KeyError) as exc:
                        fdc_failures.append(f"{name}: {type(exc).__name__}")
                        return None
            names = list(dict.fromkeys(str(item.get("name", "")).strip() for item in valid_items))
            results = await asyncio.gather(*(lookup(name) for name in names), return_exceptions=True)
            lookups = {name: (None if isinstance(result, BaseException) else result)
                       for name, result in zip(names, results)}

    for item in valid_items:
        name = str(item.get("name", "")).strip()
        grams, grams_method, grams_warning = estimate_grams(item)
        local_mapping = map_ingredient(name)
        fdc = lookups.get(name) if api_key else None
        if fdc:
            nutrient_values = fdc["nutrients"]
            mapping = {
                "input": name, "matched_food": fdc["description"],
                 "confidence": "USDA candidate — review food state",
                "confidence_level": "high" if fdc["match_score"] >= 0.9 else "medium",
                "match_score": fdc["match_score"], "source": "USDA FoodData Central",
                "fdc_id": fdc["fdc_id"], "data_type": fdc["data_type"]
            }
            fdc_match_count += 1
            sources.add("USDA FoodData Central")
        elif local_mapping.get("matched_food"):
            nutrient_values = dict(zip(NUTRIENT_KEYS, LOCAL_FOODS[local_mapping["matched_food"]]))
            mapping = dict(local_mapping)
            mapping["confidence"] = "local reference match"
            mapping["confidence_level"] = "medium"
            mapping["match_score"] = None
            local_match_count += 1
            sources.add("Mise reference dataset")
            if api_key:
                mapping["fallback_reason"] = "USDA lookup unavailable or no sufficiently close result; local reference used."
        else:
            nutrient_values = None
            mapping = dict(local_mapping)
            unknown.append(name)

        if grams is None:
            quantity_unknown.append(name)
            mapping["quantity_warning"] = grams_warning or "Could not determine edible weight."
            mapping["weight_confidence"] = "low"
        else:
            mapping["grams"] = round(grams, 1)
            mapping["grams_method"] = grams_method
            mapping["weight_confidence"] = (
                "medium" if grams_method == "recipe-supplied gram estimate"
                else "medium" if "conversion" in (grams_method or "")
                else "low"
            )

        if nutrient_values is None:
            mapping["status"] = "unmatched — excluded from totals"
            mapping["confidence_level"] = "low"
            mapped.append(mapping)
            continue
        if grams is None:
            mapping["status"] = "matched food, unknown quantity — excluded from totals"
            mapped.append(mapping)
            continue

        contribution = {}
        missing_for_food = []
        for key in NUTRIENT_KEYS:
            value = nutrient_values.get(key)
            if value is None:
                missing_for_food.append(key)
                continue
            amount = float(value) * grams / 100.0
            totals[key] += amount
            known_counts[key] += 1
            contribution[key] = round(amount, 2)
        mapping["nutrition_contribution"] = contribution
        if missing_for_food:
            mapping["nutrients_missing_from_record"] = missing_for_food
        mapping["status"] = "included in totals"
        matched.append(name)
        mapped.append(mapping)

    per_serving = {}
    whole_recipe = {}
    nutrient_coverage = {}
    for key in NUTRIENT_KEYS:
        per_serving[key] = round(totals[key] / servings, 1) if known_counts[key] else None
        whole_recipe[key] = round(totals[key], 1) if known_counts[key] else None
        nutrient_coverage[key] = {
            "ingredients_with_value": known_counts[key],
            "ingredient_count": len(ingredients)
        }

    if not api_key:
        warnings.append("FDC_API_KEY is not configured; calculations use the local Mise reference dataset where possible.")
    if fdc_failures:
        warnings.append("Some USDA lookups failed; local reference matches were used where available.")
    if unknown:
        warnings.append("Unmatched ingredients are excluded from nutrition totals.")
    if quantity_unknown:
        warnings.append("Ingredients without a defensible gram conversion are excluded from totals.")
    if any(m.get("nutrients_missing_from_record") for m in mapped):
        warnings.append("Some matched food records do not provide every displayed nutrient; missing values are not treated as zero.")
    if not matched:
        warnings.append("No ingredients with both a food match and usable weight contributed to the totals.")

    coverage_denominator = max(1, len(valid_items))
    included_count = len(matched)
    ingredient_coverage = round(100 * included_count / coverage_denominator)
    nutrient_value_coverage = {
        key: round(100 * known_counts[key] / coverage_denominator)
        for key in NUTRIENT_KEYS
    }
    average_nutrient_coverage = round(
        sum(nutrient_value_coverage.values()) / max(1, len(nutrient_value_coverage))
    )
    fdc_high_confidence = sum(
        1 for item in mapped
        if item.get("source") == "USDA FoodData Central"
        and (item.get("match_score") or 0) >= 0.9
        and item.get("grams") is not None
    )
    if ingredient_coverage == 100 and fdc_high_confidence == len(valid_items) and not quantity_unknown:
        confidence_level = "high"
        confidence_label = "Higher confidence — USDA matches and weights resolved"
    elif ingredient_coverage >= 80 and not quantity_unknown and average_nutrient_coverage >= 80:
        confidence_level = "medium"
        confidence_label = "Moderate confidence — some values use reference estimates"
    else:
        confidence_level = "low"
        confidence_label = "Limited confidence — review ingredient matches and quantities"
    if local_match_count:
        warnings.append("Some ingredients use Mise's local reference values rather than USDA records.")
    if ingredient_coverage < 100:
        warnings.append(f"Nutrition includes {included_count} of {len(valid_items)} named ingredients; excluded ingredients may change the totals.")
    if confidence_level == "low":
        warnings.append("Nutrition confidence is limited. Review the ingredient match and quantity details before relying on these estimates.")

    return {
        "per_serving": per_serving,
        "whole_recipe": whole_recipe,
        "servings": servings,
        "ingredient_mappings": mapped,
        "matched_ingredients": matched,
        "unmatched_ingredients": unknown,
        "quantity_unresolved_ingredients": quantity_unknown,
        "coverage_percent": ingredient_coverage,
        "ingredient_coverage_percent": ingredient_coverage,
        "nutrient_value_coverage_percent": average_nutrient_coverage,
        "confidence": {"level": confidence_level, "label": confidence_label},
        "ingredient_match_counts": {
            "included": included_count,
            "usda": fdc_match_count,
            "local_reference": local_match_count,
            "total": len(valid_items)
        },
        "nutrient_coverage": nutrient_coverage,
        "nutrient_coverage_percent": nutrient_value_coverage,
        "data_sources": sorted(sources),
        "warnings": list(dict.fromkeys(warnings)),
        "calculation_method": "Nutrient values per 100 g × estimated edible ingredient grams; summed for the recipe and divided by servings.",
        "note": "Nutrition is an estimate, not a laboratory analysis. Accuracy depends on food matching, preparation state, edible weight, cooking losses, brands and serving size. Check package labels for branded foods and consult a qualified professional for medical dietary decisions."
    }

def validate_diet(ingredients, diet="No preference", exclusions=None):
    names=[clean_name(i.get("name","")) for i in ingredients]
    text=" ".join(names)
    flags=[]
    d=clean_name(diet)
    is_non_veg = "non vegetarian" in d or "non-vegetarian" in str(diet).lower()
    if "vegan" in d:
        for name in names:
            if any(re.search(r"\b"+re.escape(term)+r"\b", name) for term in VEGAN_BLOCK):
                flags.append({"type":"diet_conflict","ingredient":name,"message":"May conflict with a vegan preference."})
    elif "vegetarian" in d and not is_non_veg:
        for name in names:
            if any(re.search(r"\b"+re.escape(term)+r"\b", name) for term in VEGETARIAN_BLOCK):
                flags.append({"type":"diet_conflict","ingredient":name,"message":"May conflict with a vegetarian preference."})
    if "halal" in d:
        if any(x in text for x in ("pork","ham","bacon")):
            flags.append({"type":"diet_conflict","ingredient":"meat","message":"Potential conflict with halal preference; verify sourcing and preparation."})
    for excluded in exclusions or []:
        e=clean_name(excluded)
        group=ALLERGEN_GROUPS.get(e,{e})
        hits=[n for n in names if any(term in n for term in group)]
        if hits:
            flags.append({"type":"exclusion_conflict","ingredient":", ".join(hits),"message":f"Potential match for excluded item: {excluded}."})
    return {"passed":not flags,"flags":flags,
            "disclaimer":"Automated ingredient-name screening is not a guarantee of allergen safety. Check labels, cross-contact and preparation."}

def validate_recipe(recipe):
    issues=[]; warnings=[]
    ingredients=recipe.get("ingredients",[])
    steps=recipe.get("instructions",[])
    if not recipe.get("title"): issues.append("Recipe title is missing.")
    if not isinstance(ingredients,list) or not ingredients: issues.append("No ingredients were supplied.")
    if not isinstance(steps,list) or not steps: issues.append("No cooking instructions were supplied.")
    names=[clean_name(x.get("name","")) for x in ingredients if isinstance(x,dict)]
    if len(names)!=len(set(names)): warnings.append("Duplicate ingredient names found; quantities may need combining.")
    if len(ingredients)>35: warnings.append("Unusually large ingredient list; review recipe complexity.")
    for i,item in enumerate(ingredients):
        if not isinstance(item,dict) or not item.get("name"): issues.append(f"Ingredient {i+1} is missing a name."); continue
        if not item.get("quantity"): warnings.append(f"Quantity missing for {item['name']}.")
        g=item.get("grams")
        if g is not None:
            try:
                if float(g)<=0: issues.append(f"Non-positive gram quantity for {item['name']}.")
                elif float(g)>3000: warnings.append(f"Unusually large quantity for {item['name']}.")
            except (TypeError,ValueError): warnings.append(f"Unrecognised gram quantity for {item['name']}.")
    if isinstance(steps,list):
        if len(steps)<2: warnings.append("Recipe has fewer than two instructions.")
        if len(steps)>25: warnings.append("Recipe has an unusually high number of steps.")
        for i,s in enumerate(steps):
            if not isinstance(s,str) or len(s.strip())<8: warnings.append(f"Instruction {i+1} may be incomplete.")
    if recipe.get("servings") is not None:
        try:
            if int(recipe["servings"])<1: issues.append("Serving count must be at least one.")
        except (TypeError,ValueError): issues.append("Serving count is not a valid number.")
    return {"passed":not issues,"issues":issues,"warnings":warnings,
            "checks":{"has_title":bool(recipe.get("title")),"ingredient_count":len(ingredients) if isinstance(ingredients,list) else 0,
                      "instruction_count":len(steps) if isinstance(steps,list) else 0,
                      "quantities_present":sum(1 for x in ingredients if isinstance(x,dict) and x.get("quantity"))}}
