# Mise --- The Intelligent Kitchen Companion

## Complete Product Vision, Feature Roadmap, Research Foundations and System Architecture

**Document type:** Product requirements and technical roadmap\
**Product:** Mise\
**Current milestone:** Groq-powered recipe-generation MVP\
**Long-term vision:** An AI-powered cooking, nutrition and
kitchen-management platform

------------------------------------------------------------------------

## 1. Executive Summary

Mise is envisioned as an intelligent kitchen companion that helps users
move from available ingredients to meal ideas, from recipes to guided
cooking, and from individual meals to better kitchen and food-management
habits.

The product should not be limited to generating recipes. Its long-term
capabilities can include:

1.  AI-powered recipe creation.
2.  Interactive, conversational cooking guidance.
3.  Personalised recipe recommendations.
4.  Nutrition analysis and dietary constraint checking.
5.  Digital pantry and expiry management.
6.  Shopping-list and meal-planning tools.
7.  Image- and video-based food understanding.
8.  Recipe knowledge retrieval and intelligent validation.
9.  Community and household collaboration.
10. Production-grade security, reliability and deployment.

The development strategy is incremental. The existing MVP should be
stabilised before adding AI Chef Mode, and nutrition, food safety and
allergy-related claims should rely on verified data and deterministic
checks rather than unverified LLM output.

### Product positioning

> **Mise --- Your kitchen. Your ingredients. Your personal AI chef.**

### Five product pillars

  -----------------------------------------------------------------------
  Pillar                              Purpose
  ----------------------------------- -----------------------------------
  Create                              Generate recipes from ingredients,
                                      preferences and constraints

  Cook                                Guide users through recipes with an
                                      interactive AI Chef

  Understand                          Explain nutrition and dietary
                                      information using structured data

  Manage                              Organise pantry inventory, expiry
                                      dates, shopping and meal plans

  Learn                               Improve recommendations using user
                                      preferences and cooking history
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 2. Current MVP Scope

The current MVP is a working foundation, not the complete product. Its
implementation should be verified through functional testing.

### 2.1 Authentication and account management

-   User registration.
-   Login and logout.
-   Password hashing.
-   Individual user accounts.
-   User-specific saved recipes.
-   Token/session-based authentication.
-   Persistent data using SQLite.

### 2.2 Dashboard

-   Welcome dashboard after login.
-   Create-a-recipe workspace.
-   My Cookbook section.
-   Saved-recipe counter.
-   User profile information.
-   Navigation between application sections.

### 2.3 Ingredient-based recipe generation

-   Manually enter available ingredients.
-   Generate recipes using Groq LLM.
-   Select preferred cuisine.
-   Specify serving count.
-   Set maximum preparation/cooking time.
-   Select dietary preferences.
-   Specify ingredients to avoid.
-   Generate recipe titles and descriptions.
-   Generate ingredient quantities.
-   Generate numbered cooking instructions.
-   Generate preparation and cooking times.
-   Generate difficulty levels and cooking tips.

### 2.4 Recipe presentation and saving

-   Recipe title and description.
-   Cuisine information.
-   Preparation and cooking times.
-   Difficulty and serving information.
-   Ingredient list with quantities.
-   Numbered cooking instructions.
-   Save recipes to the user's cookbook.
-   Identify recipe generation source (Groq or demo).

### 2.5 Basic nutrition estimation

-   Estimated calories.
-   Estimated protein.
-   Estimated carbohydrates.
-   Estimated fats.
-   Per-serving nutrition display.

**Current limitation:** The MVP's basic nutrition calculation uses a
limited built-in food reference table. It is not a comprehensive
nutrition database and must not be presented as clinically accurate.

------------------------------------------------------------------------

## 3. Complete Feature Roadmap

## Phase 1 --- Core Application and MVP

**Status:** Implemented in the initial MVP; each feature requires
testing.

1.  User registration.
2.  Secure login and logout.
3.  Password hashing.
4.  User-specific data.
5.  Dashboard and navigation.
6.  Ingredient entry.
7.  Cuisine selection.
8.  Serving-size selection.
9.  Time constraints.
10. Dietary preferences and exclusions.
11. Groq-based recipe generation.
12. Structured ingredient quantities.
13. Step-by-step instructions.
14. Cooking and preparation time.
15. Difficulty level.
16. Recipe tips.
17. Recipe saving.
18. Cookbook persistence.
19. Basic nutrition estimates.
20. Transparent generation-source label.

## Phase 2 --- AI Chef Mode

**Priority:** Next major release.

### 2.1 Interactive cooking assistant

