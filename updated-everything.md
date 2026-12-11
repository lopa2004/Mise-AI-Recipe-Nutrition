# Mise — Complete Project Reference

**Project release represented:** Mise 8.6.2 — Realistic Costing Update  
**Document purpose:** Architecture, feature inventory, technology stack, setup, configuration, API map, data model, workflows, limitations and next steps.  
**Source of truth:** The supplied `mise_8_6_2_realistic_costing(1).zip` archive was inspected to prepare this document. Where a capability is planned rather than present in that archive, it is explicitly marked as not implemented.

---

## 1. Project overview

**Mise — The Intelligent Kitchen Companion** is a local-first web application for recipe creation, recipe discovery, cooking guidance, kitchen inventory, meal planning, nutrition insights and food-cost estimation.

Its core idea is to connect a user's ingredients, preferences, pantry stock and meal budget to practical cooking workflows.

### Main user-facing capabilities

1. **Authentication and account management** — registration, login, token refresh, logout, password changes, recovery-code flow and account deletion.
2. **Recipe Studio** — ingredient-led recipe generation using Groq, dietary preferences, cuisine, servings, available time, exclusions and optional mood/craving context.
3. **Recipe Discovery** — search and filter a locally indexed Hugging Face recipe dataset.
4. **AI Chef** — recipe-specific cooking chat and cooking-session support.
5. **My Cookbook** — save and retrieve recipes.
6. **My Kitchen Profile** — dietary preferences, favourite/disliked ingredients, favourite cuisines and feedback-derived taste signals.
7. **Smart Pantry** — user-scoped ingredient stock, expiry and low-stock information, recipe-based stock consumption.
8. **Shopping List** — grocery items, estimated/actual cost tracking, purchased state and recipe/meal-plan additions.
9. **Meal Planner** — date and meal-slot planning, suggestions, weekly insights and shopping-list consolidation.
10. **Nutrition Insights** — ingredient-level nutrition estimates, USDA FoodData Central lookup when configured, nutrition targets and activity-based summaries.
11. **Mise Budget Kitchen** — per-person/per-meal budget input, Indian ingredient reference prices, user-adjustable prices, deterministic recipe costing, price ranges and pantry-aware additional shopping estimate.

---

## 2. Revised system architecture

![Mise 8.6.2 architecture](mise_8_6_2_architecture.png)

### Architecture layers

#### A. Presentation layer

The browser loads the frontend from FastAPI static files:

- `app/static/index.html`
- `app/static/styles.css`
- `app/static/app.js`

The frontend contains the Recipe Studio and the other kitchen workspaces. It communicates with the backend through HTTP API requests and uses bearer access tokens plus the refresh-session flow.

#### B. Application/API layer

- **Framework:** FastAPI
- **Entry point:** `app/main.py`
- **Validation:** Pydantic schemas in `app/schemas.py`
- **Authentication dependency:** authenticated user context in the API layer
- **ORM:** SQLAlchemy models and sessions

The API coordinates authentication, recipe workflows, cooking sessions, pantry, shopping, meal planning, nutrition, personalisation and budget calculations.

#### C. Business/service layer

| Service/module | Responsibility |
|---|---|
| `app/security.py` | Password hashing/verification, password rules, JWT access tokens and refresh-token hashing |
| `app/recipe_engine.py` | Groq-backed recipe prompting/generation and recipe response handling |
| `app/intelligence.py` | Ingredient mapping, nutrition calculation, diet/allergy screening and quality checks |
| `app/budget.py` | Ingredient price resolution, quantity conversion, pantry deduction and deterministic cost estimates |
| `app/recipe_discovery/ingestion.py` | Hugging Face source dataset retrieval |
| `app/recipe_discovery/indexer.py` | Build/status operations for the local discovery index |
| `app/recipe_discovery/search.py` | Search and retrieve indexed source recipes |
| `app/recipe_discovery/quality.py` | Dataset record quality metadata |

#### D. Persistence layer

The main application database is configured using `DATABASE_URL` and defaults to SQLite:

- `sqlite:///./mise.db`

SQLAlchemy models in `app/models.py` include:

