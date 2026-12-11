# Mise 8.2 — Security & Account Management

A polished recipe-generation web app with accounts, ingredient input, dietary preferences,
Groq-powered recipe generation, approximate nutrition estimates, and saved recipes.

## Run
1. Python 3.10+
2. `python -m venv .venv`
3. Activate it (`.venv\\Scripts\\activate` on Windows; `source .venv/bin/activate` on macOS/Linux)
4. `pip install -r requirements.txt`
5. Copy `.env.example` to `.env`; optionally add your Groq API key.
6. `uvicorn app.main:app --reload`
7. Open http://127.0.0.1:8000

Without a Groq key, a deterministic demo recipe generator keeps the app testable. When a key is configured, Groq API errors are displayed instead of silently falling back to demo mode.
Set `GROQ_API_KEY` and optionally `GROQ_MODEL` to use Groq. Model availability and free
quotas can change.

## Important
Nutrition figures are estimates, not laboratory analysis or medical advice. Mise reports
ingredient matching, weight-conversion methods, data coverage and confidence so users can
review what contributed to a result. Unknown ingredients or measures are not silently
assigned generic weights. Allergy checking remains a basic ingredient-name screen, not a
guarantee against allergens or cross-contamination. Always check product labels.
Change `SECRET_KEY` before any deployment. This MVP is intended for local development.

## Mise 7.5 — Nutrition Intelligence 3.0

- Expanded mass conversions (g, kg, mg, oz and lb).
- Ingredient-specific cup, tablespoon, teaspoon and piece estimates.
- No generic volume-to-weight fallback for unknown ingredients.
- More conservative FoodData Central candidate ranking with preparation-state penalties.
- Per-serving and whole-recipe nutrient values, nutrient coverage and ingredient coverage.
- Confidence labels and explicit warnings for local-reference matches, missing nutrients,
  unmatched ingredients and unresolved quantities.
- Recipe detail includes a nutrition recalculation action.
- Recalculation is bounded by an API timeout and never changes the recipe itself.

Run the focused nutrition regression suite with:

```powershell
python -m unittest discover -s tests -v
```

USDA FoodData Central matching requires `FDC_API_KEY`. Without it, supported foods use
Mise's local reference data and the result is labelled accordingly. Branded products and
ambiguous ingredient names should be checked against package labels.


## Mise 2.0 — AI Chef Mode

This version adds an interactive cooking workflow on top of the existing recipe studio:

- Start a cooking session from a generated or saved recipe.
- Navigate one instruction at a time.
- Track completed steps and cooking progress.
- Pause and resume the session (progress is saved in SQLite).
- Run a step timer in the browser.
- Ask the Groq-powered AI Chef questions using the recipe and current-step context.

### Upgrade an existing installation

1. Stop the existing server with `Ctrl + C`.
2. Back up your current `mise.db` file.
3. Extract this version into a new folder, or replace the old project files.
4. Copy your existing `.env` into the project root. Keep your existing `SECRET_KEY`, `DATABASE_URL`, `GROQ_API_KEY`, and `GROQ_MODEL`.
5. Activate your virtual environment and install requirements:

   ```powershell
   pip install -r requirements.txt
   ```

6. Start the server:

   ```powershell
   uvicorn app.main:app --reload
   ```

The new `cooking_sessions` table is created automatically by SQLAlchemy `create_all`; existing users and saved recipes are retained if you keep using the same `mise.db` file.

### Notes

- AI Chef chat requires a working Groq API key and model configuration.
- Cooking timers run in the browser; they are not server-side alarms and require the cooking page to remain open.
- AI-generated cooking guidance can be imperfect. Follow safe food-handling practices and verify food temperatures where relevant.
- This is still a development MVP. Before public deployment, add stronger session controls, CSRF protections where applicable, rate limiting, structured logging, database migrations, and automated tests.


## Mise 2.1 — Recipe Discovery and Multiple AI Options

