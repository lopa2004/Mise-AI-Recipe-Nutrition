import os, json
import httpx
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv()

# Approximate values per 100 g: kcal, protein, carbs, fat.
FOOD = {
 "chicken":(165,31,0,3.6),"paneer":(265,18,3.5,20),"tofu":(76,8,1.9,4.8),
 "rice":(130,2.7,28,.3),"potato":(77,2,17,.1),"tomato":(18,.9,3.9,.2),
 "onion":(40,1.1,9.3,.1),"egg":(143,13,.7,9.5),"lentil":(116,9,20,.4),
 "dal":(116,9,20,.4),"chickpea":(164,8.9,27,2.6),"spinach":(23,2.9,3.6,.4),
 "broccoli":(34,2.8,6.6,.4),"carrot":(41,.9,9.6,.2),"capsicum":(31,1,6,.3),
 "oats":(389,16.9,66.3,6.9),"flour":(364,10,76,1),"pasta":(157,5.8,30.9,.9),
 "milk":(61,3.2,4.8,3.3),"yogurt":(61,3.5,4.7,3.3),"oil":(884,0,0,100),
 "cheese":(402,25,1.3,33),"mushroom":(22,3.1,3.3,.3),"garlic":(149,6.4,33,.5),
 "lemon":(29,1.1,9.3,.3),"beans":(127,8.7,22.8,.5),"quinoa":(120,4.4,21.3,1.9),
 "fish":(128,26,0,2.7)
}

def nutrition(ingredients, servings):
    total = [0.0]*4
    matched = []
    for item in ingredients:
        name = item.get("name","").lower()
        grams = float(item.get("grams", 50) or 50)
        key = next((k for k in sorted(FOOD, key=len, reverse=True) if k in name), None)
        if key:
            matched.append(name)
            for i, v in enumerate(FOOD[key]):
                total[i] += v*grams/100
    return {"per_serving":{"calories":round(total[0]/servings),
        "protein_g":round(total[1]/servings,1),"carbs_g":round(total[2]/servings,1),
        "fat_g":round(total[3]/servings,1)},
        "matched_ingredients":matched,
        "note":"Approximate estimate from a small built-in food reference table. Unmatched ingredients and brand/cooking differences may not be represented."}

def demo(data):
    names = [x.strip().lower() for x in data.ingredients if x.strip()]
    base = names[:4]
    title = f"{data.cuisine if data.cuisine != 'Any' else 'Everyday'} {' & '.join(x.title() for x in base[:2])} Skillet"
    if data.diet.lower() in ("vegan","vegetarian"):
        title = f"{' & '.join(x.title() for x in base[:2])} Garden Bowl"
    items = [{"name":x,"quantity":"½ cup" if x in ("rice","lentil","dal") else "1 medium","grams":100} for x in base]
    extras = [{"name":"onion","quantity":"½ medium","grams":50},{"name":"garlic","quantity":"2 cloves","grams":6},
              {"name":"oil","quantity":"1 tbsp","grams":14},{"name":"ground cumin","quantity":"½ tsp","grams":1}]
    have = {x["name"] for x in items}
    items += [x for x in extras if x["name"] not in have]
    return {"title":title,"description":"A flexible, weeknight-friendly recipe built around the ingredients you have.",
      "cuisine":data.cuisine,"diet":data.diet,"servings":data.servings,"prep_minutes":10,
      "cook_minutes":min(data.max_minutes,25),"difficulty":"Easy","ingredients":items,
      "instructions":["Wash and prepare the ingredients. Dice vegetables into even pieces.",
      "Warm oil in a pan over medium heat. Add onion and cook until softened.",
      "Add garlic and cumin; stir briefly until fragrant.",
      "Add the main ingredients and a splash of water. Season, cover and cook until tender.",
      "Taste, adjust seasoning and serve warm."],
      "tips":["Add water gradually to control texture.","Taste before adding more salt."],"source_mode":"demo"}