1.  Start Cooking button on each recipe.
2.  Dedicated cooking-mode interface.
3.  Display one instruction at a time.
4.  Previous and Next step navigation.
5.  Cooking progress indicator.
6.  Mark steps as completed.
7.  Pause and resume cooking sessions.
8.  Show ingredients needed for the current step.
9.  Show relevant ingredient quantities.
10. Show estimated duration for each step.
11. Contextual cooking tips.
12. Common-mistake warnings.

### 2.2 Conversational AI Chef

The assistant should receive structured context about the recipe,
current step, ingredients, equipment and prior conversation.

Example questions:

-   How do I know when the onions are properly sautéed?
-   Can I replace butter with oil?
-   My curry is too watery. What should I do?
-   How much salt should I add?
-   What if my potatoes are still hard?
-   Can I skip the ginger?

Features:

1.  Context-aware conversation.
2.  Questions about current instructions.
3.  Ingredient substitution suggestions.
4.  Cooking troubleshooting.
5.  Cooking-technique explanations.
6.  Beginner-friendly explanations.
7.  Equipment-aware suggestions.
8.  Conversation history within a cooking session.
9.  Follow-up questions.
10. Explain why a cooking step is necessary.

### 2.3 Smart cooking timers

1.  Timers attached to recipe steps.
2.  Multiple simultaneous timers.
3.  Notifications when timers finish.
4.  Pause, resume and reset.
5.  Suggested timers based on instructions.
6.  Remaining-time display.
7.  Timer alerts.

### 2.4 Voice-controlled AI Chef

1.  Voice questions.
2.  Spoken instructions.
3.  Hands-free next-step commands.
4.  Voice-controlled timers.
5.  Speech-to-text.
6.  Text-to-speech.
7.  Interruptions and follow-up questions.
8.  Multilingual voice support.

**Implementation recommendation:** Build numbered steps, progress,
contextual chat and timers first. Add voice after the interaction model
is reliable.

## Phase 3 --- Personalisation and Recommendations

### 3.1 User food profile

1.  Favourite cuisines.
2.  Favourite ingredients.
3.  Disliked ingredients.
4.  Preferred spice levels.
5.  Preferred cooking styles.
6.  Vegetarian/non-vegetarian preferences.
7.  Dietary restrictions.
8.  Allergies and exclusions.
9.  Cooking skill level.
10. Preferred meal types.
11. Available cooking equipment.
12. Typical cooking-time preference.

### 3.2 Personalised recipe recommendations

1.  Recommendations based on previous activity.
2.  Recommendations based on saved favourites.
3.  Recommendations based on pantry ingredients.
4.  Recommendations based on dietary preferences.
5.  Recommendations based on nutritional goals.
6.  Alternatives to previously cooked recipes.
7.  New cuisine discovery.
8.  Skill-level-aware recommendations.
9.  Time-aware recommendations.
10. Learn from ratings and feedback.

### 3.3 Recipe ratings and feedback

1.  Rate recipes from 1--5 stars.
2.  Write reviews.
3.  Mark favourites.
4.  Record successful or unsuccessful preparation.
5.  Give feedback on quantities.
6.  Give feedback on instructions.
7.  Save personal modifications.
8.  Use feedback to improve recommendations.

### 3.4 Adaptive recipe generation

1.  Adjust serving quantities.
2.  Scale ingredient quantities.
3.  Adapt instructions when serving size changes.
4.  Adjust spice levels.
5.  Replace unavailable ingredients.
6.  Suggest budget-friendly alternatives.
7.  Generate recipes for meal occasions.
8.  Adapt instructions to beginner, intermediate and advanced cooks.

## Phase 4 --- Nutrition Intelligence

### 4.1 Comprehensive nutritional analysis

1.  Calories.
2.  Protein.
3.  Carbohydrates.
4.  Total fat.
5.  Saturated fat.
6.  Dietary fibre.
7.  Sugar.
8.  Sodium.
9.  Cholesterol.
10. Vitamins.
11. Minerals.
12. Per-ingredient nutrition.
13. Per-serving nutrition.
14. Whole-recipe nutrition.
15. Recipe nutrition comparison.

### 4.2 Personal nutrition dashboard

1.  Daily calorie tracking.
2.  Protein tracking.
3.  Carbohydrate tracking.
4.  Fat tracking.
5.  Meal-wise summaries.
6.  Breakfast, lunch, dinner and snack tracking.
7.  Weekly summaries.
8.  Nutritional history.
9.  Personal targets.
10. Progress visualisation.

### 4.3 Nutrition-aware recipe generation