This upgrade adds:
- A browsable starter catalogue on the dashboard, with search and cuisine filters.
- "Make this recipe" actions that use the selected dish as a concept and ask the configured recipe provider to create its full recipe.
- Multi-option recipe generation: requests aim for four distinct options, with a minimum of two accepted.
- A choice screen so users select one recipe before opening its full details or starting AI Chef Mode.
- Explicit demo labelling when no Groq key is configured. Demo options are sample ideas, not LLM-generated recipes.

The catalogue is a curated set of starter ideas, not a live database of thousands of recipes. Full recipes are generated on demand. Groq may return fewer than four distinct valid options; the API rejects fewer than two rather than pretending it generated a full set.


## Mise 3.0 — Nutrition Intelligence & Recipe Validation

### New modules
- `app/intelligence.py`: ingredient normalisation/mapping, nutrition estimation, dietary screening and recipe-quality checks.
- Nutrition is calculated from ingredient gram weights and serving count. The app reports coverage and unmatched ingredients rather than silently treating missing values as zero.
- The bundled Mise reference table is an approximate fallback. It is not labelled as USDA data.
- Optional USDA FoodData Central lookup is enabled by adding `FDC_API_KEY` to `.env`. The API key can be requested from https://fdc.nal.usda.gov/api-key-signup.html. FDC lookup is used for ingredients not mapped by the local reference table.
- Recipe generation now runs quality and dietary checks before returning options. Fewer than two recipes passing checks returns a visible error.
- The recipe view displays calories, protein, carbohydrates, fat, fibre, sugars, sodium, ingredient-match coverage, and validation status.

### Configure USDA FoodData Central (optional but recommended)
Add this to `.env`:
```env
FDC_API_KEY=your_usda_fooddata_central_api_key
```
Restart the server after editing `.env`. Without this key, Mise still works using the clearly labelled bundled reference data. FDC matching is currently attempted for ingredients not found in the local reference table; it is not a medical-grade allergen or nutrition verification system.

### Important limitations
- Recipe quantities that cannot be converted to grams are not included in the nutrition calculation.
- Generic units such as "1 medium" need a future ingredient-specific weight conversion table for better estimates.
- Name-based dietary checks cannot guarantee absence of allergens, cross-contact or hidden ingredients.
- The quality engine performs deterministic structural and plausibility checks; it does not prove a recipe is delicious, safe or factually correct.


## Mise 3.0.1 — Groq response compatibility fix

Some Groq responses may contain a top-level JSON array instead of the requested
`{"recipes": [...]}` object. The multi-option parser now accepts either shape,
as well as `options` / `recipe_options` object keys. It still validates each
recipe and the API still requires at least two valid distinct options.
The frontend now displays structured API error details more clearly.


## Mise 4.0 — Personalisation & Recommendation Engine

### New features
- Personal kitchen profile: dietary style, favourite cuisines, favourite ingredients and disliked ingredients.
- Persistent preferences stored per account in SQLite.
- Recipe feedback: Loved it, Liked it, Not for me, and I cooked this.
- Cooking story: completed cooking count, feedback count, positive feedback count and recent cooking sessions.
- Personalised suggestions ranked from the user's saved cookbook using explicit cuisine, diet, ingredient and feedback signals.
- Disliked recipe titles and disliked ingredients are excluded from the saved-recipe recommendation shortlist.

### New API routes
- `GET /api/profile/preferences`
- `PUT /api/profile/preferences`
- `POST /api/recipes/feedback`
- `GET /api/profile/insights`
- `GET /api/recommendations`

### Database compatibility
Mise 4.0 adds `user_preferences` and `recipe_feedback` tables. SQLAlchemy `create_all` creates these new tables on startup without deleting existing users, saved recipes or cooking sessions. Back up `mise.db` before upgrading.