async def generate(data):
    key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()

    # Demo mode is explicit: it is never used as a silent fallback for API failures.
    if not key:
        return demo(data)

    prompt = f"""Create one practical home-cooking recipe. Return ONLY valid JSON with keys:
title, description, cuisine, diet, servings, prep_minutes, cook_minutes, difficulty,
ingredients (array of objects: name, quantity, grams), instructions (array of strings), tips (array).
User ingredients: {data.ingredients}
{f"Requested dish to create: {data.preferred_dish}. Make this specific dish, not a list of alternatives." if data.preferred_dish else ""}
{f"Where practical, favour these ingredients: {data.favourite_ingredients}." if getattr(data, "favourite_ingredients", []) else ""}
Diet: {data.diet}; STRICT ALLERGENS / EXCLUSIONS / DISLIKED INGREDIENTS: {data.allergies}
{f"Current mood / craving (optional): {data.mood}. Let this meaningfully shape the dish type, texture, flavour and comfort level, while using the available ingredients. Do not infer or make medical claims from the mood." if getattr(data, "mood", None) else ""}
{f"Personalisation signals from the user's saved profile and feedback: {data.personalisation_context}" if getattr(data, "personalisation_context", "") else ""}
{f"Preferred cuisines from the user's profile and positive feedback: {data.preferred_cuisines}. Favour these when they fit the ingredients and request." if getattr(data, "preferred_cuisines", []) else ""}
HARD CONSTRAINT: Do not use any excluded ingredient in the recipe title, description, ingredient list, substitutions, garnish, sauce, or serving suggestions. Treat every listed item as prohibited. Allergies, exclusions and the selected diet always take priority over mood and personalisation. If an ingredient is commonly present in a prepared product, choose a clearly safe alternative or omit it. Do not suggest an excluded ingredient as optional.
Cuisine: {data.cuisine}; servings: {data.servings}; maximum total minutes: {data.max_minutes}.
{f"STRICT AFFORDABILITY CONSTRAINT: target maximum INR {data.budget_per_person} per serving (total recipe maximum INR {data.budget_per_person * data.servings}). Prefer low-cost common Indian ingredients, avoid costly additions, and keep quantities realistic. The application will independently calculate and validate prices; do not invent or state prices." if getattr(data, "budget_per_person", None) is not None else ""}
Use supplied ingredients as focus. Respect diet and exclusions. No medical claims. Realistic quantities and clear steps.
grams means estimated edible ingredient mass for the whole recipe."""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a careful culinary assistant. Return a valid JSON object only. Do not include markdown fences."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.6,
        "response_format": {"type": "json_object"},
        "max_completion_tokens": 4096,
        "reasoning_effort": "low",
        "include_reasoning": False
    }
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json=payload
            )
        if response.is_error:
            try:
                detail = response.json().get("error", {}).get("message", response.text)
            except Exception:
                detail = response.text
            raise HTTPException(status_code=502, detail=f"Groq API error ({response.status_code}): {detail}")

        body = response.json()
        content = body["choices"][0]["message"].get("content")
        if not content:
            raise ValueError("Groq returned an empty message. Try again or use a different model.")
        recipe = json.loads(content)
        required = ("title", "ingredients", "instructions")
        if not all(k in recipe for k in required):
            raise ValueError("Groq returned incomplete recipe data.")
        if not isinstance(recipe["ingredients"], list) or not isinstance(recipe["instructions"], list):
            raise ValueError("Groq returned an invalid recipe structure.")
        recipe.setdefault("description", "A recipe generated for the ingredients and preferences you provided.")
        recipe.setdefault("cuisine", data.cuisine)
        recipe.setdefault("diet", data.diet)
        recipe.setdefault("servings", data.servings)
        recipe.setdefault("prep_minutes", 10)
        recipe.setdefault("cook_minutes", 20)
        recipe.setdefault("difficulty", "Easy")
        recipe.setdefault("tips", [])
        recipe["source_mode"] = "groq"
        return recipe
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Groq request timed out. Please try again.")
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Could not parse Groq's recipe response: {exc}")
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Could not connect to Groq: {exc}")


