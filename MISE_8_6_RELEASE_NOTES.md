# Mise 8.6 — Budget Kitchen

- Optional per-person, per-meal budget input in recipe generation.
- Strict and flexible budget modes.
- Groq receives affordability constraints but never supplies authoritative prices.
- Backend deterministic ingredient costing.
- Initial Kolkata/West Bengal reference catalogue (indicative estimates only).
- Per-user ingredient price overrides with restore-to-reference option.
- Pantry-aware total recipe value and additional shopping cost.
- Recipe cost breakdown in recipe results and recipe-option cards.
- Budget-aware shopping-list integration with estimated missing-item costs.
- New authenticated APIs under `/api/budget`.
- New `user_ingredient_prices` database table, created additively.
- Five budget calculation and isolation tests added.

Price catalogue values are starting estimates, not verified live retail prices. Users should adjust them to local shops. Unsupported ingredients or quantities are flagged rather than treated as free.


## Mise 8.6.1 hotfix
- Fixed flexible mode rejecting recipes with any unpriced ingredient.
- Flexible mode now returns partial estimates with `verified=false`, `passed=null`, and status `unverified_partial_estimate`.
- Strict mode still rejects any incomplete estimate.
- Fully priced recipes over budget are shown with `status=over_budget` in flexible mode and rejected in strict mode.
- Added mushroom and button mushroom reference price entries.
- Added five regression tests covering these cases.


## Mise 8.6.2 costing accuracy update
- Fixed generic teaspoon conversions using ingredient-specific approximate densities.
- Separated fresh ginger/garlic from ginger/garlic paste and adjusted their indicative reference prices.
- Expanded catalogue coverage for common spices, oils and condiments.
- Added explicit low / typical / high planning cost bands.
- User-adjusted prices override reference bands as exact entered values.
- The cost UI now shows ranges rather than false precision from a single central number.
- Price bands are planning uncertainty allowances, not live market quotes or verified local retail survey results.
