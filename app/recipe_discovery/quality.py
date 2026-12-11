"""Deterministic quality checks for source recipe records.

These checks describe source completeness only. They do not certify recipe
correctness, food safety, or nutritional accuracy.
"""

from __future__ import annotations

from typing import Mapping, Any


def assess_recipe_quality(record: Mapping[str, Any]) -> dict[str, Any]:
    title = str(record.get("title") or "").strip()
    cuisine = str(record.get("cuisine") or "").strip()
    diet = str(record.get("diet") or "").strip()
    ingredients = str(record.get("ingredients_text") or "").strip()
    instructions = str(record.get("instructions_text") or "").strip()
    source = str(record.get("source") or "").strip()

    flags: list[str] = []
    if not title:
        flags.append("missing_title")
    if not ingredients:
        flags.append("missing_ingredients")
    elif len(ingredients) < 30:
        flags.append("short_ingredients")
    if not instructions:
        flags.append("missing_instructions")
    elif len(instructions) < 100:
        flags.append("short_instructions")
    if not cuisine or cuisine.casefold() == "unknown":
        flags.append("unknown_cuisine")
    if not diet or diet.casefold() == "unknown":
        flags.append("unknown_diet")
    if not source:
        flags.append("missing_source")

    content_complete = bool(title and len(ingredients) >= 30 and instructions and len(instructions) >= 100)
    return {
        "is_content_complete": content_complete,
        "has_title": bool(title),
        "has_ingredients": bool(ingredients),
        "has_instructions": bool(instructions),
        "title_length": len(title),
        "ingredients_length": len(ingredients),
        "instructions_length": len(instructions),
        "flags": flags,
    }