async def chef_reply(recipe, step_index, current_step, question):
    key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    if not key:
        raise HTTPException(status_code=503, detail="Groq is not configured. Add GROQ_API_KEY to your .env file.")
    context = {
        "recipe_title": recipe.get("title"),
        "ingredients": recipe.get("ingredients", []),
        "instructions": recipe.get("instructions", []),
        "current_step_number": step_index + 1,
        "current_instruction": current_step
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": (
                "You are Mise's practical cooking coach. Answer the user's question using the supplied recipe context. "
                "Be concise, clear and encouraging. Give actionable guidance. Do not invent ingredients as if they are present. "
                "For food safety questions, recommend reliable temperature checks and never claim a visual appearance proves safety. "
                "If a requested change may affect texture, taste or cooking time, explain the trade-off."
            )},
            {"role": "user", "content": "Recipe context:\n" + json.dumps(context, ensure_ascii=False) +
             "\nUser question: " + question}
        ],
        "temperature": 0.4,
        "max_completion_tokens": 1200,
        "reasoning_effort": "low",
        "include_reasoning": False
    }
    try:
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json=payload
            )
        if response.is_error:
            try:
                detail = response.json().get("error", {}).get("message", response.text)
            except Exception:
                detail = response.text
            raise HTTPException(status_code=502, detail=f"Groq AI Chef error ({response.status_code}): {detail}")
        content = response.json()["choices"][0]["message"].get("content")
        if not content:
            raise HTTPException(status_code=502, detail="AI Chef returned an empty response. Please try again.")
        return content.strip()
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="AI Chef timed out. Please try again.")
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Could not connect to Groq: {exc}")