- `users`
- `saved_recipes`
- `cooking_sessions`
- `user_preferences`
- `recipe_feedback`
- `pantry_items`
- `shopping_list_items`
- `meal_plan_entries`
- `daily_recipe_batches`
- `nutrition_targets`
- `refresh_sessions`
- `user_ingredient_prices`

The recipe-discovery index is a **separate SQLite database**, normally:

- `data/recipes/recipe_index.sqlite3`

It is generated from the configured Hugging Face CSV. It is not the same database as `mise.db`.

#### E. External providers and local reference data

| Provider/data | Purpose | Required? |
|---|---|---|
| Groq API | Recipe generation and AI Chef chat | Required for live AI generation; demo/test fallback behaviour is described in README |
| Hugging Face Hub | Download the public recipe CSV used to build discovery index | Required when building the index from the remote dataset; local CSV can be supplied |
| USDA FoodData Central | Additional nutrition matching | Optional; configure `FDC_API_KEY` |
| Local nutrition reference data | Nutrition fallback for supported ingredients | Bundled |
| `data/ingredient_prices_in.json` | Indicative Indian ingredient prices and aliases | Bundled |
| User ingredient price overrides | User's own price adjustments | Stored in main database |

---

## 3. Technology stack

| Area | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| API validation | Pydantic |
| ORM | SQLAlchemy 2.x |
| Local database | SQLite |
| Authentication | Passlib password hashing, JWT access tokens, hashed refresh tokens |
| AI provider | Groq API |
| Nutrition data | Local reference data + optional USDA FoodData Central |
| Recipe dataset | Hugging Face Hub CSV |
| Recipe search index | SQLite, FTS5 where supported; fallback search path |
| Local server | Uvicorn |
| Configuration | `.env` via python-dotenv |
| Tests | pytest/unittest-style tests in `tests/` |

### Important architecture boundaries

- Hugging Face recipe discovery is retrieval/search. It is separate from ingredient-led Groq generation.
- Nutrition calculations are performed by Mise's deterministic ingredient mapping/calculation code; Groq is not the nutrition calculator.
- Budget calculations are deterministic backend calculations using a local reference catalogue or user-entered overrides; Groq does not decide the arithmetic.
- Pantry, shopping, recipes, preferences and sessions are user-scoped application records.
- Recipe Discovery uses a second, generated SQLite index and should not be confused with the primary user database.

---

## 4. Detailed feature inventory

### 4.1 Authentication and account management

Implemented in the supplied project:

- User registration and login.
- Password hashing using Passlib (`bcrypt_sha256` with bcrypt compatibility).
- Password policy: 10–128 characters, at least one letter and one number.
- Access JWT expiry configured by `ACCESS_TOKEN_MINUTES` (default 30 minutes).
- Refresh tokens are random values; only their SHA-256 hashes are stored.
- Refresh-token rotation and refresh-session persistence.
- Logout and password changes revoke sessions through token-version/session controls.
- Change password requires current password.
- Recovery-code-based password recovery (not email delivery).
- Account deletion endpoint and account-owned data cleanup.

**Not present:** email-provider-based password reset. The project does not require Resend or an email API key for the recovery-code approach.

### 4.2 Recipe Studio

- Ingredient-led generation.
- Dietary style, cuisine, servings and time constraints.
- Optional allergy/ingredient exclusions.
- Optional mood/craving text.
- Saved profile preferences are used as context.
- Recipe validation and nutrition analysis are applied to generated recipes.
- Multi-option generation endpoint and single-recipe generation endpoint are present.

### 4.3 Recipe Discovery

Dataset defaults:

- Hugging Face repository: `annweshadas2004/sous-chef-recipes`
- CSV: `processed/sous_chef_final_cleaned.csv`
- Revision: `main`
- Expected indexed fields: `title`, `cuisine`, `diet`, `ingredients_text`, `instructions_text`, `source`

The indexer writes the separate local SQLite index at `data/recipes/recipe_index.sqlite3` unless overridden by `MISE_RECIPE_INDEX_PATH`.

Search features:

- Search by query.
- Cuisine and diet filters.
- Pagination (API caps page size).
- Optional complete-content filter.
- FTS5 where available, otherwise fallback query logic.

**First-run requirement:** the index is not bundled in the source ZIP. Build it once after installing dependencies:

