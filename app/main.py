import json
import asyncio
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Header, Request, Response
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from datetime import timedelta
import os, time, secrets, hashlib
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from .database import Base, engine, get_db
from .models import User, RefreshSession, SavedRecipe, CookingSession, UserPreference, RecipeFeedback, PantryItem, ShoppingListItem, MealPlanEntry, DailyRecipeBatch, NutritionTarget, UserIngredientPrice
from .schemas import RegisterIn, LoginIn, PasswordChangeIn, PasswordRecoveryIn, AccountDeleteIn, GenerateIn, SaveIn, CookingSessionIn, CookingProgressIn, ChefChatIn, PreferenceIn, FeedbackIn, PantryItemIn, ShoppingItemIn, ShoppingUpdateIn, MealPlanIn, RecipeChatIn, ShoppingCostIn, IngredientPriceUpdateIn
from .security import hash_password, verify_password, create_access_token, decode_token, decode_access_payload, create_refresh_token, hash_refresh_token, validate_password
from .recipe_engine import generate, generate_options, nutrition, chef_reply, adapt_discovered_recipe, generate_daily_recipes, recipe_chat_reply
from .intelligence import analyse_nutrition, validate_diet, validate_recipe
from .budget import estimate_recipe, evaluate_budget, _CATALOG
from .recipe_discovery.search import search_recipes, get_recipe
from .recipe_discovery.indexer import get_index_status

Base.metadata.create_all(bind=engine)

# Additive SQLite migration: preserves existing user data and old installations.
def _ensure_shopping_columns():
    from sqlalchemy import inspect, text
    if engine.dialect.name == "sqlite":
        with engine.begin() as conn:
            if inspect(engine).has_table("shopping_list_items"):
                cols = {c["name"] for c in inspect(engine).get_columns("shopping_list_items")}
                for name, sql_type in (("estimated_cost", "FLOAT"), ("actual_cost", "FLOAT"), ("purchased_at", "DATETIME")):
                    if name not in cols:
                        conn.execute(text(f"ALTER TABLE shopping_list_items ADD COLUMN {name} {sql_type}"))
            if inspect(engine).has_table("users"):
                user_cols = {c["name"] for c in inspect(engine).get_columns("users")}
                if "token_version" not in user_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0"))
                if "recovery_code_hash" not in user_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN recovery_code_hash VARCHAR(64)"))

_ensure_shopping_columns()
app = FastAPI(title="Mise — AI Recipe Studio")
STATIC = Path(__file__).parent / "static"

allowed_origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "").split(",") if x.strip()]
if allowed_origins:
    app.add_middleware(CORSMiddleware, allow_origins=allowed_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type"])
_RATE_BUCKETS = {}

@app.middleware("http")
async def security_middleware(request: Request, call_next):
    max_bytes = int(os.getenv("MAX_REQUEST_BYTES", "2097152"))
    try:
        if int(request.headers.get("content-length", "0")) > max_bytes:
            return Response("Request body too large.", status_code=413)
    except ValueError:
        return Response("Invalid Content-Length.", status_code=400)
    path = request.url.path
    is_auth_route = path in {"/api/auth/login", "/api/auth/register", "/api/auth/recover"}
    is_ai_route = request.method == "POST" and (path.endswith(("/generate", "/generate-options", "/chat")) or path == "/api/recipes/daily/refresh")
    if is_auth_route or is_ai_route:
        limit = int(os.getenv("AUTH_RATE_LIMIT", "10")) if is_auth_route else int(os.getenv("AI_RATE_LIMIT", "20"))
        key = (request.client.host if request.client else "unknown", path)
        now = time.time()
        hits = [t for t in _RATE_BUCKETS.get(key, []) if now - t < 60]
        if len(hits) >= limit:
            return Response("Too many requests. Please wait and try again.", status_code=429, headers={"Retry-After": "60"})
        hits.append(now)
        _RATE_BUCKETS[key] = hits
    if os.getenv("REQUIRE_HTTPS", "false").lower() == "true" and request.headers.get("x-forwarded-proto", request.url.scheme) != "https":
        return Response("HTTPS is required.", status_code=400)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; script-src 'self' 'unsafe-inline'; connect-src 'self' https:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response



def auth_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Please sign in.")
    raw = authorization.split(" ", 1)[1]
    payload = decode_access_payload(raw)
    uid = decode_token(raw)
    user = db.query(User).filter(User.id == uid).first() if uid else None
    if not user or payload is None or payload.get("ver", 0) != user.token_version:
        raise HTTPException(401, "Session expired. Please sign in again.")
    return user

def _issue_session(user: User, response: Response, db: Session):
    raw_refresh = create_refresh_token()
    db.add(RefreshSession(user_id=user.id, token_hash=hash_refresh_token(raw_refresh),
                          expires_at=datetime.utcnow() + timedelta(days=14)))
    db.commit()
    response.set_cookie("mise_refresh", raw_refresh, httponly=True, secure=os.getenv("COOKIE_SECURE", "false").lower()=="true",
                        samesite="strict", max_age=14*24*60*60, path="/api/auth")
    return {"access_token": create_access_token(user.id, user.token_version), "name": user.name, "email": user.email}

@app.get("/")
def home(): return FileResponse(STATIC / "index.html")




def apply_generation_personalisation(p: GenerateIn, user: User, db: Session):
    """Attach compact, server-derived taste signals without changing user constraints."""
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    saved_cuisines = json.loads(pref.cuisines_json or "[]") if pref else []
    saved_favourites = json.loads(pref.favourite_ingredients_json or "[]") if pref else []
    saved_dislikes = json.loads(pref.disliked_ingredients_json or "[]") if pref else []
    feedback = db.query(RecipeFeedback).filter(RecipeFeedback.user_id == user.id).order_by(RecipeFeedback.created_at.desc()).limit(100).all()

    cuisine_weights = {}
    ingredient_weights = {}
    negative_cuisine_weights = {}
    negative_ingredient_weights = {}
    for row in feedback:
        try:
            names = json.loads(row.ingredients_json or "[]")
        except (TypeError, ValueError):
            names = []
        if row.reaction in ("loved", "liked", "cooked"):
            weight = 3 if row.reaction == "loved" else 2 if row.reaction == "cooked" else 1
            if row.cuisine and row.cuisine != "Any":
                cuisine_weights[row.cuisine] = cuisine_weights.get(row.cuisine, 0) + weight
            for name in names:
                name = str(name).strip().lower()
                if name:
                    ingredient_weights[name] = ingredient_weights.get(name, 0) + weight
        elif row.reaction == "not_for_me":
            if row.cuisine and row.cuisine != "Any":
                negative_cuisine_weights[row.cuisine] = negative_cuisine_weights.get(row.cuisine, 0) + 1
            for name in names:
                name = str(name).strip().lower()
                if name:
                    negative_ingredient_weights[name] = negative_ingredient_weights.get(name, 0) + 1

    learned_favourites = [name for name, _ in sorted(ingredient_weights.items(), key=lambda item: (-item[1], item[0]))[:12]]
    p.favourite_ingredients = list(dict.fromkeys([str(x).strip().lower() for x in saved_favourites + learned_favourites if str(x).strip()]))[:40]
    p.preferred_cuisines = list(dict.fromkeys([str(x).strip() for x in saved_cuisines if str(x).strip()]))
    for cuisine, _ in sorted(cuisine_weights.items(), key=lambda item: (-item[1], item[0])):
        if cuisine not in p.preferred_cuisines:
            p.preferred_cuisines.append(cuisine)
        if len(p.preferred_cuisines) >= 8:
            break

    # Keep explicit exclusions and ingredients repeatedly disliked by the user as hard exclusions.
    p.allergies = list(dict.fromkeys([str(x).strip().lower() for x in (p.allergies or []) + saved_dislikes if str(x).strip()]))[:60]
    # Cuisine dislikes are soft signals: one disliked dish must not blacklist an entire cuisine.
    repeated_dislikes = [c for c, count in negative_cuisine_weights.items() if count >= 3]
    repeated_ingredient_dislikes = [name for name, count in negative_ingredient_weights.items() if count >= 2]
    p.personalisation_context = (
        "Prioritise saved favourite ingredients and cuisines when they fit the current request. "
        "Do not force them if they conflict with the user's current ingredients, mood, selected cuisine, diet or time. "
        + (f"Cuisines receiving repeated negative feedback (softly de-prioritise, do not hard-ban): {repeated_dislikes}. " if repeated_dislikes else "")
        + (f"The user has positively responded to ingredients such as: {learned_favourites[:8]}. " if learned_favourites else "")
        + (f"Ingredients appearing repeatedly in recipes marked 'not for me' (softly avoid where practical, not allergy claims): {repeated_ingredient_dislikes[:10]}. " if repeated_ingredient_dislikes else "")
    )[:1200]
    if pref and (not p.diet or p.diet == "No preference") and pref.diet != "No preference":
        p.diet = pref.diet
    return p


@app.get("/api/discovery/status")
def discovery_status(u: User = Depends(auth_user)):
    return get_index_status()

@app.get("/api/discovery/recipes")
def discover_recipes(
    q: str = "",
    cuisine: str = "all",
    diet: str = "all",
    page: int = 1,
    page_size: int = 12,
    complete_only: bool = False,
    u: User = Depends(auth_user),
):
    """Search the separately indexed Hugging Face recipe dataset."""
    try:
        return search_recipes(q, cuisine, diet, page, page_size, complete_only)
    except FileNotFoundError as exc:
        raise HTTPException(503, str(exc))
    except Exception as exc:
        raise HTTPException(500, "Recipe discovery search failed.")

@app.get("/api/discovery/recipes/{recipe_id}")
def discover_recipe_detail(recipe_id: str, u: User = Depends(auth_user)):
    try:
        recipe = get_recipe(recipe_id)
    except FileNotFoundError as exc:
        raise HTTPException(503, str(exc))
    if recipe is None:
        raise HTTPException(404, "Recipe not found.")
    return recipe

@app.post("/api/auth/register")
def register(p: RegisterIn, response: Response, db: Session = Depends(get_db)):
    email = p.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "Account already exists.")
    try:
        password_hash = hash_password(p.password)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    recovery_code = secrets.token_urlsafe(24)
    u = User(name=p.name.strip(), email=email, password_hash=password_hash,
             recovery_code_hash=hashlib.sha256(recovery_code.encode()).hexdigest())
    db.add(u); db.commit(); db.refresh(u)
    result = _issue_session(u, response, db)
    result["recovery_code"] = recovery_code
    result["recovery_code_notice"] = "Save this code somewhere safe. It is shown only once and cannot be recovered."
    return result