async def generate_options(data, count=4):
    """Generate up to four distinct recipe choices in one Groq request."""
    key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    if not key:
        # Explicit demo mode still returns distinct choices, never disguised as Groq.
        base = demo(data)
        variants = [
            ("Quick skillet", "Skillet"),
            ("Comfort bowl", "Bowl"),
            ("Spiced curry", "Curry"),
            ("Light sauté", "Sauté")
        ]
        results = []
        for idx, (prefix, suffix) in enumerate(variants[:count]):
            item = json.loads(json.dumps(base))
            item["title"] = f"{' & '.join(x.title() for x in data.ingredients[:2])} {suffix}"
            item["description"] = [
                "A quick, practical option built around your available ingredients.",
                "A comforting bowl with a balanced mix of your ingredients.",
                "A warmly spiced option adapted to your kitchen.",
                "A lighter preparation that keeps the ingredients in focus."
            ][idx]
            item["source_mode"] = "demo"
            results.append(item)
        return results

    dish_hint = f"Preferred dish concept: {data.preferred_dish}." if data.preferred_dish else ""
    favourites = getattr(data, "favourite_ingredients", [])
    favourite_hint = f"Where practical, favour these ingredients: {favourites}." if favourites else ""
    mood_hint = (f"Current mood / craving (optional): {data.mood}. Make the options respond to this intent through dish type, texture, flavour and comfort level. Do not infer medical needs or make health claims." if getattr(data, "mood", None) else "")
    personalisation_hint = f"Personalisation signals from saved profile and feedback: {data.personalisation_context}." if getattr(data, "personalisation_context", "") else ""
    cuisine_hint = f"Preferred cuisines from the user's profile and positive feedback: {data.preferred_cuisines}. Favour them where suitable." if getattr(data, "preferred_cuisines", []) else ""
    prompt = f"""Create exactly {count} DISTINCT practical home-cooking recipe options as a JSON object with one key named recipes, whose value is an array of recipe objects.
Each recipe object must contain: title, description, cuisine, diet, servings, prep_minutes, cook_minutes, difficulty,
ingredients (array of objects with name, quantity, grams), instructions (array of strings), tips (array).
The four options must be genuinely different in cooking method, flavour profile or dish type, not just renamed copies.
User ingredients: {data.ingredients}
Diet: {data.diet}; STRICT ALLERGENS / EXCLUSIONS / DISLIKED INGREDIENTS: {data.allergies}
HARD CONSTRAINT: Do not use any excluded ingredient in the recipe title, description, ingredient list, substitutions, garnish, sauce, or serving suggestions. Treat every listed item as prohibited. Allergies, exclusions and the selected diet always take priority over mood and personalisation. If an ingredient is commonly present in a prepared product, choose a clearly safe alternative or omit it. Do not suggest an excluded ingredient as optional.
Cuisine: {data.cuisine}; servings: {data.servings}; maximum total minutes: {data.max_minutes}.
{f"STRICT AFFORDABILITY CONSTRAINT: target maximum INR {data.budget_per_person} per serving (total recipe maximum INR {data.budget_per_person * data.servings}). Prefer low-cost common Indian ingredients, avoid costly additions, and keep quantities realistic. The application will independently calculate and validate prices; do not invent or state prices." if getattr(data, "budget_per_person", None) is not None else ""}
{dish_hint}
{favourite_hint}
{mood_hint}
{personalisation_hint}
{cuisine_hint}
Use the user's ingredients as the focus. Respect diet and exclusions. Do not include excluded ingredients.
Keep quantities realistic and instructions complete. grams means estimated edible ingredient mass for the whole recipe.
Return four compact but complete options. Keep each recipe to 5–7 concise cooking steps and avoid unnecessary prose.
"""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are Mise, a careful culinary assistant. Return valid JSON only, without markdown fences. Never claim a recipe is allergen-free without verification."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.75,
        "response_format": {"type": "json_object"},
        "max_completion_tokens": 4000,
        "reasoning_effort": "low",
        "include_reasoning": False
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(42.0, connect=6.0)) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json=payload
            )
        if response.is_error:
            try:
                detail = response.json().get("error", {}).get("message", response.text)
            except Exception:
                detail = response.text
            raise HTTPException(status_code=502, detail=f"Groq API error ({response.status_code}): {detail}")
        body = response.json()
        content = body["choices"][0]["message"].get("content")
        if not content:
            raise ValueError("Groq returned an empty recipe list.")
        parsed = json.loads(content)
        # Some Groq model responses return a top-level JSON array even when
        # json_object is requested. Accept both supported shapes.
        if isinstance(parsed, list):
            recipes = parsed
        elif isinstance(parsed, dict):
            recipes = parsed.get("recipes")
            if recipes is None:
                recipes = parsed.get("options", parsed.get("recipe_options"))
            if recipes is None:
                # Accept a single recipe object only as a one-item list; the
                # endpoint will still enforce the minimum of two distinct options.
                recipes = [parsed] if parsed.get("title") else []
        else:
            raise ValueError("Groq returned neither a recipe list nor a recipe object.")
        if not isinstance(recipes, list):
            raise ValueError("Groq returned an invalid recipes list.")
        clean = []
        seen = set()
        for recipe in recipes:
            if not isinstance(recipe, dict) or not recipe.get("title"):
                continue
            if not isinstance(recipe.get("ingredients"), list):
                continue
            # Normalise common LLM field variations before downstream validation.
            normalised_ingredients = []
            for ing in recipe.get("ingredients", []):
                if isinstance(ing, str):
                    normalised_ingredients.append({"name": ing, "quantity": "as needed"})
                elif isinstance(ing, dict):
                    name = ing.get("name") or ing.get("ingredient") or ing.get("item") or ing.get("food")
                    if not name:
                        continue
                    normalised_ingredients.append({
                        **ing, "name": str(name),
                        "quantity": ing.get("quantity") or ing.get("amount") or ing.get("measure") or "as needed",
                        "grams": ing.get("grams") or ing.get("weight_g")
                    })
            steps = recipe.get("instructions") or recipe.get("steps") or recipe.get("method")
            if isinstance(steps, str):
                steps = [x.strip() for x in re.split(r"\n+|(?<=\.)\s+(?=[A-Z])", steps) if x.strip()]
            if not isinstance(steps, list):
                continue
            normalised_steps = []
            for step in steps:
                if isinstance(step, str):
                    normalised_steps.append(step)
                elif isinstance(step, dict):
                    text = step.get("instruction") or step.get("step") or step.get("description")
                    if text: normalised_steps.append(str(text))
            if not normalised_ingredients or not normalised_steps:
                continue
            recipe["ingredients"] = normalised_ingredients
            recipe["instructions"] = normalised_steps
            raw_servings = recipe.get("servings", data.servings)
            try:
                recipe["servings"] = int(re.search(r"\\d+", str(raw_servings)).group())
            except Exception:
                recipe["servings"] = int(data.servings)
            title_key = recipe["title"].strip().lower()
            if title_key in seen:
                continue
            seen.add(title_key)
            recipe.setdefault("description", "A recipe generated for your ingredients and preferences.")
            recipe.setdefault("cuisine", data.cuisine)
            recipe.setdefault("diet", data.diet)
            recipe.setdefault("servings", data.servings)
            recipe.setdefault("prep_minutes", 10)
            recipe.setdefault("cook_minutes", 20)
            recipe.setdefault("difficulty", "Easy")
            recipe.setdefault("tips", [])
            recipe["source_mode"] = "groq"
            recipe["nutrition"] = nutrition(recipe.get("ingredients", []), int(recipe.get("servings", data.servings)))
            clean.append(recipe)
        if len(clean) < 1:
            raise HTTPException(status_code=502, detail="Groq did not return a complete recipe option. Please retry or simplify your ingredients/preferences.")
        return clean[:4]
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Groq recipe options request timed out. Please try again.")
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Could not parse Groq recipe options: {exc}")
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Could not connect to Groq: {exc}")