```powershell
python -m app.recipe_discovery.indexer --rebuild
```

Check its status:

```powershell
python -m app.recipe_discovery.indexer --status
```

The source dataset/cache and generated index are separate from the main `mise.db`.

### 4.4 AI Chef and cooking sessions

- Start a cooking session from a recipe.
- Retrieve latest session.
- Track current step and completed steps.
- Pause/resume/progress workflow through session endpoints.
- Recipe-specific chat endpoint.
- The browser provides the cooking interface and timers; browser timers are not server-side alarms.

### 4.5 Cookbook and personalisation

- Save and retrieve recipes.
- Persist diet, cuisine, favourite ingredient and disliked ingredient preferences.
- Store recipe feedback.
- Build explainable taste signals from saved recipes, feedback and cooking history.
- Recommendations are rule-based/explainable; this project does not implement a separately trained taste model.

### 4.6 Smart Pantry

- User-scoped pantry inventory.
- Quantity and unit, category, storage location, purchase date, expiry date and low-stock threshold.
- Pantry suggestions.
- Consume pantry quantities from a recipe only where supported parsing and unit matching allow a safe deduction.
- Unsupported/ambiguous quantities should be reported as skipped rather than guessed.

### 4.7 Shopping List

- Add, retrieve, update and delete items.
- Mark purchased.
- Store optional estimated and actual cost.
- Purchased timestamps and pending/purchased summaries.
- Add missing ingredients from a recipe.
- Generate shopping-list entries from planned meals while considering pantry contents.

Prices are user-entered or indicative calculations; they are not live retailer prices.

### 4.8 Meal Planner

- Store planned recipes by date and meal type.
- Retrieve and remove planned meals.
- Weekly insights and suggestions.
- Consolidate missing ingredients into the shopping list.
- Meal-plan cost insights are indicative and depend on supported quantities/prices.

### 4.9 Nutrition Intelligence

- Ingredient-name normalisation and mapping.
- Local nutrition reference values.
- Optional USDA FoodData Central lookup using `FDC_API_KEY`.
- Per-recipe and per-serving nutrient calculations.
- Coverage, confidence and unmatched ingredient warnings.
- Dietary/allergy screening based on ingredient names.
- Nutrition targets and nutrition insights.

**Limitations:** nutrition values are estimates, not laboratory measurements or medical advice. Name-based allergen screening cannot guarantee absence of allergens or cross-contact. Review package labels.

### 4.10 Mise Budget Kitchen

- Budget is expressed per person/per meal.
- Budget rule supports strict and flexible modes.
- Local Indian ingredient price catalogue: `data/ingredient_prices_in.json`.
- User-specific price overrides are stored in `user_ingredient_prices`.
- Deterministic calculation of recipe total, per-serving cost and additional shopping cost.
- Pantry stock is considered when estimating additional shopping.
- Ingredient-specific spoon conversions are used for supported ingredients.
- Price range output: low / typical / high planning estimates.
- Fresh ingredients and pastes have separate catalogue entries where supplied.
- Unknown ingredients/quantities are reported as unpriced rather than silently assigned a guessed cost.

**Important interpretation:**
- An incomplete estimate is a partial subtotal, not a verified total.
- Strict mode should only accept a recipe if price coverage is complete and the per-serving estimate is within budget.
- Flexible mode can display incomplete or over-budget results with explicit status/warnings; it must not claim they are verified as affordable.
- Price bands are planning allowances, not verified local-market price surveys or live quotes.
- Users should adjust the reference catalogue to their local shop prices.

---

## 5. API endpoint map

The following route paths were extracted from `app/main.py` in the supplied ZIP. Methods and request schemas should be checked in the source file before writing a client integration.

### Application and recipe discovery

- `/`
- `/api/discovery/status`
- `/api/discovery/recipes`
- `/api/discovery/recipes/{recipe_id}`
- `/api/discovery/recipes/{recipe_id}/generate`

### Authentication and account

- `/api/auth/register`
- `/api/auth/login`
- `/api/auth/refresh`
- `/api/auth/logout`
- `/api/account/change-password`
- `/api/auth/recover`
- `/api/account/recovery-code`
- `/api/account`
- `/api/me`