1.  Recipes within a calorie target.
2.  High-protein recipes.
3.  Low-sodium recipes.
4.  High-fibre recipes.
5.  Recipes based on macro targets.
6.  Nutritional comparison of alternative ingredients.
7.  Ingredient substitution recommendations.
8.  Nutrition-based filtering.
9.  Dietary restriction checks.
10. Explain nutritional trade-offs.

### 4.4 Food composition database integration

1.  Integrate USDA FoodData Central.
2.  Map recipe ingredients to standard food items.
3.  Convert quantities to approximate weights.
4.  Calculate nutrition from ingredient-level data.
5.  Account for edible portions where data exists.
6.  Distinguish raw and cooked ingredient records.
7.  Display nutritional data sources.
8.  Show uncertainty when quantities are ambiguous.

**Important:** Nutrition should be calculated from structured
food-composition data, not invented by an LLM. Estimates should disclose
assumptions and uncertainty.

## Phase 5 --- Smart Pantry and Kitchen Management

### 5.1 Digital pantry

1.  Add ingredients to a virtual pantry.
2.  Edit quantities.
3.  Remove consumed ingredients.
4.  Categorise pantry items.
5.  Track available quantities.
6.  Track purchase dates.
7.  Track expiry dates.
8.  Display low-stock ingredients.
9.  Track refrigerator and freezer items.
10. Maintain pantry history.

### 5.2 Expiry and freshness management

1.  Expiry-date reminders.
2.  Near-expiry notifications.
3.  Prioritise ingredients approaching expiry.
4.  Recommend recipes using near-expiry ingredients.
5.  Suggest ways to use leftovers.
6.  Display food-storage guidance.
7.  Suggest freezing or preservation where appropriate.
8.  Track expired ingredients.

### 5.3 AI pantry intelligence

1.  Suggest recipes using pantry ingredients.
2.  Identify missing ingredients.
3.  Suggest substitutes for missing items.
4.  Recommend recipes based on availability.
5.  Suggest which ingredients to use first.
6.  Predict shortages from consumption history.
7.  Generate shopping lists from pantry status.
8.  Recommend quantities to purchase.
9.  Avoid recommending ingredients already sufficiently stocked.

### 5.4 Smart shopping list

1.  Add items manually.
2.  Generate lists from recipes.
3.  Identify missing ingredients.
4.  Combine ingredients from multiple recipes.
5.  Calculate total quantities.
6.  Categorise by grocery section.
7.  Mark purchased items.
8.  Estimate grocery expenditure.
9.  Compare planned purchases with pantry inventory.
10. Share shopping lists.

### 5.5 Food-waste reduction

1.  Identify ingredients at risk of being wasted.
2.  Recommend recipes that use them.
3.  Track leftover quantities.
4.  Suggest leftover-based meals.
5.  Track estimated food waste avoided.
6.  Display ingredient-utilisation statistics.
7.  Recommend smarter grocery purchases.
8.  Generate weekly waste-reduction summaries.

## Phase 6 --- Multimodal AI and Computer Vision

### 6.1 Image-based ingredient recognition

1.  Upload ingredient photographs.
2.  Detect ingredients using computer vision.
3.  Identify multiple ingredients in one image.
4.  Display detected names.
5.  Allow correction of detection errors.
6.  Add confirmed ingredients to pantry.
7.  Generate recipes from detected ingredients.

### 6.2 Camera-based cooking assistance

1.  Upload a dish photograph.
2.  Ask the AI Chef about visible cooking conditions.
3.  Identify visible ingredients.
4.  Estimate cooking stages when visually possible.
5.  Ask whether a dish appears overcooked or undercooked.
6.  Receive suggestions for visible problems.
7.  Compare a cooking result with a reference image.

**Safety limitation:** A photograph cannot reliably establish internal
food temperature, doneness or food safety.

### 6.3 Food-image and recipe intelligence

1.  Upload a food photograph.
2.  Identify the likely dish.
3.  Predict possible ingredients.
4.  Generate a candidate recipe.
5.  Recommend similar recipes.
6.  Retrieve recipes by image similarity.
7.  Compare the finished dish with the intended presentation.

### 6.4 Video-based cooking assistance

1.  Upload a cooking video.
2.  Extract instructions from video.
3.  Identify individual cooking steps.
4.  Generate a structured recipe.
5.  Identify ingredients and approximate quantities.
6.  Create a cooking-step timeline.
7.  Navigate to relevant video segments.
8.  Ask questions about video steps.
9.  Convert video instructions into AI Chef Mode.

## Phase 7 --- Advanced AI Intelligence

### 7.1 Ingredient substitution engine