async def adapt_discovered_recipe(source):
    """Turn a retrieved dataset record into Mise's normal Groq recipe shape."""
    key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    if not key:
        raise HTTPException(status_code=503, detail="Groq is not configured. Add GROQ_API_KEY to your .env file.")
    context = {"title": source.get("title"), "cuisine": source.get("cuisine"), "diet": source.get("diet"),
               "ingredients": source.get("ingredients_text"), "instructions": source.get("instructions_text"),
               "source": source.get("source"), "quality_flags": (source.get("quality") or {}).get("flags", [])}
    prompt = """Create one complete practical Mise recipe inspired by this retrieved source record.
Return JSON only with keys: title, description, cuisine, diet, servings, prep_minutes, cook_minutes, difficulty,
ingredients (array of objects with name, quantity, grams), instructions (array of strings), tips (array), adaptation_notes (array).
Keep the response concise: 5–7 clear steps, realistic quantities, and brief tips.
The source record is reference material, not guaranteed accurate. Preserve the dish identity and use source ingredients/instructions where useful. Clean up formatting and quantities. If source instructions are incomplete, fill only necessary missing cooking steps using standard culinary technique and disclose this in adaptation_notes. Do not claim reconstructed steps were in the source. Do not invent precise timings or nutrition facts. Provide a coherent, safe, home-cookable recipe.
SOURCE RECORD:\n""" + json.dumps(context, ensure_ascii=False)
    payload = {"model": model, "messages": [
        {"role": "system", "content": "You are Mise, a careful culinary assistant. Return valid JSON only, no markdown."},
        {"role": "user", "content": prompt}], "temperature": 0.45,
        "response_format": {"type": "json_object"}, "max_completion_tokens": 2400,
        "reasoning_effort": "low", "include_reasoning": False}
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(35.0, connect=6.0)) as client:
            response = await client.post("https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"}, json=payload)
        if response.is_error:
            try: detail = response.json().get("error", {}).get("message", response.text)
            except Exception: detail = response.text
            raise HTTPException(status_code=502, detail=f"Groq recipe adaptation error ({response.status_code}): {detail}")
        content = response.json()["choices"][0]["message"].get("content")
        recipe = json.loads(content or "{}")
        if not recipe.get("title") or not isinstance(recipe.get("ingredients"), list) or not recipe.get("instructions"):
            raise ValueError("Groq returned an incomplete recipe.")
        recipe.setdefault("description", "A Mise recipe inspired by the retrieved source.")
        recipe.setdefault("cuisine", source.get("cuisine") or "Any")
        recipe.setdefault("diet", source.get("diet") or "No preference")
        recipe.setdefault("servings", 2); recipe.setdefault("prep_minutes", 15)
        recipe.setdefault("cook_minutes", 25); recipe.setdefault("difficulty", "Easy")
        recipe.setdefault("tips", []); recipe.setdefault("adaptation_notes", [])
        recipe["source_mode"] = "groq"
        recipe["discovery_source"] = {"recipe_id": source.get("recipe_id"), "source": source.get("source"),
            "original_title": source.get("title"), "source_complete": bool(source.get("is_content_complete"))}
        return recipe
    except HTTPException: raise
    except httpx.TimeoutException: raise HTTPException(status_code=504, detail="Groq recipe adaptation timed out. Please try again.")
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Could not process Groq's adapted recipe: {exc}")
    except httpx.HTTPError as exc: raise HTTPException(status_code=502, detail=f"Could not connect to Groq: {exc}")


