from pydantic import BaseModel, EmailStr, Field
from typing import List

class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class GenerateIn(BaseModel):
    ingredients: List[str] = Field(min_length=1, max_length=30)
    diet: str = "No preference"
    cuisine: str = "Any"
    servings: int = Field(default=2, ge=1, le=12)
    max_minutes: int = Field(default=35, ge=10, le=240)
    allergies: List[str] = Field(default_factory=list)
    preferred_dish: str | None = Field(default=None, max_length=120)
    mood: str | None = Field(default=None, max_length=500)
    favourite_ingredients: List[str] = Field(default_factory=list, max_length=40)
    preferred_cuisines: List[str] = Field(default_factory=list, max_length=12)
    personalisation_context: str = Field(default="", max_length=1200)
    budget_per_person: float | None = Field(default=None, ge=20, le=5000)
    budget_mode: str = Field(default="strict", pattern="^(strict|flexible)$")

class SaveIn(BaseModel):
    recipe: dict


class CookingSessionIn(BaseModel):
    recipe: dict

class CookingProgressIn(BaseModel):
    current_step: int = Field(ge=0)
    completed_steps: List[int] = Field(default_factory=list)
    status: str = "active"

class ChefChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1500)


class PreferenceIn(BaseModel):
    diet: str = Field(default="No preference", max_length=60)
    cuisines: List[str] = Field(default_factory=list, max_length=12)
    disliked_ingredients: List[str] = Field(default_factory=list, max_length=40)
    favourite_ingredients: List[str] = Field(default_factory=list, max_length=40)

class FeedbackIn(BaseModel):
    recipe: dict
    reaction: str = Field(default="loved", pattern="^(loved|liked|not_for_me|cooked)$")
    rating: int | None = Field(default=None, ge=1, le=5)


class PantryItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    quantity: float = Field(default=1, ge=0)
    unit: str = Field(default="pcs", max_length=30)
    category: str = Field(default="Other", max_length=40)
    storage: str = Field(default="Pantry", max_length=30)
    purchase_date: str | None = None
    expiry_date: str | None = None
    low_stock_threshold: float = Field(default=1, ge=0)


class ShoppingItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    quantity: str = Field(default="", max_length=60)
    category: str = Field(default="Other", max_length=40)
    estimated_cost: float | None = Field(default=None, ge=0, le=1000000)


class ShoppingUpdateIn(BaseModel):
    purchased: bool


class MealPlanIn(BaseModel):
    plan_date: str = Field(min_length=10, max_length=10)
    meal_type: str = Field(default="Dinner", pattern="^(Breakfast|Lunch|Dinner|Snack)$")
    recipe: dict


class RecipeChatIn(BaseModel):
    recipe: dict
    message: str = Field(min_length=1, max_length=1500)


class ShoppingCostIn(BaseModel):
    estimated_cost: float | None = Field(default=None, ge=0, le=1000000)
    actual_cost: float | None = Field(default=None, ge=0, le=1000000)


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class PasswordRecoveryIn(BaseModel):
    email: EmailStr
    recovery_code: str = Field(min_length=20, max_length=80)
    new_password: str = Field(min_length=10, max_length=128)


class AccountDeleteIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    confirmation: str = Field(pattern="^DELETE$")


class IngredientPriceUpdateIn(BaseModel):
    price: float = Field(gt=0, le=100000)
    reference_quantity: float = Field(gt=0, le=100000)
    reference_unit: str = Field(default="kg", pattern="^(kg|g|litre|ml|piece|dozen)$")