### Recipe generation, chat and cookbook

- `/api/recipes/chat`
- `/api/recipes/daily/refresh`
- `/api/recipes/daily`
- `/api/recipes/generate`
- `/api/recipes/generate-options`
- `/api/recipes/save`
- `/api/recipes/feedback`

- `/api/recipes/saved`
- `/api/recipes/saved/{rid}`

### Profile and personalisation

- `/api/profile/preferences`
- `/api/profile/preferences`
- `/api/profile/insights`
- `/api/personalisation/profile`
- `/api/recommendations`

### Budget Kitchen

- `/api/budget/prices`
- `/api/budget/prices/{ingredient_key}`
- `/api/budget/prices/{ingredient_key}`
- `/api/budget/estimate`
- `/api/budget/shopping-list`

### Pantry and shopping list

- `/api/pantry`
- `/api/pantry`
- `/api/pantry/{item_id}`
- `/api/pantry/{item_id}`
- `/api/pantry/use/{item_id}`
- `/api/pantry/consume-recipe`
- `/api/pantry/suggestions`
- `/api/shopping-list`
- `/api/shopping-list`
- `/api/shopping-list/{item_id}`
- `/api/shopping-list/{item_id}/cost`
- `/api/shopping-list/summary`
- `/api/shopping-list/{item_id}`
- `/api/shopping-list/from-recipe`

### Meal planner, nutrition and cooking sessions

- `/api/meal-plan`
- `/api/meal-plan`
- `/api/meal-plan/{entry_id}`
- `/api/nutrition/targets`
- `/api/nutrition/targets`
- `/api/nutrition/insights`
- `/api/meal-plan/insights`
- `/api/meal-plan/suggestions`
- `/api/meal-plan/shopping-list`
- `/api/cooking-sessions/latest`
- `/api/cooking-sessions`
- `/api/cooking-sessions/{sid}`
- `/api/cooking-sessions/{sid}`
- `/api/cooking-sessions/{sid}/chat`

---

## 6. Database model inventory

The supplied `app/models.py` defines these main SQLAlchemy entities:

| Model | Purpose |
|---|---|
| `User` | Account identity, password hash, token version, recovery-code hash |
| `SavedRecipe` | User-owned saved recipe JSON |
| `CookingSession` | User-owned cooking progress and recipe snapshot |
| `UserPreference` | Diet, cuisines, favourite and disliked ingredients |
| `RecipeFeedback` | User reactions and recipe feedback |
| `PantryItem` | User-owned pantry stock and expiry metadata |
| `ShoppingListItem` | User-owned grocery list and cost fields |
| `MealPlanEntry` | User-owned planned meals |
| `DailyRecipeBatch` | Stored user recipe batches |
| `NutritionTarget` | User-entered nutrition targets |
| `RefreshSession` | Hashed refresh token and expiry |
| `UserIngredientPrice` | User-specific ingredient price override |

### Database status and migration caution

- The supplied project defaults to SQLite.
- SQLAlchemy `Base.metadata.create_all` is used for table creation in the current codebase.
- The archive does **not** contain an Alembic migration setup.
- The archive does **not** implement a completed SQLite-to-PostgreSQL migration workflow.
- Do not claim PostgreSQL production readiness from this archive.
- Before a database migration, back up `mise.db`, create and test migrations on a copy, compare row counts and foreign-key relationships, and test rollback/restore.

---

## 7. Configuration and environment variables

The supplied `.env.example` contains:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | JWT signing secret |
| `DATABASE_URL` | SQLAlchemy database connection; default SQLite |
| `GROQ_API_KEY` | Groq API credential |
| `GROQ_MODEL` | Text generation model |
| `GROQ_VISION_MODEL` | Vision model setting |
| `FDC_API_KEY` | Optional USDA FoodData Central API key |
| `HF_DATASET_REPO_ID` | Hugging Face dataset repository |
| `HF_DATASET_FILENAME` | Dataset CSV path |
| `HF_DATASET_REVISION` | Dataset revision |
| `HF_CACHE_DIR` | Local Hugging Face cache |
| `HF_TOKEN` | Optional token for private/gated dataset |
| `MISE_RECIPE_INDEX_PATH` | Optional separate search-index path |
| `ENVIRONMENT` | Development/production mode |
| `ACCESS_TOKEN_MINUTES` | Access JWT lifetime |
| `COOKIE_SECURE` | Secure refresh-cookie setting |
| `REQUIRE_HTTPS` | HTTPS enforcement setting |
| `CORS_ORIGINS` | Explicit allowed origins |
| `MAX_REQUEST_BYTES` | Declared request body size limit |
| `AUTH_RATE_LIMIT` | Authentication rate-limit configuration |
| `AI_RATE_LIMIT` | AI endpoint rate-limit configuration |