1.  Substitute unavailable ingredients.
2.  Suggest substitutes based on taste.
3.  Suggest substitutes based on texture.
4.  Suggest substitutes based on nutrition.
5.  Suggest substitutes based on cooking function.
6.  Suggest budget-friendly alternatives.
7.  Identify substitutions that affect cooking time.
8.  Explain substitution trade-offs.

### 7.2 Food knowledge graph

Build a structured knowledge system connecting:

-   Ingredients.
-   Recipes.
-   Nutrients.
-   Allergens.
-   Dietary categories.
-   Cuisines.
-   Cooking techniques.
-   Substitutions.
-   Food preparation methods.

Example relationships:

-   Paneer contains protein and fat.
-   Paneer is used in paneer curry and paneer bhurji.
-   Tofu may substitute for paneer in selected recipes.
-   Frying and simmering are different preparation methods.

### 7.3 Retrieval-Augmented Generation (RAG)

1.  Build a verified recipe knowledge base.
2.  Index recipes and instructions.
3.  Retrieve relevant cooking information.
4.  Retrieve ingredient information.
5.  Retrieve nutrition information.
6.  Provide evidence-backed answers.
7.  Use retrieved information for AI Chef questions.
8.  Reduce unsupported cooking claims.

### 7.4 Agentic cooking assistant

Potential specialised agents:

  Agent               Responsibility
  ------------------- ------------------------------
  Recipe Agent        Generate recipes
  Nutrition Agent     Calculate nutritional values
  Dietary Validator   Check dietary restrictions
  Ingredient Agent    Handle substitutions
  Cooking Agent       Guide cooking steps
  Pantry Agent        Manage inventory
  Shopping Agent      Generate shopping lists
  Quality Checker     Validate recipes

Agents should share structured data and deterministic validation rather
than relying only on free-form message passing.

### 7.5 Recipe quality and safety validation

1.  Check ingredient quantities.
2.  Check whether instructions use available ingredients.
3.  Check for missing preparation steps.
4.  Check cooking-time consistency.
5.  Check serving-size consistency.
6.  Check dietary exclusions.
7.  Check allergen conflicts.
8.  Check potentially unsafe food-handling instructions.
9.  Flag unsupported nutrition claims.
10. Display uncertainty where validation is incomplete.

## Phase 8 --- Meal Planning and Lifestyle

### 8.1 Weekly and monthly meal planner

1.  Plan breakfast, lunch and dinner.
2.  Create weekly schedules.
3.  Create monthly schedules.
4.  Generate plans from available ingredients.
5.  Generate plans based on nutritional targets.
6.  Generate plans based on budget.
7.  Automatically create shopping lists.
8.  Replace meals without rebuilding the entire plan.
9.  Save favourite meal plans.
10. View previous plans.

### 8.2 Budget-aware cooking

1.  Set daily or weekly food budgets.
2.  Estimate recipe ingredient costs.
3.  Calculate approximate cost per serving.
4.  Recommend recipes within budget.
5.  Compare alternative ingredient costs.
6.  Generate budget-friendly meal plans.
7.  Track estimated grocery expenditure.

### 8.3 Meal and cooking history

1.  Generated recipe history.
2.  Previously prepared meals.
3.  Cooking frequency.
4.  Favourite cuisines.
5.  Frequently used ingredients.
6.  Cooking statistics.
7.  Recreate previous recipes.
8.  Compare modifications to earlier recipes.

## Phase 9 --- Community and Social Features

### 9.1 Recipe community

1.  Publish personal recipes.
2.  Share generated recipes.
3.  Upload prepared-dish photographs.
4.  Like recipes.
5.  Comment on recipes.
6.  Rate community recipes.
7.  Follow other cooks.
8.  Discover trending recipes.
9.  Search community recipes.
10. Report inappropriate or unsafe content.

### 9.2 Family and shared kitchens

1.  Create a household.
2.  Invite family members.
3.  Share pantry inventory.
4.  Share shopping lists.
5.  Share meal plans.
6.  Set household dietary preferences.
7.  Avoid duplicate grocery purchases.
8.  Assign shopping responsibilities.

## Phase 10 --- Accessibility and Internationalisation

### 10.1 Multilingual Mise

1.  English instructions.
2.  Bengali instructions.
3.  Hindi instructions.
4.  Other supported languages.
5.  Regional ingredient names.
6.  Regional cuisine recommendations.
7.  Language-specific voice interaction.
8.  Unit conversion between grams, cups, tablespoons and other measures.

### 10.2 Accessibility

1.  Screen-reader-friendly interface.
2.  Keyboard navigation.
3.  Adjustable text size.
4.  High-contrast cooking mode.
5.  Voice operation.
6.  Hands-free navigation.
7.  Simple instructions for beginners.