### Recommendation limitations
This is a transparent, rule-based first recommender, not a trained machine-learning model. It ranks recipes already saved by the user; it does not yet discover or generate new recipes based on a learned taste embedding. Recommendations improve as the user saves recipes and gives feedback. New accounts see an empty-state prompt until they have saved recipes.


## Mise 4.0.1 — Preference enforcement and generation loader

- Saved disliked ingredients are now loaded from the authenticated user's kitchen profile before recipe generation.
- Saved disliked ingredients and current-form exclusions are merged and sent to Groq as hard exclusions.
- Generated recipes are checked against the merged exclusions by the dietary validator before being returned to the frontend.
- Saved favourite ingredients are included as soft generation preferences.
- Added an animated, accessible cooking-pot loader with rotating progress messages while the recipe generation request is in flight.
- The loader is indeterminate: it does not pretend to show a precise percentage or ETA.
- The loader is hidden on both success and failure.


## Mise 4.0.3 — Recipe generation crash fix

Fixed the `500 Internal Server Error` during option generation. The endpoint injects saved `favourite_ingredients` into `GenerateIn`, but the field was missing from that Pydantic schema. It is now declared with an empty-list default and a maximum of 40 entries.


## Mise 5.0 — Smart Pantry & Meal Planning

### Smart pantry
- User-scoped pantry inventory with quantity, unit, category, storage location, purchase date, expiry date and low-stock threshold.
- Add stock (matching name + unit increases the existing quantity), consume one unit, and remove items.
- Low-stock, expiring-soon and expired counts; expiry reminders are shown in the pantry workspace.
- Use pantry contents as the ingredient list for AI recipe generation.

### Shopping list
- Add grocery items manually, mark items purchased, and remove items.
- Add missing ingredients from the currently selected recipe; items already represented in pantry stock are skipped.

### Weekly meal planner
- Add the currently selected recipe to a date and meal slot (Breakfast, Lunch, Dinner or Snack).
- View and remove planned meals for the current week.

### Pizza generation loader
- Replaced the orbit loader with a rotating pizza illustration using Mise's terracotta, warm cheese, and sage accents.
- Honors reduced-motion preferences.

### Database note
The new tables are created automatically by SQLAlchemy on application startup. Existing SQLite users can keep their `mise.db`; the new tables are added without deleting existing accounts, recipes, preferences, feedback, or cooking sessions.

### Current limitations
- Expiry reminders are displayed in-app; there are no background push/email notifications.
- Pantry-to-recipe matching is ingredient-name based and does not yet reconcile units or partial quantities precisely.
- Shopping-list missing-item matching is name-based; quantity aggregation across recipes is a future refinement.
- Meal planning currently stores recipes by date and meal slot; it does not yet enforce nutrition goals or automatically balance a weekly plan.


## Mise 7.0 — Adaptive Taste & Recipe Personalisation

- Recipe feedback now contributes ingredient and cuisine preference signals.
- `Loved`, `Liked`, and `I cooked this` feedback increase preference weights; `Not for me` feedback adds ingredient exclusions and cuisine penalties.
- Profile favourites and dislikes remain explicit preference controls.
- Both multi-option generation and curated single-recipe generation now incorporate saved dislikes and learned feedback.
- Curated catalogue cards now request one recipe matching the selected dish, rather than returning four unrelated alternatives.
- Recommendation ranking now uses preferred cuisines, dietary preference, favourite ingredients, and prior recipe feedback.
- Recommendation cards explain the strongest matching signals (for example, preferred cuisine or ingredients you enjoy).
- Clicking **Create a recipe** clears stale recipe results, selected recipe details, and any previous generation loader while preserving the user's form inputs and profile.
- Generation requests use a request sequence guard so a response from an older request cannot overwrite the latest workspace.

### Personalisation boundaries
- This is a transparent, rule-based recommendation model, not a trained machine-learning recommender.
- Negative feedback is treated as a strong preference signal, not a medical allergy declaration; users must still enter allergies explicitly and verify food labels.
- Feedback-based ingredient signals come from recipes the user rated, and may need more interactions before recommendations become meaningful.