### Safe configuration example for local development

Copy `.env.example` to `.env` and set your own values:

```env
SECRET_KEY=generate_a_unique_random_secret
DATABASE_URL=sqlite:///./mise.db
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
FDC_API_KEY=
ENVIRONMENT=development
ACCESS_TOKEN_MINUTES=30
COOKIE_SECURE=false
REQUIRE_HTTPS=false
CORS_ORIGINS=
MAX_REQUEST_BYTES=2097152
AUTH_RATE_LIMIT=10
AI_RATE_LIMIT=20
```

Generate a strong secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Never commit `.env`, API keys, personal database files or tokens to source control.

---

## 8. Installation and run instructions

### Windows 10/11 — first-time setup

1. Install Python 3.10 or newer.
2. Extract the ZIP.
3. Open PowerShell in the `mise_recipe_ai_mvp` directory.
4. Create and activate a virtual environment.
5. Install dependencies.
6. Create `.env` from `.env.example`.
7. Add a Groq API key for live AI functionality.
8. Build the Hugging Face recipe index for Recipe Discovery.
9. Start Uvicorn.

```powershell
cd path\to\mise_recipe_ai_mvp

python -m venv .venv
.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt

Copy-Item .env.example .env
# Edit .env and add your own keys/secrets.

python -m app.recipe_discovery.indexer --rebuild

uvicorn app.main:app --reload
```

Open:

- `http://127.0.0.1:8000`

### PowerShell activation policy error

If PowerShell blocks activation in the current terminal:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

### Run on later days

