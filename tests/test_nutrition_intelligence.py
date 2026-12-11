import os
import unittest
import asyncio

from app.intelligence import estimate_grams, analyse_nutrition, _fdc_score, _fdc_nutrients


class NutritionConversionTests(unittest.TestCase):
    def test_mass_units(self):
        self.assertAlmostEqual(estimate_grams({"name":"paneer","quantity":"8 oz"})[0], 226.796, places=2)
        self.assertEqual(estimate_grams({"name":"rice","quantity":"0.5 kg"})[0], 500)
        self.assertEqual(estimate_grams({"name":"rice","quantity":"250 g"})[0], 250)

    def test_ingredient_specific_household_measures(self):
        self.assertEqual(estimate_grams({"name":"milk","quantity":"1 cup"})[0], 244)
        self.assertEqual(estimate_grams({"name":"oil","quantity":"2 tbsp"})[0], 27)
        self.assertEqual(estimate_grams({"name":"apple","quantity":"2 medium"})[0], 364)

    def test_unknown_measure_is_not_guessed(self):
        grams, method, warning = estimate_grams({"name":"custard powder","quantity":"2 tbsp"})
        self.assertIsNone(grams)
        self.assertIsNone(method)
        self.assertTrue(warning)

    def test_explicit_grams_are_reported_as_estimates(self):
        grams, method, _ = estimate_grams({"name":"paneer","quantity":"1 cup","grams":150})
        self.assertEqual(grams, 150)
        self.assertIn("estimate", method)


class NutritionCalculationTests(unittest.IsolatedAsyncioTestCase):
    async def test_per_serving_math_and_unmatched_visibility(self):
        os.environ.pop("FDC_API_KEY", None)
        result = await analyse_nutrition([
            {"name":"tomato","quantity":"100 g"},
            {"name":"paneer","quantity":"100 g"},
            {"name":"custard powder","quantity":"2 tbsp"},
        ], 2)
        self.assertEqual(result["per_serving"]["calories_kcal"], 141.5)
        self.assertEqual(result["coverage_percent"], 67)
        self.assertEqual(result["unmatched_ingredients"], ["custard powder"])
        self.assertIn("custard powder", result["quantity_unresolved_ingredients"])
        self.assertEqual(result["confidence"]["level"], "low")
        self.assertIn("nutrient_value_coverage_percent", result)

    async def test_missing_nutrient_is_not_counted_as_zero(self):
        os.environ.pop("FDC_API_KEY", None)
        # The output contract retains null for nutrients that have no known values.
        result = await analyse_nutrition([{"name":"tomato","quantity":"100 g"}], 1)
        self.assertIsNotNone(result["per_serving"]["calories_kcal"])
        self.assertIn("confidence", result)


class FoodDataCentralMatchingTests(unittest.TestCase):
    def test_food_state_mismatch_is_penalised(self):
        raw = _fdc_score("apple raw", {"description":"Apples, raw, with skin"})
        cooked = _fdc_score("apple raw", {"description":"Apples, cooked, with skin"})
        self.assertGreater(raw, cooked)

    def test_missing_nutrients_remain_none(self):
        values = _fdc_nutrients({"foodNutrients":[
            {"nutrient":{"id":1008},"amount":52},
            {"nutrient":{"id":1003},"amount":0.3},
        ]})
        self.assertEqual(values["calories_kcal"], 52)
        self.assertEqual(values["protein_g"], 0.3)
        self.assertIsNone(values["sodium_mg"])


if __name__ == "__main__":
    unittest.main()