## Nutrition Intelligence 2.0 configuration

Mise calculates recipe nutrition from ingredient-level food-composition values. Configure
`FDC_API_KEY` in the project-root `.env` file to enable USDA FoodData Central search.
Do not commit `.env` or share the key.

Example `.env` entry:

```env
FDC_API_KEY=your_usda_fooddata_central_api_key
```

When configured, Mise searches USDA FoodData Central Foundation and SR Legacy records
for each ingredient and prefers a sufficiently close USDA candidate. If a lookup fails
or no sufficiently close candidate is found, a supported local Mise reference value may
be used and is identified in the ingredient mapping. Without the key, only the local
reference dataset is used.

Nutrition values are scaled from per-100-g food composition values using the ingredient's
edible gram estimate, summed for the whole recipe, and divided by servings. Explicit
recipe-supplied gram values are treated as estimates. Common household measures use
ingredient-specific approximate weights; unknown measures are not assigned a generic
weight and are excluded with a warning. Review the ingredient mapping, food state and
warnings in the recipe's nutrition details. These values are estimates, not medical advice.


## Mise 7.3.0 — Hugging Face Recipe Discovery (Phase 1)

Phase 1 adds a reproducible dataset-ingestion and local-index pipeline. It is
separate from the ingredient-based recipe generator and does not change the
existing Groq generation, AI Chef, USDA nutrition, authentication, cookbook,
pantry, shopping-list, or meal-planning workflows.

### Dataset configuration

The public source defaults to:

- Repository: `annweshadas2004/sous-chef-recipes`
- CSV: `processed/sous_chef_final_cleaned.csv`
- Revision: `main`

Copy the new Hugging Face settings from `.env.example` into your local `.env`
if you want to override the defaults. The repository is public, so `HF_TOKEN`
is optional. Do not commit a personal Hugging Face token.