## Phase 11 --- Production, Security and Deployment

### 11.1 Backend and database

1.  Structured recipe database.
2.  User preference database.
3.  Cooking session storage.
4.  Pantry inventory storage.
5.  Shopping-list storage.
6.  Meal-plan storage.
7.  Recipe rating and review storage.
8.  Nutrition history.
9.  Database migrations.
10. Database backups.

### 11.2 API and AI infrastructure

1.  Groq integration.
2.  Additional LLM providers such as Gemini.
3.  Model selection and configuration.
4.  API error handling.
5.  Request timeout handling.
6.  Rate limiting.
7.  Token and API usage tracking.
8.  Response caching where appropriate.
9.  Structured JSON validation.
10. AI response logging.
11. Prompt version management.
12. Transparent provider fallback.

### 11.3 Security

1.  Secure password hashing.
2.  Access-token management.
3.  Input validation.
4.  User-specific data access controls.
5.  API key protection.
6.  Environment-variable management.
7.  Rate limiting and abuse prevention.
8.  Secure database handling.
9.  Protection against common web vulnerabilities.
10. Privacy and account deletion controls.

### 11.4 Deployment and monitoring

1.  Deploy frontend and backend.
2.  Configure production database hosting.
3.  Configure HTTPS.
4.  Automated testing.
5.  Server error monitoring.
6.  AI API failure monitoring.
7.  Application performance monitoring.
8.  Privacy-conscious analytics with appropriate consent.
9.  Automated database backups.
10. Mobile-friendly application experience.

------------------------------------------------------------------------

## 4. Feature Priority and Suggested Development Order

  -----------------------------------------------------------------------
  Priority                Scope                   Objective
  ----------------------- ----------------------- -----------------------
  P0                      Authentication, recipe  Stabilise MVP
                          generation, nutrition,  
                          cookbook                

  P1                      AI Chef, cooking steps, Next major release
                          timers, contextual chat 

  P2                      User profiles,          Personal intelligence
                          personalisation,        
                          ratings                 

  P3                      Food database,          Reliability
                          nutrition engine,       
                          dietary validation      

  P4                      Pantry, expiry          Kitchen management
                          tracking, shopping      
                          lists                   

  P5                      Computer vision, image  Multimodal AI
                          recognition, video      
                          understanding           

  P6                      RAG, knowledge graph,   Advanced intelligence
                          agentic validation      

  P7                      Meal planning,          Product expansion
                          budgeting, community    

  P8                      Voice, multilingual     User experience
                          support, accessibility  

  P9                      Deployment, monitoring, Production readiness
                          security hardening      
  -----------------------------------------------------------------------

**Recommended order:** P0 → P1 → P3 → P2 → P4 → P5 → P6 → P7 → P8 → P9.

Nutrition and dietary correctness should be strengthened before Mise
makes ambitious health-related recommendations.

------------------------------------------------------------------------

# 5. System Architecture

## 5.1 Architecture goals

The architecture should support the current MVP while allowing future
modules to be added without rebuilding the application.

Key principles:

1.  Keep the frontend separate from backend business logic.
2.  Expose application capabilities through documented APIs.
3.  Store recipes, ingredients, instructions and nutrition as structured
    data.
4.  Keep cooking-session state in the application/database, not in LLM
    conversation memory alone.
5.  Use LLMs for generation and explanation, not as the source of truth
    for nutrition or food safety.
6.  Use deterministic validation for dietary restrictions, quantities
    and required fields.
7.  Keep model providers replaceable.
8.  Make errors and generation-source information transparent.

## 5.2 High-level system architecture diagram