async def generate_daily_recipes(profile, feedback, count=3):
    """Generate personalised daily recipes, separate from ingredient-led generation."""
    key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    if not key:
        raise HTTPException(status_code=503, detail="Groq is not configured. Add GROQ_API_KEY to your .env file.")
    prompt = f"""Create exactly {count} distinct personalised Recipes of the Day for this Mise user.
Return a JSON object with key recipes, an array of recipe objects. Each recipe must have title, description, cuisine, diet, servings, prep_minutes, cook_minutes, difficulty, ingredients (objects with name, quantity, grams), instructions (strings), and tips (array).
User profile: {json.dumps(profile, ensure_ascii=False)}
Recent recipe feedback: {json.dumps(feedback, ensure_ascii=False)}
Personalise around preferred cuisines, diet, favourite ingredients and positive feedback. Avoid disliked ingredients and ingredients from negative feedback. These are inspiration recipes, not restricted to ingredients currently on hand. Make them distinct, realistic and complete. Never claim allergen-free."""
    payload = {"model": model, "messages": [
        {"role": "system", "content": "You are Mise's personal culinary curator. Return valid JSON only, without markdown."},
        {"role": "user", "content": prompt}], "temperature": 0.75,
        "response_format": {"type": "json_object"}, "max_completion_tokens": 8192,
        "reasoning_effort": "low", "include_reasoning": False}
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(55.0, connect=8.0)) as client:
            response = await client.post("https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"}, json=payload)
        if response.is_error:
            try: detail = response.json().get("error", {}).get("message", response.text)
            except Exception: detail = response.text
            raise HTTPException(status_code=502, detail=f"Groq daily recipe error ({response.status_code}): {detail}")
        content = response.json()["choices"][0]["message"].get("content")
        parsed = json.loads(content or "{}")
        recipes = parsed.get("recipes", []) if isinstance(parsed, dict) else []
        clean=[]; seen=set()
        for r in recipes:
            if not isinstance(r, dict) or not r.get("title") or not isinstance(r.get("ingredients"), list) or not isinstance(r.get("instructions"), list): continue
            title = str(r["title"]).strip().lower()
            if title in seen: continue
            seen.add(title)
            r.setdefault("description", "A recipe selected for your kitchen preferences.")
            r.setdefault("cuisine", "Any"); r.setdefault("diet", profile.get("diet", "No preference"))
            r.setdefault("servings", 2); r.setdefault("prep_minutes", 15); r.setdefault("cook_minutes", 25)
            r.setdefault("difficulty", "Easy"); r.setdefault("tips", []); r["source_mode"]="groq"
            clean.append(r)
        if len(clean) < 2: raise ValueError("Groq returned fewer than two complete daily recipes.")
        return clean[:count]
    except HTTPException: raise
    except httpx.TimeoutException: raise HTTPException(status_code=504, detail="Daily recipe generation timed out. Please retry.")
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Could not process daily recipes: {exc}")
    except httpx.HTTPError as exc: raise HTTPException(status_code=502, detail=f"Could not connect to Groq: {exc}")


async def recipe_chat_reply(recipe, question):
    key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    if not key: raise HTTPException(status_code=503, detail="Groq is not configured. Add GROQ_API_KEY to your .env file.")
    context = {k: recipe.get(k) for k in ("title", "description", "ingredients", "instructions", "servings", "diet", "cuisine", "tips", "adaptation_notes")}
    payload = {"model": model, "messages": [
        {"role": "system", "content": "You are Mise's recipe-specific AI Chef. Answer using the exact recipe context. Help with substitutions, scaling, techniques and troubleshooting. Do not claim an ingredient is present if it is not. Explain trade-offs. For food safety, give safe temperature guidance and do not rely on appearance alone."},
        {"role": "user", "content": "Recipe context:\n" + json.dumps(context, ensure_ascii=False) + "\nQuestion: " + question}],
        "temperature": 0.4, "max_completion_tokens": 1200, "reasoning_effort": "low", "include_reasoning": False}
    try:
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": f"Bearer {key}"}, json=payload)
        if response.is_error:
            try: detail=response.json().get("error",{}).get("message",response.text)
            except Exception: detail=response.text
            raise HTTPException(status_code=502, detail=f"Groq AI Chef error ({response.status_code}): {detail}")
        answer=response.json()["choices"][0]["message"].get("content")
        if not answer: raise HTTPException(status_code=502, detail="AI Chef returned an empty response.")
        return answer.strip()
    except HTTPException: raise
    except httpx.TimeoutException: raise HTTPException(status_code=504, detail="AI Chef timed out. Please try again.")
    except httpx.HTTPError as exc: raise HTTPException(status_code=502, detail=f"Could not connect to Groq: {exc}")