```powershell
cd path\to\mise_recipe_ai_mvp
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

Do not rebuild the recipe index every time. Rebuild only if the index is missing, the source dataset changes, or you intentionally want to refresh it.

### macOS/Linux

```bash
cd mise_recipe_ai_mvp
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your own keys.
python -m app.recipe_discovery.indexer --rebuild
uvicorn app.main:app --reload
```

---

## 9. Recipe Discovery first-run index

A common first-run error is:

```text
Recipe index not found at .../data/recipes/recipe_index.sqlite3
Build it with: python -m app.recipe_discovery.indexer --rebuild
```

This happens because the generated index is intentionally not bundled in the source ZIP.

Fix:

```powershell
python -m app.recipe_discovery.indexer --rebuild
```

Check:

```powershell
python -m app.recipe_discovery.indexer --status
```

If using a local CSV instead of downloading from Hugging Face:

```powershell
python -m app.recipe_discovery.indexer --rebuild --csv .\path\to\sous_chef_final_cleaned.csv
```

The generated index is separate from `mise.db`. Rebuilding the discovery index does not reset user accounts or saved recipes.

---

## 10. Testing and validation

Test files present in the supplied ZIP:

- `tests/test_security_routes_static.py`
- `tests/test_nutrition_intelligence.py`
- `tests/test_budget_kitchen.py`
- `tests/test_meal_planner_helpers.py`
- `tests/test_kitchen_upgrade_schema.py`

Run:

```powershell
python -m pytest -q
```

Also useful:

```powershell
python -m compileall app
node --check app/static/app.js
```

Do not interpret syntax checks as proof of live integration. Live Groq, USDA and Hugging Face calls require credentials/network access. Test the full authenticated workflow in the target environment before deployment.

---

## 11. Current limitations and things not to overclaim

1. **SQLite is the current default database.** PostgreSQL migration is not included in this archive.
2. **Alembic is not included.** Schema changes currently rely on the existing SQLAlchemy setup and additive startup logic where present.
3. **No Docker requirement.** Local development runs with Python, a virtual environment, SQLite and Uvicorn.
4. **Recipe index build is a manual first-run step.** This ZIP does not implement automatic index creation at application startup.
5. **Groq is an external dependency** for live AI recipe generation/chat. API quotas and model availability can change.
6. **USDA API is optional.** Without `FDC_API_KEY`, local reference data is used where supported.
7. **Food cost prices are indicative.** They are not live prices and have not been verified against every shop or region.
8. **Cost ranges are uncertainty bands**, not statistical confidence intervals or guaranteed minimum/maximum retail prices.
9. **Unpriced recipe ingredients remain unpriced.** A partial subtotal must never be presented as a verified full cost.
10. **Nutrition is approximate.** It is not medical advice or laboratory analysis.
11. **Allergy checks are name-based.** They cannot guarantee no hidden allergen or cross-contact.
12. **Rate limiting is process-local** as described in the release notes. Multi-worker/multi-instance deployment needs shared infrastructure such as Redis-backed rate limiting.
13. **HTTPS is deployment-level.** Configure it at the hosting platform or reverse proxy; local Uvicorn is not a public production server.
14. **Email-based password reset is not implemented.** The recovery-code approach avoids an email provider.
15. **Public production deployment still requires a deployment-specific security review**, monitoring, backup/restore testing, privacy/legal review and load testing.

---

## 12. Recommended next engineering phases

These are recommendations, not claims that the features are already implemented.

### Phase A — Make first-run setup easier
- Add a guided setup command or script.
- Detect missing recipe index and offer an explicit build step.
- Provide clear progress/errors for dataset download and indexing.
- Add a setup doctor command for environment variables, DB and provider connectivity.

### Phase B — Database reliability
- Add Alembic migrations.
- Test SQLite migration/upgrade paths.
- Design a controlled PostgreSQL migration and data verification procedure.
- Add backup/restore documentation and tests.

### Phase C — Automated integration coverage
- Authenticated API tests across user accounts.
- Multi-user isolation tests for every user-owned resource.
- Mocked Groq and USDA failure tests.
- Full Recipe Studio → save → cookbook → cooking session → pantry/shopping/meal-plan regression workflow.

### Phase D — Deployment readiness
- Staging environment and CI pipeline.
- Shared rate limiter for multi-worker deployment.
- Reverse-proxy body-size limits and HTTPS.
- Structured logging, monitoring and error reporting.
- Restore drills and operational runbook.

### Phase E — UX refinement
- Continue responsive mobile/tablet verification.
- Consistent loading/error/empty states.
- Accessibility and keyboard checks.
- Improve search, account settings and destructive-action confirmations.

---

## 13. Project directory structure

```text
mise_recipe_ai_mvp/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── database.py
│   ├── security.py
│   ├── recipe_engine.py
│   ├── intelligence.py
│   ├── budget.py
│   ├── recipe_discovery/
│   │   ├── __init__.py
│   │   ├── ingestion.py
│   │   ├── indexer.py
│   │   ├── search.py
│   │   └── quality.py
│   └── static/
│       ├── index.html
│       ├── app.js
│       └── styles.css
├── data/
│   └── ingredient_prices_in.json
├── tests/
│   ├── test_security_routes_static.py
│   ├── test_nutrition_intelligence.py
│   ├── test_budget_kitchen.py
│   ├── test_meal_planner_helpers.py
│   └── test_kitchen_upgrade_schema.py
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
└── MISE_8_6_RELEASE_NOTES.md
```

Generated/local files such as `.env`, `.venv/`, `mise.db`, Hugging Face cache and `data/recipes/recipe_index.sqlite3` are created locally and should not be committed or shared.

---

## 14. Release summary

**Mise 8.6.2** represents the supplied project ZIP with the realistic-costing update:

- Separate fresh/paste price entries for selected ingredients.
- Ingredient-specific spoon conversions.
- Fractional quantity parsing.
- Expanded ingredient price catalogue.
- Low/typical/high indicative planning ranges.
- Exact user-entered price overrides.
- Existing strict/flexible budget validation behaviour and partial-estimate warnings.

This document describes the code and setup represented by the inspected archive. If the codebase changes, update this document and the architecture diagram together.