``` mermaid
flowchart TB
    U["User"] --> UI["Mise Web / Mobile Frontend"]

    subgraph FRONTEND["Presentation Layer"]
        UI --> DASH["Dashboard"]
        UI --> REC["Recipe Studio"]
        UI --> CHEF["AI Chef Mode"]
        UI --> PAN["Pantry & Shopping"]
        UI --> NUT["Nutrition Dashboard"]
        UI --> PLAN["Meal Planner"]
    end

    subgraph BACKEND["FastAPI Application Layer"]
        API["API Gateway / FastAPI"]
        AUTH["Authentication & User Service"]
        RS["Recipe Service"]
        CS["Cooking Session Service"]
        NS["Nutrition Service"]
        PS["Pantry Service"]
        MS["Meal Planning Service"]
        VAL["Recipe & Dietary Validation"]
    end

    DASH --> API
    REC --> API
    CHEF --> API
    PAN --> API
    NUT --> API
    PLAN --> API

    API --> AUTH
    API --> RS
    API --> CS
    API --> NS
    API --> PS
    API --> MS

    subgraph AI["AI and Intelligence Layer"]
        LLM["LLM Provider Adapter"]
        GROQ["Groq API"]
        GEM["Future Gemini Provider"]
        RAG["Future RAG Retrieval"]
        KG["Future Food Knowledge Graph"]
        CV["Future Computer Vision"]
        LLM --> GROQ
        LLM -. future .-> GEM
        RAG -. context .-> LLM
        KG -. structured facts .-> RAG
        CV -. detected ingredients .-> RS
    end

    RS --> LLM
    CS --> LLM
    VAL --> RS
    NS --> FDC["Food Composition Data\n(e.g. USDA FoodData Central)"]
    RAG --> KB["Verified Recipe & Cooking Knowledge"]

    subgraph DATA["Persistence Layer"]
        DB[("SQLite initially\nPostgreSQL at scale")]
        FILES[("Image / Video Object Storage")]
    end

    AUTH --> DB
    RS --> DB
    CS --> DB
    NS --> DB
    PS --> DB
    MS --> DB
    KB --> DB
    CV --> FILES

    subgraph OPS["Cross-cutting Infrastructure"]
        SEC["Secrets & Access Control"]
        LOG["Logging & Audit"]
        MON["Monitoring & Error Tracking"]
        CACHE["Optional Cache / Rate Limits"]
    end

    API --> SEC
    API --> LOG
    API --> MON
    LLM --> CACHE
```

**Diagram notes:**

-   Solid arrows represent primary application flows.
-   Dashed arrows represent proposed future integrations.
-   SQLite is suitable for the current local MVP. PostgreSQL can be
    introduced when deployment, concurrency and operational requirements
    justify it.
-   Object storage is a future requirement for uploaded images and
    videos.
-   A knowledge graph and RAG layer are optional advanced modules, not
    prerequisites for AI Chef Mode.

## 5.3 Recipe-generation workflow

``` mermaid
flowchart TD
    A["User enters ingredients and preferences"] --> B["Frontend sends recipe request"]
    B --> C["FastAPI validates input"]
    C --> D["Load user preferences"]
    D --> E["Build structured LLM prompt"]
    E --> F["Call Groq through provider adapter"]
    F --> G{"API response successful?"}
    G -- No --> H["Return visible API error"]
    G -- Yes --> I["Parse structured JSON"]
    I --> J["Validate recipe schema"]
    J --> K{"Recipe valid?"}
    K -- No --> L["Retry / return validation error"]
    K -- Yes --> M["Calculate nutrition from food data"]
    M --> N["Save recipe if requested"]
    N --> O["Return recipe to frontend"]
    O --> P["Display source and estimates"]
```

The application should never silently label a demo recipe as an
AI-generated recipe. Demo mode should be explicit.

## 5.4 AI Chef workflow

``` mermaid
flowchart TD
    A["User clicks Start Cooking"] --> B["Create cooking session"]
    B --> C["Load recipe and structured steps"]
    C --> D["Display current step"]
    D --> E{"User action"}
    E -- Next --> F["Update progress"]
    E -- Previous --> D
    E -- Ask question --> G["Send question + recipe + current step"]
    G --> H["Groq AI Chef response"]
    H --> I["Display contextual answer"]
    I --> D
    E -- Start timer --> J["Application timer"]
    J --> K["Notify when timer ends"]
    K --> D
    F --> L{"All steps complete?"}
    L -- No --> D
    L -- Yes --> M["Complete cooking session"]
    M --> N["Ask for rating and feedback"]
```

**Critical design rule:** The backend or frontend application controls
progress and timers. The LLM explains and adapts instructions but must
not be trusted to maintain authoritative session state.

## 5.5 Suggested technology stack

  Layer                 Current / proposed technology
  --------------------- ----------------------------------------------------
  Frontend              HTML, CSS, JavaScript in current MVP
  Future frontend       React or Next.js
  Backend               Python, FastAPI
  Database              SQLite initially
  Future database       PostgreSQL
  ORM                   SQLAlchemy
  Authentication        JWT-based authentication
  LLM                   Groq API
  Future LLM            Gemini or other provider adapters
  Nutrition data        USDA FoodData Central
  RAG                   Embeddings, vector database and retrieval pipeline
  Computer vision       OpenCV and suitable vision models
  Image/video storage   Object storage
  Deployment            Docker and a suitable cloud platform
  Testing               Pytest and frontend/API integration tests