### Build the local index (Windows PowerShell)

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.recipe_discovery.indexer --rebuild
```

`huggingface_hub` downloads the CSV into its local cache (configured by
`HF_CACHE_DIR`). Re-running the command reuses the cached dataset revision
when available. Mise does not contact Hugging Face for every search request.
The separate SQLite search index is written to
`data/recipes/recipe_index.sqlite3` by default. The source CSV is not modified.

Check index status:

```powershell
python -m app.recipe_discovery.indexer --status
```

For an offline/local CSV test:

```powershell
python -m app.recipe_discovery.indexer --rebuild --csv .\path\to\sous_chef_final_cleaned.csv
```

To use a different index location, set `MISE_RECIPE_INDEX_PATH` or pass
`--index`. The index stores each original source field, a stable content-based
recipe ID (not the recipe title), source row number, and deterministic quality
flags. Duplicate titles remain separate records. FTS5 is enabled when the
Python SQLite build supports it; otherwise the normal indexed tables remain
available for a later LIKE-based search implementation.

The index build is atomic: a failed build leaves the previous completed index
untouched. The generated index and Hugging Face cache are excluded from source
control and are not bundled into the application ZIP.

### Quality metadata limitations

Quality flags report missing/short fields and unknown cuisine/diet labels. They
do not verify recipe correctness, cooking safety, ingredient quantities, image
associations, or nutritional values. This phase only ingests and indexes source
records; search API and frontend integration are subsequent phases.


## Mise 7.3.0 — Recipe Discovery API (Phase 2)

The Hugging Face dataset remains separate from ingredient-based recipe generation.
The existing Create a Recipe workflow continues to use the existing Groq recipe
generation endpoint. The existing daily recommendation implementation is retained.

After building the Phase 1 index, authenticated users can use:

- `GET /api/discovery/status` — index status.
- `GET /api/discovery/recipes?q=biryani&page=1&page_size=12` — search.
- `GET /api/discovery/recipes/{recipe_id}` — retrieve the original record.

Optional search parameters: `cuisine`, `diet`, `page`, `page_size` (maximum 48),
and `complete_only=true`. Search uses the separate read-only SQLite index and FTS5
when available. Cuisine and diet filters use actual non-Unknown dataset values.
The frontend discovery catalogue calls this API, displays paginated results, and
opens the original source recipe in a detail dialog. Incomplete-source flags are
shown; source images are not displayed because image-to-recipe mapping is not verified.

The discovery endpoints require the existing Mise bearer-token authentication.
Build the index before starting the app:
`python -m app.recipe_discovery.indexer --rebuild`


### Authentication regression protection (7.3.1)
The browser clears a stored token only when `/api/me` explicitly returns HTTP 401/403. Failures in Cookbook, cooking-session, profile, or recipe-discovery loading are isolated and do not sign the user out.


## Phase 3 — Groq recipe experience
- Recipes of the Day are generated by Groq using saved diet, cuisine, favourite/disliked ingredients and recent recipe feedback.
- Hugging Face search remains retrieval-only. Selecting a result calls `POST /api/discovery/recipes/{recipe_id}/generate` to produce a normal Mise recipe.
- Generated search results use the existing recipe card, nutrition, save, meal-planning and cooking workflows.
- Every displayed recipe includes recipe-specific Groq AI Chef chat at `POST /api/recipes/chat`.
- Ingredient-led `POST /api/recipes/generate-options` is retained unchanged.


## Mise 7.3.3 — stability and workflow repair

- Temporarily removed the Recipes of the Day interface and its startup request. The daily-generation API remains dormant for possible later reintroduction.
- Fixed startup ordering for the pending cooking-session state so the latest-session loader no longer hits a temporal-dead-zone `ReferenceError`.
- Removed the obsolete discovery-detail modal bindings that ran before their markup existed and caused a null `.onclick` exception. Search results continue through the Groq adaptation route.
- Bound the Start cooking button when the recipe view is rendered.
- Ingredient-led generation now accepts one complete, validated Groq option instead of discarding the entire response when Groq returns fewer than two. The normal multi-option response remains unchanged when multiple valid options are returned.
- Preserved recipe-specific AI chat, recipe display, nutrition analysis, Cookbook, meal planning, pantry and authentication routes.

Validation performed for this build: Python compilation, JavaScript syntax check, isolated API tests for registration/session verification, ingredient generation and nutrition payload, cooking-session create/latest/progress, recipe-specific chat, and one-option generation. Tests used a local isolated SQLite database and mocked Groq chat; live Groq credentials and the user's Windows database were not available, so live external-provider verification remains necessary.


## 7.3.4 generation performance repair

- USDA FoodData Central ingredient lookups now run concurrently (bounded concurrency) with short per-request timeouts instead of serial 15-second waits.
- Recipe nutrition is isolated from recipe generation: if nutrition cannot finish within its budget, the recipe is still returned with an explicit nutrition warning.
- Nutrition calculations across generated options run concurrently.
- Groq recipe adaptation and multi-option generation use bounded request timeouts and smaller output budgets.
- The browser has a finite AI-request timeout and displays a retry message rather than leaving the blocking loader indefinitely.
- Existing ingredient-led generation, authentication, cooking-session, Cookbook and recipe-search routes are retained.

The 7.3.4 performance checks include Python compilation, JavaScript syntax validation, and a mocked 12-ingredient USDA lookup test confirming concurrent lookup execution. Live Groq and USDA credentials are required for end-to-end provider verification.


## Mise 7.4 — Mood-aware generation and AI Chef presentation

- Adds an optional free-text mood/craving field to ingredient-based recipe generation. Leaving it blank preserves the existing workflow.
- Sends mood context to Groq for both multi-option and single-recipe generation. Dietary settings and explicit exclusions take priority.
- Derives taste context on the server from the authenticated user's saved profile and recipe feedback; client-supplied preference summaries are overwritten.
- Uses positive feedback to prioritise favourite ingredients/cuisines. Repeated negative feedback is treated as a soft preference signal; it is not misrepresented as an allergy. Explicit profile dislikes and user-entered exclusions remain hard exclusions.
- Renders AI Chef Markdown headings, lists, emphasis, code blocks, blockquotes and tables as styled HTML after escaping model output.
- Does not change authentication, database models, saved-recipe persistence, cooking-session endpoints, nutrition calculations or Hugging Face retrieval.

## Mise 7.6 — Intelligent Meal Planner 2.0

The weekly planner now provides a seven-day calendar with Breakfast, Lunch, Dinner and Snack slots. Existing `/api/meal-plan` records and the existing add-from-recipe modal remain compatible.

New authenticated endpoints:
- `GET /api/meal-plan/insights?start=YYYY-MM-DD&end=YYYY-MM-DD` — week summary, pantry coverage, repeated ingredients and indicative cost estimate.
- `GET /api/meal-plan/suggestions` — ranks saved Cookbook recipes using dietary preferences, preferred cuisines, feedback and pantry overlap.
- `POST /api/meal-plan/shopping-list?start=YYYY-MM-DD&end=YYYY-MM-DD` — consolidates missing ingredients from the selected week's meals into the existing shopping list while excluding ingredients already found in the pantry.

Cost estimates use a small built-in indicative India reference-rate table and only quantities that can be converted conservatively. They are not live prices or a guarantee of actual spend; unpriced ingredients are listed separately. Cup/spoon conversions are deliberately not guessed without ingredient-specific density data.

No database schema changes are required. All new queries are scoped to the authenticated user.


## Mise 8.0 — AI Nutrition & Health Insights

The Nutrition Insights workspace adds:
- Daily rows and a seven-day view of stored recipe nutrition for completed cooking sessions.
- Weekly calories, protein and fibre trends, plus carbohydrates, fat, sugar and sodium totals where available.
- Planned-versus-completed comparison. Planned meals are never counted as actual intake.
- Optional user-defined daily calorie, protein and fibre targets.
- Lightweight contextual notes and explicit data-quality limitations.

Nutrition totals use the recipe's saved `nutrition.per_serving` values. Missing nutrients remain unavailable rather than being treated as zero. A completed cooking session is a Mise activity signal, not proof of the amount consumed. No medical diagnosis, calorie prescription or health claim is made. Targets are user-entered reference points.

New authenticated endpoints:
- `GET /api/nutrition/insights?start=YYYY-MM-DD&end=YYYY-MM-DD` (maximum 31 days)
- `GET /api/nutrition/targets`
- `PUT /api/nutrition/targets` with `calories_kcal`, `protein_g`, and `fibre_g` (each optional/null)

A new `nutrition_targets` table is created automatically by SQLAlchemy `create_all`; existing tables and user data are not reset.


## Mise 8.1 — Smart Shopping, Pantry 2.0 and Personalisation 5.0

This release extends the existing Pantry, Shopping List, Meal Planner and Kitchen Profile rather than creating parallel systems.

- Shopping list entries support optional user-entered estimated and actual costs, purchased timestamps, and pending/purchased totals. These are user-provided prices, not live market prices.
- Pantry stock can be updated from a recipe using the explicit **Update pantry stock** action. The service only deducts quantities when it can safely interpret the recipe quantity and match compatible units; skipped items are reported rather than guessed.
- Existing pantry expiry dates, low-stock thresholds, ingredient suggestions, meal-plan shopping-list generation and pantry-aware suggestions remain in place.
- `/api/personalisation/profile` exposes explainable taste signals derived from explicit recipe feedback, saved recipes, completed cooking sessions, preferences and user-entered nutrition targets.
- The Kitchen Profile shows an evolving taste summary. Existing recommendation logic remains the source of recipe ranking; this release does not train a separate ML model or infer health conditions.

Existing SQLite databases receive additive shopping-cost columns at startup. Back up `mise.db` before upgrading. For non-SQLite databases, apply equivalent additive migrations before deployment.


## Mise 8.2 — Security and account management

- Access JWTs expire after `ACCESS_TOKEN_MINUTES` (default 30 minutes).
- Refresh tokens are random, stored hashed in the database, rotated on refresh, and sent in an HttpOnly, SameSite=Strict cookie.
- Sign-out and password changes increment the user's token version and revoke refresh sessions.
- Password changes require the current password and a new password of at least 10 characters containing letters and numbers.
- The account identity area opens User Settings. Email-based password recovery is intentionally not enabled.
- In-memory rate limiting is suitable only for a single application process; use a shared Redis-backed limiter for multi-worker or multi-instance production.
- Set `ENVIRONMENT=production`, a unique `SECRET_KEY` (at least 32 characters), `COOKIE_SECURE=true`, `REQUIRE_HTTPS=true`, and explicit `CORS_ORIGINS` before deployment.
- `MAX_REQUEST_BYTES` defaults to 2 MiB. The application rejects requests whose declared Content-Length exceeds this limit; enforce an additional body-size limit at the reverse proxy.
- HTTPS must be terminated/enforced by the hosting platform or reverse proxy. Do not expose the development server directly to the public internet.


### Production checklist before public deployment

1. Configure a unique `SECRET_KEY` (at least 32 characters) and `ENVIRONMENT=production`.
2. Set `COOKIE_SECURE=true` and `REQUIRE_HTTPS=true` behind a correctly configured HTTPS reverse proxy.
3. Set `CORS_ORIGINS` to the exact frontend origin(s); keep it empty for same-origin deployment.
4. Configure `MAX_REQUEST_BYTES`, `AUTH_RATE_LIMIT`, and `AI_RATE_LIMIT` for your expected traffic.
5. Use a shared Redis-backed rate limiter for multiple workers/instances; the built-in limiter is process-local.
6. Configure a reverse-proxy request-body limit as well; application middleware checks declared Content-Length.
7. Use PostgreSQL and a migration workflow before a multi-user public deployment. The current SQLite setup is retained for local development.
8. Run an authenticated end-to-end test in the deployment environment. Runtime API tests could not be executed in the build environment because `python-jose` was not installed there; install all dependencies from `requirements.txt`.

Email-based password reset and account deletion are intentionally deferred. Users can change passwords only after authenticating with their current password.


## Mise 8.3 — UX refinement and account recovery

### Password recovery without an email provider
Mise uses a one-time recovery code instead of email delivery:
- New accounts receive a recovery code once after registration. Save it securely.
- Existing accounts can generate or replace their recovery code from User Settings.
- Only a SHA-256 hash of the code is stored in the database.
- Recovery requires the registered email, the recovery code, and a valid new password.
- A successful recovery consumes the code and revokes existing sessions.
- If the code is lost, an authenticated user can generate a replacement in User Settings. There is intentionally no email-based recovery.

### Account settings and deletion
- Click the profile name, avatar or email in the sidebar to open User Settings.
- Change password requires the current password.
- Account deletion requires the current password and typing `DELETE`.
- Deletion permanently removes account-owned recipes, pantry, shopping, preferences, feedback, meal plans, cooking sessions, nutrition targets and refresh sessions.

### UX updates
- Responsive small-screen navigation and mobile/tablet layouts.
- Search and filter controls retain debounced recipe discovery.
- Accessible labels, focus styles, live error regions and keyboard-dismissable dialogs.
- Consistent disabled/loading button feedback.
- Confirmation prompts before deleting saved recipes, pantry items, shopping items or meal-plan entries.
- Improved empty-state styling and consistent card treatment.

### Upgrade note
The SQLite startup migration adds `users.recovery_code_hash` without dropping existing data. Back up `mise.db` before upgrading.


## Mise 8.3.1 — Responsive layout correction
A follow-up correction replaces the previous mobile layout overrides that conflicted with legacy fixed-sidebar rules. On phone widths, the sidebar becomes a compact wrapping navigation/header, the profile row stays horizontal, the main content resets its desktop left margin, and discovery filters become full-width stacked controls. Tablet widths use a narrower fixed sidebar and a two-column discovery grid. CSS was parsed and checked; device/browser visual verification is still required.


## Mise 8.4 — Budget Kitchen

### What it does
- Optional per-person, per-meal budget input on recipe generation.
- Strict mode rejects recipes whose independently calculated cost per serving exceeds the user's budget. Flexible mode displays generated options even when they exceed the limit, with a visible pass/fail result.
- Groq receives affordability guidance but does not calculate or certify prices.
- Deterministic backend costing uses ingredient quantities, a packaged Indian ingredient reference catalogue, and per-user price overrides.
- Pantry-aware costing reports total recipe value separately from estimated additional shopping cost.
- Missing ingredients can be added to the existing shopping list with estimated additional cost.
- Per-user price overrides are private and can be reset to reference prices.

### Price data limitations
The initial Kolkata/West Bengal catalogue is a set of illustrative reference estimates, not live market data or verified retailer quotes. Users should adjust prices to their local shops. Ingredient prices or units that cannot be matched are marked unpriced; unknown ingredients are never assumed to cost zero. Cup/spoon conversions are approximate and should be treated as estimates.

### API endpoints
- `GET /api/budget/prices`
- `PUT /api/budget/prices/{ingredient_key}`
- `DELETE /api/budget/prices/{ingredient_key}`
- `POST /api/budget/estimate`
- `POST /api/budget/shopping-list`

All endpoints require an authenticated user. User price overrides are isolated by user ID.

### Database
A new `user_ingredient_prices` table is created additively by SQLAlchemy metadata creation. Existing tables and data are not dropped. Back up `mise.db` before upgrading.


## Release note — Mise 8.6 Budget Kitchen
This build is based on the uploaded Mise 8.5 desktop-colours/fonts project and adds the Budget Kitchen functionality described above. The budget feature is optional; requests without a meal budget follow the existing recipe-generation path.


## Mise 8.6.1 — Budget validation fix

- Flexible mode now displays recipes with incomplete price coverage as **unverified partial estimates** instead of rejecting them.
- Flexible mode displays complete estimates above budget with an **above budget** warning.
- Strict mode continues to reject incomplete price coverage and complete estimates above budget.
- Added mushroom / button mushroom to the initial ingredient reference catalogue.
- Recipe cards explicitly state that partial totals exclude unpriced ingredients and cannot verify budget fit.
- Added regression tests for strict/flexible acceptance behaviour and mushroom price lookup.


## Mise 8.6.2 — More realistic ingredient costing

- Separate reference entries for fresh ginger, fresh garlic, ginger paste and garlic paste.
- Added reference entries for common missing recipe ingredients including red chilli powder, black pepper, coriander powder, oils, soy sauce and common whole spices.
- Ingredient-specific teaspoon/tablespoon conversions replace the previous generic 5 g teaspoon assumption.
- Added household measure parsing for fractions such as 1/2 tsp and mixed amounts such as 1 1/2 tbsp.
- Reference prices now include an indicative planning band (-15% to +20%) around the central reference value. This is an uncertainty allowance, not a verified market-price survey.
- Cost results show low/high planning ranges for recipe total, per-serving cost, additional shopping and individual ingredients.
- User-entered prices remain exact overrides; the system does not invent a range around a price the user has supplied.
- Generic "oil" resolves to neutral cooking oil; mustard oil requires an explicit mustard-oil name.