@app.post("/api/auth/login")
def login(p: LoginIn, response: Response, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.email == p.email.lower()).first()
    if not u or not verify_password(p.password, u.password_hash):
        raise HTTPException(401, "Incorrect email or password.")
    return _issue_session(u, response, db)

@app.post("/api/auth/refresh")
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    raw = request.cookies.get("mise_refresh")
    if not raw:
        raise HTTPException(401, "Please sign in again.")
    session = db.query(RefreshSession).filter(RefreshSession.token_hash == hash_refresh_token(raw)).first()
    if not session or session.expires_at < datetime.utcnow():
        if session: db.delete(session); db.commit()
        response.delete_cookie("mise_refresh", path="/api/auth")
        raise HTTPException(401, "Refresh session expired. Please sign in again.")
    user = db.query(User).filter(User.id == session.user_id).first()
    db.delete(session)
    if not user:
        db.commit(); raise HTTPException(401, "Account not found.")
    db.commit()
    return _issue_session(user, response, db)

@app.post("/api/auth/logout")
def logout(request: Request, response: Response, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    # Revoke all sessions and current access tokens for this account.
    u.token_version += 1
    db.query(RefreshSession).filter(RefreshSession.user_id == u.id).delete(synchronize_session=False)
    db.commit()
    response.delete_cookie("mise_refresh", path="/api/auth")
    return {"message": "Signed out."}

@app.post("/api/account/change-password")
def change_password(p: PasswordChangeIn, response: Response, request: Request,
                    u: User = Depends(auth_user), db: Session = Depends(get_db)):
    if not verify_password(p.current_password, u.password_hash):
        raise HTTPException(400, "Current password is incorrect.")
    if p.current_password == p.new_password:
        raise HTTPException(422, "Choose a password different from your current password.")
    try:
        new_hash = hash_password(p.new_password)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    u.password_hash = new_hash
    u.token_version += 1
    db.query(RefreshSession).filter(RefreshSession.user_id == u.id).delete(synchronize_session=False)
    db.commit()
    response.delete_cookie("mise_refresh", path="/api/auth")
    return {"message": "Password updated. Please sign in again."}

@app.post("/api/auth/recover")
def recover_password(p: PasswordRecoveryIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == p.email.lower()).first()
    supplied = hashlib.sha256(p.recovery_code.strip().encode()).hexdigest()
    if not user or not user.recovery_code_hash or not secrets.compare_digest(user.recovery_code_hash, supplied):
        raise HTTPException(400, "Email or recovery code is incorrect.")
    try:
        user.password_hash = hash_password(p.new_password)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    user.recovery_code_hash = None
    user.token_version += 1
    db.query(RefreshSession).filter(RefreshSession.user_id == user.id).delete(synchronize_session=False)
    db.commit()
    response.delete_cookie("mise_refresh", path="/api/auth")
    return {"message": "Password reset successfully. Please sign in with your new password."}


@app.post("/api/account/recovery-code")
def regenerate_recovery_code(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    code = secrets.token_urlsafe(24)
    u.recovery_code_hash = hashlib.sha256(code.encode()).hexdigest()
    db.commit()
    return {"recovery_code": code, "notice": "Save this code securely. It will only be shown once."}


@app.delete("/api/account")
def delete_account(p: AccountDeleteIn, response: Response, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    if p.confirmation != "DELETE" or not verify_password(p.password, u.password_hash):
        raise HTTPException(400, "Password or confirmation is incorrect.")
    # Explicitly remove all account-owned rows; this also works with existing SQLite databases.
    for model in (SavedRecipe, CookingSession, UserPreference, RecipeFeedback, PantryItem,
                  ShoppingListItem, MealPlanEntry, DailyRecipeBatch, NutritionTarget, RefreshSession, UserIngredientPrice):
        db.query(model).filter(model.user_id == u.id).delete(synchronize_session=False)
    db.delete(u)
    db.commit()
    response.delete_cookie("mise_refresh", path="/api/auth")
    return {"message": "Account deleted."}


@app.get("/api/me")
def me(u: User = Depends(auth_user)): return {"name":u.name,"email":u.email}



@app.post("/api/discovery/recipes/{recipe_id}/generate")
async def generate_discovered_recipe(recipe_id: str, u: User = Depends(auth_user)):
    try:
        source = get_recipe(recipe_id)
    except FileNotFoundError as exc:
        raise HTTPException(503, str(exc))
    if source is None:
        raise HTTPException(404, "Recipe not found.")
    recipe = await adapt_discovered_recipe(source)
    quality = validate_recipe(recipe)
    if not quality["passed"]:
        raise HTTPException(502, {"message": "The adapted recipe did not pass recipe quality checks. Please try another result.", "quality": quality})
    recipe["quality_report"] = quality
    recipe["dietary_report"] = validate_diet(recipe.get("ingredients", []), recipe.get("diet", "No preference"), [])
    try:
        recipe["nutrition"] = await asyncio.wait_for(
            analyse_nutrition(recipe.get("ingredients", []), int(recipe.get("servings", 2))), timeout=6.0
        )
    except Exception:
        recipe["nutrition"] = {"per_serving": {}, "warnings": ["Nutrition lookup timed out; the recipe is ready and nutrition can be retried."], "note": "Nutrition could not be calculated in time."}
    return recipe


@app.post("/api/recipes/chat")
async def recipe_chat(p: RecipeChatIn, u: User = Depends(auth_user)):
    return {"answer": await recipe_chat_reply(p.recipe, p.message.strip())}


@app.post("/api/recipes/daily/refresh")
def refresh_daily_recipes(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    today = datetime.now().date().isoformat()
    row = db.query(DailyRecipeBatch).filter(DailyRecipeBatch.user_id == u.id, DailyRecipeBatch.batch_date == today).first()
    if row:
        db.delete(row); db.commit()
    return {"ok": True, "message": "Today's recipe ideas will be regenerated."}


@app.get("/api/recipes/daily")
async def daily_recipes(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    today = datetime.now().date().isoformat()
    cached = db.query(DailyRecipeBatch).filter(DailyRecipeBatch.user_id == u.id, DailyRecipeBatch.batch_date == today).first()
    if cached:
        return {"date": today, "recipes": json.loads(cached.recipes_json), "cached": True}
    pref = db.query(UserPreference).filter(UserPreference.user_id == u.id).first()
    profile = {"diet": pref.diet if pref else "No preference",
        "cuisines": json.loads(pref.cuisines_json or "[]") if pref else [],
        "favourite_ingredients": json.loads(pref.favourite_ingredients_json or "[]") if pref else [],
        "disliked_ingredients": json.loads(pref.disliked_ingredients_json or "[]") if pref else []}
    feedback_rows = db.query(RecipeFeedback).filter(RecipeFeedback.user_id == u.id).order_by(RecipeFeedback.created_at.desc()).limit(60).all()
    feedback = [{"title": x.recipe_title, "cuisine": x.cuisine, "diet": x.diet, "reaction": x.reaction,
        "ingredients": json.loads(x.ingredients_json or "[]")} for x in feedback_rows]
    recipes = await generate_daily_recipes(profile, feedback, count=3)
    dislikes = {str(x).lower() for x in profile["disliked_ingredients"]}
    for fb in feedback:
        if fb.get("reaction") == "not_for_me":
            dislikes.update(str(x).lower() for x in fb.get("ingredients", []))
    valid=[]
    for r in recipes:
        names = [str(x.get("name", "")).lower() for x in r.get("ingredients", []) if isinstance(x, dict)]
        if any(d and any(d in n or n in d for n in names) for d in dislikes): continue
        quality = validate_recipe(r)
        dietary = validate_diet(r.get("ingredients", []), profile["diet"], list(dislikes))
        if not quality["passed"] or not dietary["passed"]: continue
        r["quality_report"] = quality
        r["dietary_report"] = dietary
        r["nutrition"] = await analyse_nutrition(r.get("ingredients", []), int(r.get("servings", 2)))
        valid.append(r)
    if len(valid) < 2:
        raise HTTPException(502, "Mise could not prepare enough complete daily recipes. Please retry.")
    batch = DailyRecipeBatch(user_id=u.id, batch_date=today, recipes_json=json.dumps(valid[:3]))
    db.add(batch); db.commit()
    return {"date": today, "recipes": valid[:3], "cached": False}


@app.get("/api/budget/prices")
def budget_prices(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    overrides = {x.ingredient_key:x for x in db.query(UserIngredientPrice).filter(UserIngredientPrice.user_id==u.id).all()}
    result=[]
    for item in _CATALOG:
        override=overrides.get(item["key"])
        result.append({
            "key":item["key"],"name":item["name"],"category":item["category"],
            "reference_unit":item["reference_unit"],
            "reference_price":item["price"],"reference_price_low":item.get("price_low",item["price"]),
            "reference_price_high":item.get("price_high",item["price"]),
            "price":override.price_per_reference if override else item["price"],
            "price_low":override.price_per_reference if override else item.get("price_low",item["price"]),
            "price_high":override.price_per_reference if override else item.get("price_high",item["price"]),
            "reference_quantity":override.reference_quantity if override else item.get("reference_quantity",1),
            "price_source":"user_adjusted" if override else "reference_estimate",
            "price_basis":item.get("price_basis","Indicative reference estimate"),
            "region":item["region"],"updated_at":item["updated_at"]
        })
    return {"currency":"INR","prices":result,"notice":"Reference prices are indicative estimates, not live market prices."}


@app.put("/api/budget/prices/{ingredient_key}")
def update_budget_price(ingredient_key: str, p: IngredientPriceUpdateIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    item=next((x for x in _CATALOG if x["key"]==ingredient_key),None)
    if not item: raise HTTPException(404,"Ingredient not found in the reference catalogue.")
    if p.reference_unit != item["reference_unit"]:
        raise HTTPException(422,f"Use the catalogue unit: {item['reference_unit']}.")
    row=db.query(UserIngredientPrice).filter(UserIngredientPrice.user_id==u.id,UserIngredientPrice.ingredient_key==ingredient_key).first()
    if not row:
        row=UserIngredientPrice(user_id=u.id,ingredient_key=ingredient_key)
        db.add(row)
    row.price_per_reference=p.price
    row.reference_quantity=p.reference_quantity
    row.reference_unit=p.reference_unit
    db.commit()
    return {"ok":True,"ingredient":item["name"],"price":row.price_per_reference,"reference_quantity":row.reference_quantity,"unit":row.reference_unit}


@app.delete("/api/budget/prices/{ingredient_key}")
def reset_budget_price(ingredient_key: str, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    row=db.query(UserIngredientPrice).filter(UserIngredientPrice.user_id==u.id,UserIngredientPrice.ingredient_key==ingredient_key).first()
    if row: db.delete(row); db.commit()
    return {"ok":True,"message":"Reference price restored."}


@app.post("/api/budget/estimate")
def budget_estimate(p: SaveIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    return estimate_recipe(p.recipe,u.id,db)


@app.post("/api/budget/shopping-list")
def budget_shopping_list(p: SaveIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    estimate=estimate_recipe(p.recipe,u.id,db)
    added=[]; updated=[]
    for line in estimate["items"]:
        missing=max(0,float(line["normalized_quantity"])-float(line["pantry_quantity"]))
        if missing<=0: continue
        name=str(line["name"]).strip().lower()
        quantity=f"{missing:g} {line['unit']}"
        existing=db.query(ShoppingListItem).filter(
            ShoppingListItem.user_id==u.id,ShoppingListItem.name==name,ShoppingListItem.purchased==0
        ).first()
        if existing:
            existing.estimated_cost=float(existing.estimated_cost or 0)+float(line["additional_purchase_cost"])
            updated.append(name)
        else:
            db.add(ShoppingListItem(user_id=u.id,name=name,quantity=quantity,category="Recipe ingredients",estimated_cost=float(line["additional_purchase_cost"])))
            added.append(name)
    db.commit()
    return {"ok":True,"added":added,"updated":updated,"count":len(added),"estimated_additional_cost":estimate["additional_shopping_cost"],"is_complete":estimate["is_complete"],"unpriced_items":estimate["unpriced_items"],"message":f"Added {len(added)} missing ingredient(s). Estimated additional shopping cost: ₹{estimate['additional_shopping_cost']:.2f}."}


@app.post("/api/recipes/generate")
async def make_recipe(p: GenerateIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    apply_generation_personalisation(p, u, db)
    recipe = await generate(p)
    serialized = json.dumps(recipe).lower()
    for a in p.allergies:
        if a.strip() and a.lower() in serialized:
            raise HTTPException(422,f"Recipe may contain excluded item '{a}'. Review manually or regenerate.")
    quality = validate_recipe(recipe)
    dietary = validate_diet(recipe.get("ingredients", []), p.diet, p.allergies)
    if not quality["passed"]:
        raise HTTPException(422, {"message":"Generated recipe failed quality validation.","quality":quality})
    if not dietary["passed"]:
        raise HTTPException(422, {"message":"Generated recipe conflicts with dietary exclusions.","dietary":dietary})
    recipe["quality_report"] = quality
    recipe["dietary_report"] = dietary
    if p.budget_per_person is not None:
        costing=estimate_recipe(recipe,u.id,db)
        recipe["cost_estimate"]=costing
        decision=evaluate_budget(costing,p.budget_per_person,p.budget_mode)
        if not decision["accepted"]:
            if not costing["is_complete"]:
                message="Strict budget mode requires every ingredient and quantity to have a supported price. Affordability cannot be verified."
            else:
                message=f"Estimated cost is ₹{costing['cost_per_serving']:.2f} per serving, above your ₹{p.budget_per_person:.2f} budget."
            raise HTTPException(422, {"message":message,"cost_estimate":costing})
        recipe["budget_check"]=decision["check"]
    try:
        recipe["nutrition"] = await asyncio.wait_for(
            analyse_nutrition(recipe.get("ingredients", []), int(recipe.get("servings", p.servings))), timeout=6.0
        )
    except Exception:
        recipe["nutrition"] = {"per_serving": {}, "warnings": ["Nutrition lookup was unavailable; the recipe is ready."], "note": "Nutrition could not be calculated in time."}
    return recipe

@app.post("/api/recipes/generate-options")
async def make_recipe_options(p: GenerateIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    apply_generation_personalisation(p, u, db)
    recipes = await generate_options(p, count=4)
    valid_recipes = []
    rejected = []
    for recipe in recipes:
        quality = validate_recipe(recipe)
        dietary = validate_diet(recipe.get("ingredients", []), p.diet, p.allergies)
        if not quality["passed"] or not dietary["passed"]:
            rejected.append({"title":recipe.get("title"),"quality":quality,"dietary":dietary})
            continue
        recipe["quality_report"] = quality
        recipe["dietary_report"] = dietary
        valid_recipes.append(recipe)
    if p.budget_per_person is not None:
        budget_valid=[]
        budget_rejected=[]
        for recipe in valid_recipes:
            costing=estimate_recipe(recipe,u.id,db)
            recipe["cost_estimate"]=costing
            decision=evaluate_budget(costing,p.budget_per_person,p.budget_mode)
            recipe["budget_check"]=decision["check"]
            if decision["accepted"]:
                budget_valid.append(recipe)
            else:
                budget_rejected.append({"title":recipe.get("title"),"reason":decision["reason"],"cost_estimate":costing})
        valid_recipes=budget_valid
        if not valid_recipes:
            raise HTTPException(422, {"message":"None of the generated recipes could be verified within your budget. Increase the budget, adjust ingredient prices, or try different ingredients.","budget_rejected":budget_rejected})
    # Nutrition is independent per option; calculate concurrently rather than waiting
    # for each recipe's USDA lookups one after another.
    nutrition_results = await asyncio.gather(*[
        analyse_nutrition(r.get("ingredients", []), int(r.get("servings", p.servings)))
        for r in valid_recipes
    ], return_exceptions=True)
    for r, result in zip(valid_recipes, nutrition_results):
        if isinstance(result, Exception):
            r["nutrition"] = {"per_serving": {}, "warnings": ["Nutrition lookup was unavailable; recipe generation is still complete."], "note": "Nutrition could not be calculated."}
        else:
            r["nutrition"] = result
    if len(valid_recipes) < 1:
        reasons = []
        for item in rejected:
            reasons.extend(item.get("quality", {}).get("issues", []))
            reasons.extend(flag.get("message", "Dietary conflict") for flag in item.get("dietary", {}).get("flags", []))
        summary = "; ".join(dict.fromkeys(reasons)) or "The model returned too few complete recipe options."
        raise HTTPException(502, {"message":f"No recipe options passed validation. {summary} Please retry; your ingredients and preferences have not been changed.","rejected":rejected})
    return {"recipes": valid_recipes[:4], "count": len(valid_recipes[:4]),
            "source_mode": valid_recipes[0].get("source_mode", "unknown") if valid_recipes else "unknown"}


@app.post("/api/intelligence/analyse")
async def analyse_recipe_endpoint(p: SaveIn, u: User = Depends(auth_user)):
    recipe = p.recipe
    quality = validate_recipe(recipe)
    dietary = validate_diet(recipe.get("ingredients", []), recipe.get("diet", "No preference"), [])
    try:
        nutrients = await asyncio.wait_for(
            analyse_nutrition(recipe.get("ingredients", []), int(recipe.get("servings", 1))),
            timeout=8.0
        )
    except Exception:
        nutrients = {
            "per_serving": {}, "confidence": {"level": "low", "label": "Nutrition could not be refreshed"},
            "warnings": ["Nutrition refresh was unavailable. Your recipe has not been changed; please retry."],
            "note": "Nutrition could not be recalculated at this time."
        }
    return {"nutrition": nutrients, "dietary": dietary, "quality": quality}


@app.post("/api/recipes/save")
def save(p: SaveIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    row=SavedRecipe(user_id=u.id,title=str(p.recipe.get("title","Saved recipe"))[:200],recipe_json=json.dumps(p.recipe))
    db.add(row); db.commit(); db.refresh(row)
    return {"id":row.id,"title":row.title}

@app.get("/api/recipes/saved")
def list_saved(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    rows=db.query(SavedRecipe).filter(SavedRecipe.user_id==u.id).order_by(SavedRecipe.created_at.desc()).all()
    return [{"id":r.id,"title":r.title,"created_at":r.created_at.isoformat(),"recipe":json.loads(r.recipe_json)} for r in rows]

@app.delete("/api/recipes/saved/{rid}")
def remove_saved(rid:int,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    row=db.query(SavedRecipe).filter(SavedRecipe.id==rid,SavedRecipe.user_id==u.id).first()
    if not row: raise HTTPException(404,"Saved recipe not found.")
    db.delete(row);db.commit();return {"ok":True}

@app.get("/api/profile/preferences")
def get_preferences(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    row = db.query(UserPreference).filter(UserPreference.user_id == u.id).first()
    if not row:
        return {"diet":"No preference","cuisines":[],"disliked_ingredients":[],"favourite_ingredients":[]}
    return {"diet":row.diet,"cuisines":json.loads(row.cuisines_json or "[]"),
            "disliked_ingredients":json.loads(row.disliked_ingredients_json or "[]"),
            "favourite_ingredients":json.loads(row.favourite_ingredients_json or "[]")}

@app.put("/api/profile/preferences")
def update_preferences(p: PreferenceIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    row = db.query(UserPreference).filter(UserPreference.user_id == u.id).first()
    if not row:
        row = UserPreference(user_id=u.id)
        db.add(row)
    row.diet = p.diet.strip() or "No preference"
    row.cuisines_json = json.dumps(list(dict.fromkeys(x.strip() for x in p.cuisines if x.strip())))
    row.disliked_ingredients_json = json.dumps(list(dict.fromkeys(x.strip().lower() for x in p.disliked_ingredients if x.strip())))
    row.favourite_ingredients_json = json.dumps(list(dict.fromkeys(x.strip().lower() for x in p.favourite_ingredients if x.strip())))
    db.commit()
    return {"ok":True,"message":"Your kitchen profile has been saved."}

@app.post("/api/recipes/feedback")
def recipe_feedback(p: FeedbackIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    r = p.recipe
    title = str(r.get("title") or "Untitled recipe")[:200]
    row = RecipeFeedback(user_id=u.id, recipe_title=title,
        cuisine=str(r.get("cuisine") or "Any")[:80],
        diet=str(r.get("diet") or "No preference")[:60],
        rating=p.rating, reaction=p.reaction,
        ingredients_json=json.dumps([str(x.get("name","")).lower() for x in r.get("ingredients",[]) if isinstance(x,dict)]))
    db.add(row); db.commit()
    return {"ok":True,"message":"Thanks. Your feedback will shape future suggestions."}

@app.get("/api/profile/insights")
def profile_insights(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    feedback = db.query(RecipeFeedback).filter(RecipeFeedback.user_id == u.id).order_by(RecipeFeedback.created_at.desc()).limit(100).all()
    sessions = db.query(CookingSession).filter(CookingSession.user_id == u.id).order_by(CookingSession.created_at.desc()).limit(100).all()
    completed = [x for x in sessions if x.status == "completed"]
    loved = [x for x in feedback if x.reaction in ("loved","liked","cooked")]
    cuisine_counts = {}
    for x in loved:
        cuisine_counts[x.cuisine] = cuisine_counts.get(x.cuisine,0)+1
    top_cuisines = sorted(cuisine_counts.items(), key=lambda x:(-x[1],x[0]))[:3]
    return {"feedback_count":len(feedback),"positive_feedback":len(loved),
            "completed_cookings":len(completed),"top_cuisines":[{"name":k,"count":v} for k,v in top_cuisines],
            "recent_cookings":[{"title":json.loads(x.recipe_json).get("title","Recipe"),"status":x.status,"created_at":x.created_at.isoformat()} for x in sessions[:8]]}

@app.get("/api/personalisation/profile")
def personalisation_profile(u:User=Depends(auth_user),db:Session=Depends(get_db)):
    from collections import Counter
    pref=db.query(UserPreference).filter(UserPreference.user_id==u.id).first()
    feedback=db.query(RecipeFeedback).filter(RecipeFeedback.user_id==u.id).order_by(RecipeFeedback.created_at.desc()).limit(250).all()
    sessions=db.query(CookingSession).filter(CookingSession.user_id==u.id).order_by(CookingSession.created_at.desc()).limit(100).all()
    saved=db.query(SavedRecipe).filter(SavedRecipe.user_id==u.id).count()
    targets=db.query(NutritionTarget).filter(NutritionTarget.user_id==u.id).first()
    liked=[x for x in feedback if x.reaction in ("loved","liked","cooked")]
    disliked=[x for x in feedback if x.reaction=="not_for_me"]
    cuisines=Counter(x.cuisine for x in liked if x.cuisine and x.cuisine!="Any")
    ingredients=Counter()
    for row in liked:
        try: names=json.loads(row.ingredients_json or "[]")
        except Exception: names=[]
        for name in names:
            if isinstance(name,dict): name=name.get("name","")
            if name: ingredients[str(name).lower()]+=1
    return {"signals":{"feedback_records":len(feedback),"positive_feedback":len(liked),"negative_feedback":len(disliked),
        "completed_cookings":sum(1 for x in sessions if x.status=="completed"),"saved_recipes":saved},
        "preferred_cuisines":[{"name":k,"count":v} for k,v in cuisines.most_common(5)],
        "liked_ingredients":[{"name":k,"count":v} for k,v in ingredients.most_common(8)],
        "preferences":{"diet":pref.diet if pref else "No preference",
            "favourite_ingredients":json.loads(pref.favourite_ingredients_json or "[]") if pref else [],
            "disliked_ingredients":json.loads(pref.disliked_ingredients_json or "[]") if pref else []},
        "nutrition_targets":{"calories_kcal":targets.calories_kcal if targets else None,"protein_g":targets.protein_g if targets else None,"fibre_g":targets.fibre_g if targets else None},
        "note":"Taste signals are inferred from explicit feedback and saved preferences. Nutrition targets are user-entered, not medical recommendations."}

@app.get("/api/recommendations")
def recommendations(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    pref = db.query(UserPreference).filter(UserPreference.user_id == u.id).first()
    cuisines = json.loads(pref.cuisines_json or "[]") if pref else []
    diet = pref.diet if pref else "No preference"
    favourites = {str(x).strip().lower() for x in (json.loads(pref.favourite_ingredients_json or "[]") if pref else [])}
    dislikes = {str(x).strip().lower() for x in (json.loads(pref.disliked_ingredients_json or "[]") if pref else [])}
    feedback = db.query(RecipeFeedback).filter(RecipeFeedback.user_id == u.id).order_by(RecipeFeedback.created_at.desc()).limit(150).all()
    positive = [x for x in feedback if x.reaction in ("loved", "liked", "cooked")]
    negative = [x for x in feedback if x.reaction == "not_for_me"]
    liked_cuisines = {}
    disliked_cuisines = {}
    ingredient_weights = {}
    for fb in positive:
        liked_cuisines[fb.cuisine] = liked_cuisines.get(fb.cuisine, 0) + (3 if fb.reaction == "loved" else 2 if fb.reaction == "cooked" else 1)
        try: names = json.loads(fb.ingredients_json or "[]")
        except (TypeError, ValueError): names = []
        for name in names: ingredient_weights[str(name).lower()] = ingredient_weights.get(str(name).lower(), 0) + (2 if fb.reaction == "loved" else 1)
    for fb in negative:
        disliked_cuisines[fb.cuisine] = disliked_cuisines.get(fb.cuisine, 0) + 2
        try: names = json.loads(fb.ingredients_json or "[]")
        except (TypeError, ValueError): names = []
        dislikes.update(str(name).lower() for name in names)
    nutrition_target = db.query(NutritionTarget).filter(NutritionTarget.user_id == u.id).first()
    rows = db.query(SavedRecipe).filter(SavedRecipe.user_id == u.id).order_by(SavedRecipe.created_at.desc()).limit(150).all()
    candidates = []
    for row in rows:
        r = json.loads(row.recipe_json)
        title = str(r.get("title", ""))
        ingredients = [str(x.get("name", "")).strip().lower() for x in r.get("ingredients", []) if isinstance(x, dict)]
        cuisine = str(r.get("cuisine", "Any"))
        # Match ingredient names conservatively in either direction to catch forms such as "olive oil".
        blocked = [d for d in dislikes if d and any(d in n or n in d for n in ingredients)]
        if blocked: continue
        if diet != "No preference" and str(r.get("diet", "")).lower() not in (diet.lower(), "no preference"):
            continue
        score, reasons = 0, []
        if cuisine in cuisines: score += 4; reasons.append("your preferred cuisine")
        if liked_cuisines.get(cuisine): score += min(5, liked_cuisines[cuisine]); reasons.append("recipes you've enjoyed")
        matches = [n for n in ingredients if any(f and (f in n or n in f) for f in favourites)]
        score += 3 * len(matches)
        if matches: reasons.append("ingredients you like")
        learned_matches = [n for n in ingredients if ingredient_weights.get(n, 0) >= 2]
        score += sum(min(3, ingredient_weights[n]) for n in learned_matches)
        if learned_matches and "recipes you've enjoyed" not in reasons: reasons.append("your cooking feedback")
        per_serving = ((r.get("nutrition") or {}).get("per_serving") or {})
        nutrition_matches = []
        if nutrition_target and nutrition_target.protein_g and per_serving.get("protein_g") is not None:
            if float(per_serving.get("protein_g") or 0) >= nutrition_target.protein_g * 0.20:
                score += 2; nutrition_matches.append("your protein target")
        if nutrition_target and nutrition_target.fibre_g and per_serving.get("fibre_g") is not None:
            if float(per_serving.get("fibre_g") or 0) >= nutrition_target.fibre_g * 0.20:
                score += 2; nutrition_matches.append("your fibre target")
        if nutrition_matches: reasons.append(", ".join(nutrition_matches))
        if disliked_cuisines.get(cuisine): score -= min(5, disliked_cuisines[cuisine])
        candidates.append({"id":row.id,"title":title,"cuisine":cuisine,"description":r.get("description",""),
            "recipe":r,"score":score,"why":reasons[:3] or ["from your saved cookbook"]})
    candidates.sort(key=lambda x:(-x["score"], x["title"]))
    return {"recommendations":candidates[:8],
        "based_on":{"preferred_cuisines":cuisines,"diet":diet,"positive_feedback_count":len(positive),"negative_feedback_count":len(negative),"nutrition_targets_set":bool(nutrition_target and (nutrition_target.protein_g or nutrition_target.fibre_g))},
        "message":"Ranked using your saved preferences and recipe feedback. Disliked ingredients are filtered from suggestions."}


# Mise 5.0 — Smart Pantry, Shopping List and Meal Planner
@app.get("/api/pantry")
def pantry_list(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    rows = db.query(PantryItem).filter(PantryItem.user_id == u.id).order_by(PantryItem.name.asc()).all()
    today = datetime.utcnow().date()
    result = []
    for x in rows:
        days = None
        if x.expiry_date:
            try: days = (datetime.strptime(x.expiry_date, "%Y-%m-%d").date() - today).days
            except ValueError: pass
        result.append({"id":x.id,"name":x.name,"quantity":x.quantity,"unit":x.unit,
            "category":x.category,"storage":x.storage,"purchase_date":x.purchase_date,
            "expiry_date":x.expiry_date,"low_stock_threshold":x.low_stock_threshold,
            "days_to_expiry":days,"low_stock":x.quantity <= x.low_stock_threshold})
    return {"items":result,"count":len(result),
        "low_stock_count":sum(1 for x in result if x["low_stock"]),
        "expiring_count":sum(1 for x in result if x["days_to_expiry"] is not None and 0 <= x["days_to_expiry"] <= 5),
        "expired_count":sum(1 for x in result if x["days_to_expiry"] is not None and x["days_to_expiry"] < 0)}

@app.post("/api/pantry")
def pantry_add(p: PantryItemIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    name = p.name.strip().lower()
    row = db.query(PantryItem).filter(PantryItem.user_id == u.id, PantryItem.name == name, PantryItem.unit == p.unit).first()
    if row:
        row.quantity += p.quantity
        row.category, row.storage = p.category, p.storage
        row.expiry_date = p.expiry_date or row.expiry_date
        row.purchase_date = p.purchase_date or row.purchase_date
        row.low_stock_threshold = p.low_stock_threshold
    else:
        row = PantryItem(user_id=u.id,name=name,quantity=p.quantity,unit=p.unit,category=p.category,
            storage=p.storage,purchase_date=p.purchase_date,expiry_date=p.expiry_date,
            low_stock_threshold=p.low_stock_threshold)
        db.add(row)
    db.commit(); db.refresh(row)
    return {"ok":True,"id":row.id,"message":"Added to your pantry."}

@app.patch("/api/pantry/{item_id}")
def pantry_update(item_id:int,p:PantryItemIn,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    row=db.query(PantryItem).filter(PantryItem.id==item_id,PantryItem.user_id==u.id).first()
    if not row: raise HTTPException(404,"Pantry item not found.")
    for key in ("name","quantity","unit","category","storage","purchase_date","expiry_date","low_stock_threshold"):
        value=getattr(p,key)
        setattr(row,key,value.strip().lower() if key=="name" else value)
    db.commit()
    return {"ok":True,"message":"Pantry item updated."}

@app.delete("/api/pantry/{item_id}")
def pantry_remove(item_id:int,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    row=db.query(PantryItem).filter(PantryItem.id==item_id,PantryItem.user_id==u.id).first()
    if not row: raise HTTPException(404,"Pantry item not found.")
    db.delete(row);db.commit()
    return {"ok":True}

@app.post("/api/pantry/use/{item_id}")
def pantry_use(item_id:int,quantity:float=1,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    row=db.query(PantryItem).filter(PantryItem.id==item_id,PantryItem.user_id==u.id).first()
    if not row: raise HTTPException(404,"Pantry item not found.")
    row.quantity=max(0,row.quantity- max(0,quantity))
    if row.quantity == 0: db.delete(row)
    db.commit()
    return {"ok":True,"message":"Pantry quantity updated."}

@app.post("/api/pantry/consume-recipe")
def pantry_consume_recipe(p:SaveIn,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    import re
    used=[]; skipped=[]
    for ing in _meal_ingredient_rows(p.recipe):
        name=ing["name"].strip().lower(); qty=ing["quantity"].strip()
        item=db.query(PantryItem).filter(PantryItem.user_id==u.id,PantryItem.name==name).first()
        if not item:
            skipped.append({"name":ing["name"],"reason":"Not in pantry"}); continue
        match=re.search(r"^\s*(\d+(?:\.\d+)?|\d+\s*/\s*\d+)\s*([a-zA-Z]+)?",qty)
        if not match:
            skipped.append({"name":ing["name"],"reason":"Quantity could not be interpreted safely"}); continue
        raw=match.group(1).replace(" ","")
        amount=float(raw.split("/")[0])/float(raw.split("/")[1]) if "/" in raw else float(raw)
        aliases={"grams":"g","gram":"g","kilograms":"kg","litres":"l","liters":"l","millilitres":"ml","milliliters":"ml","pieces":"pcs","piece":"pcs"}
        unit=aliases.get((match.group(2) or item.unit).lower(),(match.group(2) or item.unit).lower())
        pantry_unit=aliases.get(item.unit.lower(),item.unit.lower())
        if unit != pantry_unit:
            factors={"kg":1000,"g":1,"mg":0.001,"l":1000,"ml":1}
            same_dimension=(unit in ("kg","g","mg") and pantry_unit in ("kg","g","mg")) or (unit in ("l","ml") and pantry_unit in ("l","ml"))
            if unit in factors and pantry_unit in factors and same_dimension:
                amount=amount*factors[unit]/factors[pantry_unit]
            else:
                skipped.append({"name":ing["name"],"reason":f"Recipe uses {unit}; pantry stores {item.unit}"}); continue
        before=item.quantity; item.quantity=max(0,item.quantity-amount)
        used.append({"name":item.name,"used":round(min(before,amount),3),"unit":item.unit,"remaining":round(item.quantity,3)})
        if item.quantity<=0: db.delete(item)
    db.commit()
    return {"ok":True,"used":used,"skipped":skipped,"message":f"Updated {len(used)} pantry item(s); {len(skipped)} ingredient(s) need review."}

@app.get("/api/pantry/suggestions")
def pantry_suggestions(u:User=Depends(auth_user),db:Session=Depends(get_db)):
    rows=db.query(PantryItem).filter(PantryItem.user_id==u.id).all()
    ingredients={x.name.lower() for x in rows}
    expiring=[]
    today=datetime.utcnow().date()
    for x in rows:
        if x.expiry_date:
            try:
                days=(datetime.strptime(x.expiry_date,"%Y-%m-%d").date()-today).days
                if 0 <= days <= 5: expiring.append({"name":x.name,"days":days})
            except ValueError: pass
    return {"ingredients":sorted(ingredients),"prioritise":sorted(expiring,key=lambda x:x["days"])}

@app.get("/api/shopping-list")
def shopping_list(u:User=Depends(auth_user),db:Session=Depends(get_db)):
    rows=db.query(ShoppingListItem).filter(ShoppingListItem.user_id==u.id).order_by(ShoppingListItem.purchased.asc(),ShoppingListItem.category.asc(),ShoppingListItem.name.asc()).all()
    return [{"id":x.id,"name":x.name,"quantity":x.quantity,"category":x.category,"purchased":bool(x.purchased),"estimated_cost":x.estimated_cost,"actual_cost":x.actual_cost,"purchased_at":x.purchased_at.isoformat() if x.purchased_at else None} for x in rows]

@app.post("/api/shopping-list")
def shopping_add(p:ShoppingItemIn,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    name=p.name.strip().lower()
    row=db.query(ShoppingListItem).filter(ShoppingListItem.user_id==u.id,ShoppingListItem.name==name,ShoppingListItem.purchased==0).first()
    if row:
        row.quantity = (row.quantity + ", " + p.quantity).strip(", ") if p.quantity else row.quantity
        if p.estimated_cost is not None: row.estimated_cost = (row.estimated_cost or 0) + p.estimated_cost
    else:
        row=ShoppingListItem(user_id=u.id,name=name,quantity=p.quantity,category=p.category,estimated_cost=p.estimated_cost);db.add(row)
    db.commit()
    return {"ok":True}

@app.patch("/api/shopping-list/{item_id}")
def shopping_update(item_id:int,p:ShoppingUpdateIn,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    row=db.query(ShoppingListItem).filter(ShoppingListItem.id==item_id,ShoppingListItem.user_id==u.id).first()
    if not row: raise HTTPException(404,"Shopping item not found.")
    row.purchased=1 if p.purchased else 0;row.purchased_at=datetime.utcnow() if p.purchased else None;db.commit()
    return {"ok":True}

@app.put("/api/shopping-list/{item_id}/cost")
def shopping_cost_update(item_id:int,p:ShoppingCostIn,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    row=db.query(ShoppingListItem).filter(ShoppingListItem.id==item_id,ShoppingListItem.user_id==u.id).first()
    if not row: raise HTTPException(404,"Shopping item not found.")
    row.estimated_cost=p.estimated_cost
    row.actual_cost=p.actual_cost
    db.commit()
    return {"ok":True,"estimated_cost":row.estimated_cost,"actual_cost":row.actual_cost}

@app.get("/api/shopping-list/summary")
def shopping_summary(u:User=Depends(auth_user),db:Session=Depends(get_db)):
    rows=db.query(ShoppingListItem).filter(ShoppingListItem.user_id==u.id).all()
    pending=[x for x in rows if not x.purchased]
    bought=[x for x in rows if x.purchased]
    return {"pending_count":len(pending),"purchased_count":len(bought),
        "estimated_pending_total":round(sum(x.estimated_cost or 0 for x in pending),2),
        "actual_spend":round(sum(x.actual_cost or 0 for x in bought),2),
        "unpriced_count":sum(1 for x in pending if x.estimated_cost is None)}

@app.delete("/api/shopping-list/{item_id}")
def shopping_remove(item_id:int,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    row=db.query(ShoppingListItem).filter(ShoppingListItem.id==item_id,ShoppingListItem.user_id==u.id).first()
    if not row: raise HTTPException(404,"Shopping item not found.")
    db.delete(row);db.commit();return {"ok":True}

@app.post("/api/shopping-list/from-recipe")
def shopping_from_recipe(p:SaveIn,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    recipe=p.recipe
    pantry={x.name.lower() for x in db.query(PantryItem).filter(PantryItem.user_id==u.id).all() if x.quantity>0}
    added=[]
    for ingredient in recipe.get("ingredients",[]):
        name=str(ingredient.get("name","")).strip().lower()
        if not name or any(name in stocked or stocked in name for stocked in pantry): continue
        qty=str(ingredient.get("quantity",""))
        exists=db.query(ShoppingListItem).filter(ShoppingListItem.user_id==u.id,ShoppingListItem.name==name,ShoppingListItem.purchased==0).first()
        if not exists:
            db.add(ShoppingListItem(user_id=u.id,name=name,quantity=qty,category="Recipe ingredients"));added.append(name)
    db.commit()
    return {"ok":True,"added":added,"count":len(added),"message":f"Added {len(added)} missing ingredient(s) to your shopping list."}

@app.get("/api/meal-plan")
def meal_plan_list(start:str|None=None,end:str|None=None,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    q=db.query(MealPlanEntry).filter(MealPlanEntry.user_id==u.id)
    if start:q=q.filter(MealPlanEntry.plan_date>=start)
    if end:q=q.filter(MealPlanEntry.plan_date<=end)
    rows=q.order_by(MealPlanEntry.plan_date.asc(),MealPlanEntry.meal_type.asc()).all()
    return [{"id":x.id,"date":x.plan_date,"meal_type":x.meal_type,"title":x.recipe_title,"recipe":json.loads(x.recipe_json)} for x in rows]

@app.post("/api/meal-plan")
def meal_plan_add(p:MealPlanIn,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    try: datetime.strptime(p.plan_date,"%Y-%m-%d")
    except ValueError: raise HTTPException(422,"Choose a valid meal date.")
    title=str(p.recipe.get("title") or "Planned meal")[:200]
    row=MealPlanEntry(user_id=u.id,plan_date=p.plan_date,meal_type=p.meal_type,recipe_title=title,recipe_json=json.dumps(p.recipe))
    db.add(row);db.commit();db.refresh(row)
    return {"ok":True,"id":row.id,"message":"Added to your meal plan."}

@app.delete("/api/meal-plan/{entry_id}")
def meal_plan_remove(entry_id:int,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    row=db.query(MealPlanEntry).filter(MealPlanEntry.id==entry_id,MealPlanEntry.user_id==u.id).first()
    if not row: raise HTTPException(404,"Meal plan entry not found.")
    db.delete(row);db.commit();return {"ok":True}




# Mise 8.0 — AI Nutrition & Health Insights
NUTRITION_METRICS = ("calories_kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg")

def _nutrition_per_serving(recipe):
    nutrition_data = (recipe or {}).get("nutrition") or {}
    values = nutrition_data.get("per_serving") or {}
    return {key: (float(values[key]) if values.get(key) is not None else None) for key in NUTRITION_METRICS}

def _sum_nutrition(recipes):
    totals = {key: 0.0 for key in NUTRITION_METRICS}
    counts = {key: 0 for key in NUTRITION_METRICS}
    for recipe in recipes:
        values = _nutrition_per_serving(recipe)
        for key, value in values.items():
            if value is not None:
                totals[key] += value
                counts[key] += 1
    return {key: round(totals[key], 1) if counts[key] else None for key in NUTRITION_METRICS}, counts

@app.get("/api/nutrition/targets")
def get_nutrition_targets(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    row = db.query(NutritionTarget).filter(NutritionTarget.user_id == u.id).first()
    return {"calories_kcal": row.calories_kcal if row else None,
            "protein_g": row.protein_g if row else None, "fibre_g": row.fibre_g if row else None}

@app.put("/api/nutrition/targets")
def put_nutrition_targets(payload: dict, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    allowed = ("calories_kcal", "protein_g", "fibre_g")
    values = {}
    for key in allowed:
        raw = payload.get(key)
        if raw in (None, ""):
            values[key] = None
            continue
        try: value = float(raw)
        except (TypeError, ValueError): raise HTTPException(422, f"{key} must be a number.")
        if value <= 0 or value > 10000: raise HTTPException(422, f"{key} is outside the allowed range.")
        values[key] = value
    row = db.query(NutritionTarget).filter(NutritionTarget.user_id == u.id).first()
    if not row:
        row = NutritionTarget(user_id=u.id); db.add(row)
    for key, value in values.items(): setattr(row, key, value)
    db.commit()
    return {"ok": True, **values}

@app.get("/api/nutrition/insights")
def nutrition_insights(start: str | None = None, end: str | None = None,
                       u: User = Depends(auth_user), db: Session = Depends(get_db)):
    from datetime import date, timedelta
    today = date.today()
    try:
        end_date = date.fromisoformat(end) if end else today
        start_date = date.fromisoformat(start) if start else end_date - timedelta(days=6)
    except ValueError: raise HTTPException(422, "Use YYYY-MM-DD dates.")
    if (end_date - start_date).days > 30 or end_date < start_date:
        raise HTTPException(422, "Choose a valid range of up to 31 days.")
    start_iso, end_iso = start_date.isoformat(), end_date.isoformat()
    planned_rows = db.query(MealPlanEntry).filter(MealPlanEntry.user_id == u.id,
        MealPlanEntry.plan_date >= start_iso, MealPlanEntry.plan_date <= end_iso).all()
    completed_rows = db.query(CookingSession).filter(CookingSession.user_id == u.id,
        CookingSession.status == "completed", CookingSession.created_at >= datetime.combine(start_date, datetime.min.time()),
        CookingSession.created_at < datetime.combine(end_date + timedelta(days=1), datetime.min.time())).all()
    planned_by_day, actual_by_day = {}, {}
    for row in planned_rows:
        planned_by_day.setdefault(row.plan_date, []).append(json.loads(row.recipe_json))
    for row in completed_rows:
        day = row.created_at.date().isoformat()
        actual_by_day.setdefault(day, []).append(json.loads(row.recipe_json))
    daily = []
    for offset in range((end_date-start_date).days + 1):
        day = (start_date + timedelta(days=offset)).isoformat()
        actual, actual_counts = _sum_nutrition(actual_by_day.get(day, []))
        planned, planned_counts = _sum_nutrition(planned_by_day.get(day, []))
        daily.append({"date": day, "actual": actual, "planned": planned,
                      "actual_meals": len(actual_by_day.get(day, [])),
                      "planned_meals": len(planned_by_day.get(day, [])),
                      "actual_nutrient_records": actual_counts, "planned_nutrient_records": planned_counts})
    actual_total, actual_counts = _sum_nutrition([r for group in actual_by_day.values() for r in group])
    planned_total, planned_counts = _sum_nutrition([r for group in planned_by_day.values() for r in group])
    target = db.query(NutritionTarget).filter(NutritionTarget.user_id == u.id).first()
    targets = {"calories_kcal": target.calories_kcal if target else None,
               "protein_g": target.protein_g if target else None, "fibre_g": target.fibre_g if target else None}
    insights = []
    if not completed_rows:
        insights.append("Complete a cooking session to start building your actual nutrition history.")
    else:
        active_days = [day for day in daily if day["actual_meals"] > 0]
        for key, label, unit in (("calories_kcal", "calories", "kcal"), ("protein_g", "protein", "g"), ("fibre_g", "fibre", "g")):
            target_value = targets[key]
            values = [day["actual"].get(key) for day in active_days if day["actual"].get(key) is not None]
            if target_value and values:
                average = round(sum(values) / len(values), 1)
                insights.append(f"Across {len(values)} day(s) with completed cooking records, your average recorded {label} was {average} {unit} per day against your user-set target of {target_value} {unit}. This may not include all food consumed.")
    return {"range":{"start":start_iso,"end":end_iso},"daily":daily,
        "actual":{"totals":actual_total,"meals":len(completed_rows),"nutrient_records":actual_counts},
        "planned":{"totals":planned_total,"meals":len(planned_rows),"nutrient_records":planned_counts},
        "targets":targets,"insights":insights,
        "data_note":"Nutrition values are estimates stored with recipes, summed per serving. Actual means completed cooking sessions recorded in Mise, not independently verified food intake. Missing recipe nutrition is excluded, not treated as zero."}


# Mise 7.6 — Intelligent Meal Planner 2.0
MEAL_COST_INR_PER_KG = {
    "rice": 65, "basmati rice": 110, "wheat flour": 48, "flour": 55,
    "potato": 35, "tomato": 45, "onion": 40, "apple": 160,
    "banana": 55, "chicken": 280, "paneer": 360, "milk": 68,
    "egg": 8, "eggs": 8, "spinach": 45, "carrot": 50,
    "peas": 100, "oil": 150, "yogurt": 90, "cheese": 420,
    "lentil": 125, "dal": 125, "chickpea": 110, "beans": 100,
    "capsicum": 80, "cucumber": 45, "mushroom": 180, "pasta": 130,
}

def _meal_ingredient_rows(recipe):
    rows=[]
    for item in (recipe or {}).get("ingredients",[]) or []:
        if isinstance(item,dict):
            name=str(item.get("name") or "").strip()
            qty=str(item.get("quantity") or item.get("amount") or "").strip()
        else:
            name=str(item).strip();qty=""
        if name: rows.append({"name":name,"quantity":qty})
    return rows

def _meal_name_matches(left,right):
    import re
    a=re.sub(r"[^a-z0-9 ]"," ",str(left).lower()).split()
    b=re.sub(r"[^a-z0-9 ]"," ",str(right).lower()).split()
    aliases={"tomatoes":"tomato","potatoes":"potato","onions":"onion","eggs":"egg","apples":"apple","bananas":"banana","peas":"pea","chickpeas":"chickpea"}
    a=[aliases.get(x,x) for x in a];b=[aliases.get(x,x) for x in b]
    if " ".join(a)==" ".join(b):return True
    return any(x==y or (min(len(x),len(y))>=4 and (x.startswith(y) or y.startswith(x))) for x in a for y in b)

def _meal_cost_estimate(entries):
    import re
    total=0.0;priced=0;unpriced=[]
    for entry in entries:
        recipe=entry.get("recipe") or {}
        for ing in _meal_ingredient_rows(recipe):
            name=ing["name"].lower()
            key=next((k for k in sorted(MEAL_COST_INR_PER_KG,key=len,reverse=True) if _meal_name_matches(k,name)),None)
            if not key:
                unpriced.append(ing["name"]);continue
            m=re.search(r"(\d+(?:\.\d+)?|\d+\s*/\s*\d+)\s*(kg|g|gram|grams|ml|l|litre|liter|pcs|piece|pieces|eggs?)?",ing["quantity"].lower())
            if not m:
                unpriced.append(ing["name"]);continue
            raw_amount=m.group(1).replace(" ","")
            amount=(float(raw_amount.split("/")[0])/float(raw_amount.split("/")[1])) if "/" in raw_amount else float(raw_amount)
            unit=(m.group(2) or "").lower()
            if unit in ("g","gram","grams"): grams=amount
            elif unit=="kg": grams=amount*1000
            elif unit in ("ml",): grams=amount
            elif unit in ("l","litre","liter"): grams=amount*1000
            elif unit in ("egg","eggs") or key=="egg": grams=amount*50
            elif unit in ("pcs","piece","pieces"):
                piece_grams={"apple":180,"banana":120,"onion":110,"tomato":120,"potato":170,"egg":50}
                if key not in piece_grams:unpriced.append(ing["name"]);continue
                grams=amount*piece_grams[key]
            else: unpriced.append(ing["name"]);continue
            total += (grams/1000.0)*MEAL_COST_INR_PER_KG[key];priced+=1
    return {"amount_inr":round(total,2) if priced else None,"priced_ingredients":priced,
            "coverage_note":f"Estimated for {priced} ingredient line(s); {len(unpriced)} line(s) could not be priced." if priced else "Not enough ingredient quantities matched the indicative price guide.",
            "unpriced_ingredients":sorted(set(unpriced))[:20],"basis":"Indicative India reference rates, not live market prices. Actual cost varies by location, brand and season."}

@app.get("/api/meal-plan/insights")
def meal_plan_insights(start:str|None=None,end:str|None=None,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    q=db.query(MealPlanEntry).filter(MealPlanEntry.user_id==u.id)
    if start:q=q.filter(MealPlanEntry.plan_date>=start)
    if end:q=q.filter(MealPlanEntry.plan_date<=end)
    rows=q.order_by(MealPlanEntry.plan_date.asc(),MealPlanEntry.meal_type.asc()).all()
    entries=[{"id":x.id,"date":x.plan_date,"meal_type":x.meal_type,"title":x.recipe_title,"recipe":json.loads(x.recipe_json)} for x in rows]
    pantry=[x.name.lower() for x in db.query(PantryItem).filter(PantryItem.user_id==u.id,PantryItem.quantity>0).all()]
    ingredient_totals={};ingredient_display={};covered=set()
    for entry in entries:
        for ing in _meal_ingredient_rows(entry["recipe"]):
            key=ing["name"].lower().strip()
            ingredient_display.setdefault(key,ing["name"])
            ingredient_totals.setdefault(key,[]).append(ing["quantity"])
            if any(_meal_name_matches(key,p) for p in pantry):covered.add(key)
    missing=[{"name":ingredient_display[k],"quantities":ingredient_totals[k]} for k in ingredient_totals if k not in covered]
    reuse=[{"name":ingredient_display[k],"meal_count":len(v)} for k,v in ingredient_totals.items() if len(v)>1]
    reuse.sort(key=lambda x:(-x["meal_count"],x["name"]))
    return {"entries":entries,"meal_count":len(entries),"unique_ingredients":len(ingredient_totals),
        "pantry_covered_count":len(covered),"missing_count":len(missing),"missing_ingredients":missing,
        "reused_ingredients":reuse[:12],"reused_ingredient_count":len(reuse),
        "pantry_coverage_percent":round(len(covered)/len(ingredient_totals)*100) if ingredient_totals else 0,
        "cost_estimate":_meal_cost_estimate(entries)}

@app.get("/api/meal-plan/suggestions")
def meal_plan_suggestions(u:User=Depends(auth_user),db:Session=Depends(get_db)):
    pref=db.query(UserPreference).filter(UserPreference.user_id==u.id).first()
    diet=(pref.diet or "No preference").lower() if pref else "no preference"
    cuisines=[x.lower() for x in (json.loads(pref.cuisines_json or "[]") if pref else [])]
    favourites=[x.lower() for x in (json.loads(pref.favourite_ingredients_json or "[]") if pref else [])]
    dislikes=[x.lower() for x in (json.loads(pref.disliked_ingredients_json or "[]") if pref else [])]
    pantry=[x.name.lower() for x in db.query(PantryItem).filter(PantryItem.user_id==u.id,PantryItem.quantity>0).all()]
    feedback=db.query(RecipeFeedback).filter(RecipeFeedback.user_id==u.id).order_by(RecipeFeedback.created_at.desc()).limit(100).all()
    liked={x.recipe_title.lower() for x in feedback if x.reaction in ("loved","liked","cooked")}
    disliked_titles={x.recipe_title.lower() for x in feedback if x.reaction=="not_for_me"}
    saved=db.query(SavedRecipe).filter(SavedRecipe.user_id==u.id).order_by(SavedRecipe.created_at.desc()).limit(100).all()
    out=[]
    for row in saved:
        try:r=json.loads(row.recipe_json)
        except Exception:continue
        title=str(r.get("title") or row.title);cuisine=str(r.get("cuisine") or "").lower()
        names=[x["name"].lower() for x in _meal_ingredient_rows(r)]
        if title.lower() in disliked_titles or any(_meal_name_matches(d,n) for d in dislikes for n in names):continue
        vegan_block={"paneer","milk","cheese","butter","egg","chicken","fish","mutton","beef","pork","yogurt","curd"}
        meat_block={"chicken","fish","mutton","beef","pork"}
        if diet=="vegan" and any(_meal_name_matches(block,n) for block in vegan_block for n in names):continue
        if diet=="vegetarian" and any(_meal_name_matches(block,n) for block in meat_block for n in names):continue
        overlap=[n for n in names if any(_meal_name_matches(n,p) for p in pantry)]
        favourite_hits=sum(1 for n in names if any(_meal_name_matches(n,f) for f in favourites))
        high_protein=3 if diet=="high-protein" and float((r.get("nutrition") or {}).get("per_serving",{}).get("protein_g") or 0)>=20 else 0
        score=len(overlap)*3+favourite_hits*2+high_protein+(3 if cuisine in cuisines else 0)+(4 if title.lower() in liked else 0)
        out.append({"title":title,"recipe":r,"cuisine":r.get("cuisine","Any"),"pantry_matches":overlap,"pantry_match_count":len(overlap),"score":score,"reason":"Uses ingredients already in your pantry" if overlap else ("Matches your preferred cuisine" if cuisine in cuisines else "From your Cookbook")})
    out.sort(key=lambda x:(-x["score"],x["title"]))
    return {"suggestions":out[:8],"based_on":{"pantry_items":len(pantry),"saved_recipes":len(saved),"diet":pref.diet if pref else "No preference"}}

@app.post("/api/meal-plan/shopping-list")
def meal_plan_shopping_list(start:str|None=None,end:str|None=None,u:User=Depends(auth_user),db:Session=Depends(get_db)):
    q=db.query(MealPlanEntry).filter(MealPlanEntry.user_id==u.id)
    if start:q=q.filter(MealPlanEntry.plan_date>=start)
    if end:q=q.filter(MealPlanEntry.plan_date<=end)
    entries=[{"recipe":json.loads(x.recipe_json)} for x in q.all()]
    pantry=[x.name.lower() for x in db.query(PantryItem).filter(PantryItem.user_id==u.id,PantryItem.quantity>0).all()]
    aggregated={}
    for entry in entries:
        for ing in _meal_ingredient_rows(entry["recipe"]):
            key=ing["name"].lower().strip()
            if any(_meal_name_matches(key,p) for p in pantry):continue
            aggregated.setdefault(key,{"name":ing["name"],"quantities":[]})
            if ing["quantity"] and ing["quantity"] not in aggregated[key]["quantities"]:aggregated[key]["quantities"].append(ing["quantity"])
    added=[]
    for value in aggregated.values():
        name=value["name"][:120];qty=" + ".join(value["quantities"])[:60] or "As needed"
        existing=db.query(ShoppingListItem).filter(ShoppingListItem.user_id==u.id,ShoppingListItem.name==name.lower(),ShoppingListItem.purchased==0).first()
        if existing:
            if qty not in existing.quantity:existing.quantity=(existing.quantity+" + "+qty).strip(" +")[:60]
        else:db.add(ShoppingListItem(user_id=u.id,name=name.lower(),quantity=qty,category="Weekly meal plan"))
        added.append(name)
    db.commit()
    return {"ok":True,"added":added,"count":len(added),"message":f"Added or consolidated {len(added)} missing ingredient(s) from this week's plan."}


app.mount("/static",StaticFiles(directory=STATIC),name="static")


@app.get("/api/cooking-sessions/latest")
def latest_cooking_session(u: User = Depends(auth_user), db: Session = Depends(get_db)):
    row = db.query(CookingSession).filter(
        CookingSession.user_id == u.id, CookingSession.status.in_(["active", "paused"])
    ).order_by(CookingSession.created_at.desc()).first()
    return cooking_session_payload(row) if row else None

@app.post("/api/cooking-sessions")
def create_cooking_session(p: CookingSessionIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    steps = p.recipe.get("instructions", [])
    if not isinstance(steps, list) or not steps:
        raise HTTPException(422, "This recipe has no cooking instructions.")
    row = CookingSession(user_id=u.id, recipe_json=json.dumps(p.recipe), current_step=0,
                         completed_steps_json="[]", status="active")
    db.add(row); db.commit(); db.refresh(row)
    return cooking_session_payload(row)

@app.get("/api/cooking-sessions/{sid}")
def get_cooking_session(sid: int, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    row = db.query(CookingSession).filter(CookingSession.id == sid, CookingSession.user_id == u.id).first()
    if not row: raise HTTPException(404, "Cooking session not found.")
    return cooking_session_payload(row)

@app.patch("/api/cooking-sessions/{sid}")
def update_cooking_session(sid: int, p: CookingProgressIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    row = db.query(CookingSession).filter(CookingSession.id == sid, CookingSession.user_id == u.id).first()
    if not row: raise HTTPException(404, "Cooking session not found.")
    recipe = json.loads(row.recipe_json)
    total = len(recipe.get("instructions", []))
    if p.current_step < 0 or p.current_step >= total:
        raise HTTPException(422, "Invalid cooking step.")
    completed = set(json.loads(row.completed_steps_json or "[]"))
    completed.update(i for i in p.completed_steps if isinstance(i, int) and 0 <= i < total)
    row.current_step = p.current_step
    row.completed_steps_json = json.dumps(sorted(completed))
    row.status = "completed" if len(completed) >= total else ("paused" if p.status == "paused" else "active")
    db.commit(); db.refresh(row)
    return cooking_session_payload(row)

@app.post("/api/cooking-sessions/{sid}/chat")
async def cooking_chef_chat(sid: int, p: ChefChatIn, u: User = Depends(auth_user), db: Session = Depends(get_db)):
    row = db.query(CookingSession).filter(CookingSession.id == sid, CookingSession.user_id == u.id).first()
    if not row: raise HTTPException(404, "Cooking session not found.")
    recipe = json.loads(row.recipe_json)
    steps = recipe.get("instructions", [])
    current = steps[row.current_step] if 0 <= row.current_step < len(steps) else "Cooking is complete."
    answer = await chef_reply(recipe, row.current_step, current, p.message)
    return {"answer": answer, "step": row.current_step}

def cooking_session_payload(row):
    recipe = json.loads(row.recipe_json)
    return {"id": row.id, "recipe": recipe, "current_step": row.current_step,
            "completed_steps": json.loads(row.completed_steps_json or "[]"),
            "status": row.status, "total_steps": len(recipe.get("instructions", [])),
            "created_at": row.created_at.isoformat()}