The technology stack should evolve only when a feature requires it. Do
not introduce Kubernetes, a graph database or multiple agents into the
MVP without a concrete need.

------------------------------------------------------------------------

## 6. Suggested Data Model

The following is a proposed future relational data model. It is not a
claim that all these tables exist in the current MVP.

  Entity                     Purpose
  -------------------------- -------------------------------------------
  users                      Account and authentication data
  user_profiles              Preferences and cooking profile
  recipes                    Recipe metadata and ownership
  recipe_ingredients         Ingredient quantities and units
  recipe_steps               Ordered cooking instructions
  nutrition_facts            Ingredient and recipe nutrition estimates
  saved_recipes              User cookbook relationships
  recipe_ratings             Ratings and feedback
  cooking_sessions           Active and completed cooking sessions
  cooking_step_progress      Completed steps and progress
  cooking_timers             Timer state and duration
  chef_conversations         AI Chef session messages
  pantry_items               Ingredient inventory
  pantry_transactions        Additions and consumption
  shopping_lists             Shopping list metadata
  shopping_list_items        Individual shopping entries
  meal_plans                 Weekly or monthly meal plans
  meal_plan_items            Meals assigned to dates and slots
  food_items                 Standardised food composition records
  ingredient_substitutions   Validated substitution relationships
  audit_logs                 Security and important application events

### Important relationships

-   One user can own many recipes.
-   One recipe can contain many ingredients.
-   One recipe can contain many ordered steps.
-   One user can have many cooking sessions.
-   One cooking session belongs to one recipe.
-   One user can maintain many pantry items.
-   One meal plan can contain many meal-plan entries.
-   One food item can be referenced by multiple recipe ingredients.

------------------------------------------------------------------------

## 7. Research Foundations and Inspirations

The following publications were identified as relevant directions for
selected features. They are research inspirations; the roadmap does not
imply that Mise has implemented or reproduced their algorithms.

  -----------------------------------------------------------------------
  Research / publication  Venue / year            Relevant Mise feature
  ----------------------- ----------------------- -----------------------
  Inverse Cooking: Recipe CVPR, 2019              Image-to-recipe
  Generation from Food                            generation
  Images                                          

  Pic2Prep: A Multimodal  AAAI, 2025              Multimodal AI Chef
  Conversational Agent                            
  for Cooking Assistance                          

  Yum-Me: A Personalized  ACM TOIS, 2017          Personalised nutrition
  Nutrient-Based Meal                             recommendations
  Recommender System                              

  DietQA: A Comprehensive 2025                    Dietary-aware RAG and
  Framework for                                   retrieval
  Personalized Multi-Diet                         
  Recipe Retrieval                                

  Recipe1M+: A Dataset    IEEE TPAMI, 2019        Food-image and recipe
  for Learning                                    retrieval
  Cross-Modal Embeddings                          
  for Cooking Recipes and                         
  Food Images                                     

  Smart Strategies for    Procedia Computer       Pantry and expiry
  Household Food Waste    Science, 2022           management
  Management                                      

  From Watching to        2026                    Video-based cooking
  Cooking: Interactive                            guidance
  Assistance for                                  
  Short-Form Video                                
  Recipes                                         

  Nutrient-Aware          2026                    Nutrition-aware
  Personalized Meal                               recommendation and
  Recommendation Using                            verification
  Structured Food                                 
  Knowledge and                                   
  Constraint Verification                         
  -----------------------------------------------------------------------

### How to use the research responsibly

1.  Read the original paper before claiming to implement its method.
2.  Record the exact algorithm, dataset and evaluation metrics used.
3.  Distinguish inspiration from direct reproduction.
4.  Check licensing and dataset usage conditions.
5.  Evaluate any reproduced approach on a suitable benchmark.
6.  Cite the original publication in project reports and presentations.
7.  Do not claim research-level novelty merely because the application
    combines an LLM with recipes.

**Bibliographic verification required:** Before using these entries in a
formal academic paper, verify exact author lists, publication details,
DOI and final title against the publisher or proceedings. The table is a
roadmap-level reference list, not a complete formal bibliography.

------------------------------------------------------------------------

## 8. Quality, Safety and Reliability Requirements

### 8.1 Recipe quality

-   Validate required recipe fields.
-   Validate ingredient and instruction structure.
-   Check that steps reference available ingredients.
-   Check that quantities are plausible.
-   Check that serving adjustments are consistent.
-   Make generation source visible.
-   Preserve the original generated recipe for reproducibility.

### 8.2 Dietary and allergy handling

-   Treat allergy exclusions as hard constraints where possible.
-   Validate ingredient aliases and hidden ingredient names.
-   Check substitution ingredients as well as original ingredients.
-   Do not rely on an LLM's assurance that a recipe is allergen-free.
-   Display uncertainty and advise users to verify packaged-food labels.
-   Avoid presenting the application as a medical or clinical nutrition
    service.

### 8.3 Nutrition reliability

-   Use structured food-composition records.
-   Record the source food item and quantity mapping.
-   Record raw/cooked state where available.
-   Distinguish calculated values from estimates.
-   Display per-serving assumptions.
-   Do not fabricate missing nutrient values.

### 8.4 AI reliability

-   Handle timeouts and provider errors explicitly.
-   Validate structured responses.
-   Keep prompts versioned.
-   Log provider/model metadata without exposing secrets.
-   Apply request limits.
-   Provide transparent demo mode.
-   Do not silently replace failed AI responses with mock content.

------------------------------------------------------------------------

## 9. MVP Acceptance Criteria

Before beginning AI Chef Mode, verify the following:

-   [ ] A user can register.
-   [ ] A user can log in and log out.
-   [ ] A user can enter ingredients.
-   [ ] A user can select dietary preferences.
-   [ ] Groq generates a structured recipe.
-   [ ] The recipe contains ingredient quantities.
-   [ ] The recipe contains numbered instructions.
-   [ ] Nutrition estimates are clearly labelled.
-   [ ] A user can save a recipe.
-   [ ] Saved recipes persist after refresh and re-login.
-   [ ] Different users cannot access each other's private recipes.
-   [ ] Invalid Groq configuration produces a visible error.
-   [ ] Demo mode is explicitly labelled.
-   [ ] Recipe validation catches malformed model output.

------------------------------------------------------------------------

## 10. Recommended Development Milestones

### Mise 1.0 --- Recipe Studio

-   Stabilise authentication.
-   Stabilise Groq integration.
-   Improve structured recipe validation.
-   Improve cookbook persistence.
-   Integrate a proper food-composition source.
-   Add automated tests.

### Mise 2.0 --- AI Chef

-   Interactive cooking mode.
-   Step navigation and progress.
-   Context-aware Groq chat.
-   Timers and notifications.
-   Cooking session persistence.

### Mise 3.0 --- Personal Kitchen

-   User food profiles.
-   Personalised recommendations.
-   Recipe ratings.
-   Pantry inventory.
-   Expiry notifications.
-   Shopping lists.

### Mise 4.0 --- Nutrition and Intelligence

-   USDA-backed nutrition.
-   Dietary constraint validation.
-   Nutrition-aware recommendations.
-   Ingredient substitution engine.
-   RAG over verified cooking knowledge.

### Mise 5.0 --- Multimodal Kitchen

-   Ingredient image recognition.
-   Food-image understanding.
-   Video-to-recipe workflows.
-   Voice-controlled AI Chef.
-   Multilingual cooking support.

### Mise 6.0 --- Connected Kitchen Platform

-   Meal planning.
-   Budget-aware cooking.
-   Household collaboration.
-   Recipe community.
-   Food waste analytics.
-   Production deployment and monitoring.

------------------------------------------------------------------------

## 11. Final Product Vision

Mise should become an intelligent kitchen companion that connects recipe
creation, guided cooking, nutrition, personalisation and kitchen
management in one coherent application.

The defining experience should be:

1.  A user enters ingredients or scans them.
2.  Mise recommends suitable recipes.
3.  The user selects a recipe.
4.  Mise explains its ingredients and nutrition.
5.  The user starts AI Chef Mode.
6.  The AI Chef guides the user through every step.
7.  The user asks questions, uses timers and receives contextual help.
8.  The completed recipe is saved to the cookbook.
9.  Pantry quantities can be updated.
10. Future recommendations learn from the user's preferences and
    feedback.

**Build the reliable cooking workflow first. Add intelligence where it
solves a real user problem. Keep safety-critical calculations grounded
in structured data.**

That is the foundation for making Mise more than a recipe-generation
demo.

------------------------------------------------------------------------

## 12. Reference and Further Reading

The research list in Section 7 should be treated as a starting point.
Verify publication metadata and retrieve the original papers before
citing them in academic work.

Suggested research areas for further literature review:

-   Conversational recommender systems.
-   Recipe recommendation and food computing.
-   Multimodal retrieval for food images.
-   Image-to-recipe generation.
-   Cooking activity recognition.
-   Human-computer interaction for hands-free cooking.
-   Food composition databases and nutrient estimation.
-   Household food waste and inventory optimisation.
-   Retrieval-augmented generation and knowledge graphs.
-   Constraint satisfaction for dietary and allergen validation.
