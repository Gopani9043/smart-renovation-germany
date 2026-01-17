# Cost Estimation - Complete Technical Guide

## Table of Contents
1. [Overview](#1-overview)
2. [Complete Data Flow Diagram](#2-complete-data-flow-diagram)
3. [Step-by-Step Process](#3-step-by-step-process)
4. [Code Deep Dive](#4-code-deep-dive)
5. [Request & Response Examples](#5-request--response-examples)
6. [ChromaDB & Embeddings Explained](#6-chromadb--embeddings-explained)
7. [Prompt Engineering](#7-prompt-engineering)
8. [Error Handling & Fallbacks](#8-error-handling--fallbacks)

---

## 1. Overview

### What is Cost Estimation?

Cost Estimation is the core feature that calculates renovation costs based on:
- User's form inputs (renovation type, size, quality, location)
- 2026 German market prices from ChromaDB knowledge base
- Regional price adjustments (Munich +20%, Berlin +10%, etc.)
- AI-powered calculations using Gemini 2.0 Flash

### API Endpoint

```
POST /api/financing/cost-estimation/
```

### Files Involved

```
backend/
├── core/
│   ├── api/
│   │   └── financing/
│   │       ├── views.py              ← API endpoint (CostEstimationView)
│   │       └── urls.py               ← URL routing
│   └── services/
│       ├── financing_rag_service.py  ← RAG logic, ChromaDB, embeddings
│       ├── prompt_builder.py         ← Builds prompts for Gemini
│       └── gemini_service.py         ← Direct Gemini API (fallback)
├── data/
│   └── financing_kb/
│       └── chromadb/                 ← Vector database storage
└── scripts/
    └── ingest_renovation_knowledge.py ← Populates knowledge base
```

---

## 2. Complete Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                          COST ESTIMATION - COMPLETE FLOW                            │
└─────────────────────────────────────────────────────────────────────────────────────┘

 FRONTEND (React)                         BACKEND (Django)                    EXTERNAL
 ================                         ================                    ========

┌─────────────────┐
│  User fills     │
│  renovation     │
│  form           │
│                 │
│  - Type         │
│  - Size         │
│  - Quality      │
│  - Location     │
│  - Features     │
└────────┬────────┘
         │
         │  HTTP POST
         │  /api/financing/cost-estimation/
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│ STEP 1: RECEIVE FORM DATA                                                           │
│ File: views.py → CostEstimationView.post()                                          │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  form_data = request.data                                                           │
│                                                                                     │
│  {                                                                                  │
│    "renovationType": "bathroom",                                                    │
│    "bathroomSize": 8,                                                               │
│    "bathroomRenovationAreas": ["shower_area", "toilet_area", "tiles_surfaces"],     │
│    "qualityPreference": "premium",                                                  │
│    "location": "Munich",                                                            │
│    "designStyle": "modern",                                                         │
│    "bathtubWanted": true,                                                           │
│    ...                                                                              │
│  }                                                                                  │
│                                                                                     │
│  Console Output:                                                                    │
│  ================================================================================   │
│  STEP 1: RECEIVE FORM DATA FROM FRONTEND                                            │
│  ================================================================================   │
│  Received form data: {...}                                                          │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│ STEP 2: BUILD BASIC PROMPT                                                          │
│ File: prompt_builder.py → build_cost_estimation_prompt()                            │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  prompt_builder = PromptBuilder()                                                   │
│  prompt = prompt_builder.build_cost_estimation_prompt(form_data)                    │
│                                                                                     │
│  Generated Prompt (simplified):                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │ You are an expert German home renovation cost estimator.                     │   │
│  │                                                                              │   │
│  │ PROJECT DETAILS:                                                             │   │
│  │ - Renovation Type: Bathroom                                                  │   │
│  │ - Size: 8 m²                                                                 │   │
│  │ - Quality: Premium                                                           │   │
│  │ - Location: Munich                                                           │   │
│  │ - Areas: Shower, Toilet, Tiles                                               │   │
│  │                                                                              │   │
│  │ Please provide detailed cost estimation in JSON format...                    │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│  Console Output:                                                                    │
│  ================================================================================   │
│  STEP 2: CONSTRUCT PROMPT FOR GEMINI                                                │
│  ================================================================================   │
│  >>> FULL PROMPT BEING SENT TO GEMINI API <<<                                       │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│ STEP 3: INITIALIZE RAG SERVICE                                                      │
│ File: financing_rag_service.py → get_financing_rag_service()                        │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  rag_service = get_financing_rag_service(api_key=api_key)                           │
│                                                                                     │
│  What happens inside:                                                               │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │ 1. Check if singleton instance exists                                        │   │
│  │ 2. If not, create new FinancingRAGService()                                  │   │
│  │ 3. Load dependencies lazily when needed:                                     │   │
│  │    - import chromadb                                                         │   │
│  │    - import google.generativeai                                              │   │
│  │ 4. Initialize ChromaDB PersistentClient                                      │   │
│  │ 5. Load collection "german_financing_2026"                                   │   │
│  │ 6. Configure Gemini API                                                      │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│  Console Output:                                                                    │
│  ================================================================================   │
│  STEP 3: CALL RAG SERVICE (ENABLED)                                                 │
│  ================================================================================   │
│  Using RAG (ChromaDB + Gemini Embeddings) for cost estimation...                    │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│ STEP 4: ANALYZE WITH RAG - Part A: Build Search Query                               │
│ File: financing_rag_service.py → _build_search_query()                              │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  def _build_search_query(self, form_data):                                          │
│      parts = []                                                                     │
│                                                                                     │
│      # Add renovation type                                                          │
│      renovation_type = form_data.get('renovationType', '')  # "bathroom"            │
│      parts.append(renovation_type)                                                  │
│                                                                                     │
│      # Add type-specific keywords                                                   │
│      type_keywords = {                                                              │
│          'bathroom': 'tiles fixtures plumbing waterproofing shower toilet',         │
│          'kitchen': 'cabinets countertops appliances backsplash',                   │
│          'hvac': 'heating cooling ventilation air conditioning',                    │
│          ...                                                                        │
│      }                                                                              │
│      parts.append(type_keywords['bathroom'])                                        │
│                                                                                     │
│      # Add location for regional pricing                                            │
│      location = form_data.get('location', '')  # "Munich"                           │
│      parts.append(f"regional prices {location}")                                    │
│                                                                                     │
│      # Add quality keywords                                                         │
│      quality = form_data.get('qualityPreference', 'standard')  # "premium"          │
│      parts.append(f"{quality} quality materials")                                   │
│                                                                                     │
│      # Add cost estimation keywords                                                 │
│      parts.append("2026 German market prices cost estimation materials labor")      │
│                                                                                     │
│      # Add financing keywords                                                       │
│      parts.append("KfW BAFA financing programs grants subsidies loans")             │
│                                                                                     │
│      return " ".join(parts)                                                         │
│                                                                                     │
│  RESULT:                                                                            │
│  "bathroom tiles fixtures plumbing waterproofing shower toilet                      │
│   regional prices Munich premium quality materials                                  │
│   2026 German market prices cost estimation materials labor                         │
│   KfW BAFA financing programs grants subsidies loans"                               │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│ STEP 4: ANALYZE WITH RAG - Part B: Generate Query Embedding                         │
│ File: financing_rag_service.py → _embed_query()                                     │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  def _embed_query(self, query: str) -> List[float]:                                 │
│      result = self._genai.embed_content(                                            │
│          model="models/text-embedding-004",                                         │
│          content=query,                                                             │
│          task_type="retrieval_query"                                                │
│      )                                                                              │
│      return result['embedding']                                                     │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │                        EMBEDDING PROCESS                                     │   │
│  │                                                                              │   │
│  │  Input Text:                                                                 │   │
│  │  "bathroom tiles fixtures plumbing..."                                       │   │
│  │                                                                              │   │
│  │           │                                                                  │   │
│  │           ▼                                                                  │   │
│  │  ┌─────────────────────────────────────┐                                     │   │
│  │  │   Gemini text-embedding-004         │  ◄──── Google API Call              │   │
│  │  │   (Neural Network)                  │                                     │   │
│  │  └─────────────────────────────────────┘                                     │   │
│  │           │                                                                  │   │
│  │           ▼                                                                  │   │
│  │  Output Vector (768 dimensions):                                             │   │
│  │  [0.0234, -0.0567, 0.0891, 0.0123, -0.0456, 0.0789, ...]                     │   │
│  │                                                                              │   │
│  │  This vector captures the MEANING of the text, not just keywords.            │   │
│  │  Similar concepts have similar vectors!                                      │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│ STEP 4: ANALYZE WITH RAG - Part C: Search ChromaDB                                  │
│ File: financing_rag_service.py → retrieve_relevant_docs()                           │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  def retrieve_relevant_docs(self, query, k=6):                                      │
│      # Generate query embedding                                                     │
│      query_embedding = self._embed_query(query)                                     │
│                                                                                     │
│      # Search ChromaDB                                                              │
│      results = self.collection.query(                                               │
│          query_embeddings=[query_embedding],                                        │
│          n_results=k  # Return top 6 most similar                                   │
│      )                                                                              │
│                                                                                     │
│      return docs                                                                    │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │                     CHROMADB VECTOR SEARCH                                   │   │
│  │                                                                              │   │
│  │  Query Embedding: [0.0234, -0.0567, 0.0891, ...]                             │   │
│  │                                                                              │   │
│  │           │                                                                  │   │
│  │           ▼                                                                  │   │
│  │  ┌─────────────────────────────────────────────────────────────────────┐    │   │
│  │  │                    ChromaDB Collection                               │    │   │
│  │  │                 "german_financing_2026"                              │    │   │
│  │  │                                                                      │    │   │
│  │  │  ┌─────────────────────────────────────────────────────────────┐    │    │   │
│  │  │  │ Doc 1: Bathroom Renovation Guide                            │    │    │   │
│  │  │  │ Embedding: [0.0230, -0.0560, 0.0888, ...]                   │    │    │   │
│  │  │  │ Similarity: 0.97 (97% match!) ✓                             │    │    │   │
│  │  │  └─────────────────────────────────────────────────────────────┘    │    │   │
│  │  │                                                                      │    │   │
│  │  │  ┌─────────────────────────────────────────────────────────────┐    │    │   │
│  │  │  │ Doc 2: KfW Programs Guide                                   │    │    │   │
│  │  │  │ Embedding: [0.0180, -0.0420, 0.0750, ...]                   │    │    │   │
│  │  │  │ Similarity: 0.89 (89% match!) ✓                             │    │    │   │
│  │  │  └─────────────────────────────────────────────────────────────┘    │    │   │
│  │  │                                                                      │    │   │
│  │  │  ┌─────────────────────────────────────────────────────────────┐    │    │   │
│  │  │  │ Doc 3: BAFA Heating Grants                                  │    │    │   │
│  │  │  │ Embedding: [0.0150, -0.0380, 0.0650, ...]                   │    │    │   │
│  │  │  │ Similarity: 0.82 (82% match!) ✓                             │    │    │   │
│  │  │  └─────────────────────────────────────────────────────────────┘    │    │   │
│  │  │                                                                      │    │   │
│  │  │  ┌─────────────────────────────────────────────────────────────┐    │    │   │
│  │  │  │ Doc 4: Kitchen Renovation Guide                             │    │    │   │
│  │  │  │ Embedding: [-0.0120, 0.0340, -0.0450, ...]                  │    │    │   │
│  │  │  │ Similarity: 0.45 (45% - not relevant) ✗                     │    │    │   │
│  │  │  └─────────────────────────────────────────────────────────────┘    │    │   │
│  │  │                                                                      │    │   │
│  │  └──────────────────────────────────────────────────────────────────────┘    │   │
│  │                                                                              │   │
│  │  Returns: Top 6 documents sorted by similarity                               │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│  Retrieved Documents:                                                               │
│  1. German Bathroom Renovation Guide 2026 (97% match)                               │
│  2. KfW Official Guide 2026 (89% match)                                             │
│  3. BAFA Guidelines 2026 (82% match)                                                │
│  4. Bavaria Regional Programs 2026 (78% match)                                      │
│  5. German Kitchen Guide 2026 (65% match)                                           │
│  6. Bank Loans Guide 2026 (60% match)                                               │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│ STEP 4: ANALYZE WITH RAG - Part D: Build Augmented Prompt                           │
│ File: financing_rag_service.py → build_augmented_prompt()                           │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  def build_augmented_prompt(self, query, form_data, retrieved_docs):                │
│                                                                                     │
│      # Build context from retrieved documents                                       │
│      context_parts = []                                                             │
│      for i, doc in enumerate(retrieved_docs, 1):                                    │
│          source = doc.metadata.get('source', 'Unknown')                             │
│          context_parts.append(                                                      │
│              f"[Source {i}] ({source}):\n{doc.page_content}\n"                      │
│          )                                                                          │
│      context = "\n".join(context_parts)                                             │
│                                                                                     │
│      # Build final augmented prompt                                                 │
│      prompt = f"""..."""                                                            │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │                    AUGMENTED PROMPT (FINAL)                                  │   │
│  │                                                                              │   │
│  │  You are an expert German home renovation cost estimator with access to      │   │
│  │  2026 market data.                                                           │   │
│  │                                                                              │   │
│  │  ═══════════════════════════════════════════════════════════════════════    │   │
│  │  RETRIEVED KNOWLEDGE BASE (use this for accurate calculations):              │   │
│  │  ═══════════════════════════════════════════════════════════════════════    │   │
│  │                                                                              │   │
│  │  [Source 1] (German Bathroom Renovation Guide 2026):                         │   │
│  │  # Bathroom Renovation Costs - Germany 2026                                  │   │
│  │                                                                              │   │
│  │  ## Average Costs by Size                                                    │   │
│  │  - Small Bathroom (4-6 m²): €8,000 - €15,000                                 │   │
│  │  - Medium Bathroom (6-10 m²): €15,000 - €28,000                              │   │
│  │  - Large Bathroom (10-15 m²): €28,000 - €50,000                              │   │
│  │                                                                              │   │
│  │  ## Premium Quality Materials (2026 Prices)                                  │   │
│  │  - Tiles (Villeroy & Boch): €45-80/m²                                        │   │
│  │  - Walk-in Shower (Grohe Rainshower): €2,500 - €4,500                        │   │
│  │  - Bathtub (Duravit): €1,200 - €3,500                                        │   │
│  │  ...                                                                         │   │
│  │                                                                              │   │
│  │  ### Regional Price Factors                                                  │   │
│  │  - Munich/Bavaria: +15-20% above national average                            │   │
│  │  - Frankfurt: +10-15%                                                        │   │
│  │  - Berlin: +5-10%                                                            │   │
│  │  ...                                                                         │   │
│  │                                                                              │   │
│  │  [Source 2] (KfW Official Guide 2026):                                       │   │
│  │  ## KfW Programme 261 - Energy-Efficient Buildings                           │   │
│  │  **Type:** Subsidized Loan                                                   │   │
│  │  **Amount:** Up to €150,000                                                  │   │
│  │  **Interest Rate:** 0.01% - 1.5%                                             │   │
│  │  ...                                                                         │   │
│  │                                                                              │   │
│  │  [Source 3] (BAFA Guidelines 2026):                                          │   │
│  │  ...                                                                         │   │
│  │                                                                              │   │
│  │  ═══════════════════════════════════════════════════════════════════════    │   │
│  │  USER PROJECT DETAILS:                                                       │   │
│  │  ═══════════════════════════════════════════════════════════════════════    │   │
│  │  - Renovation Type: bathroom                                                 │   │
│  │  - Quality Preference: premium                                               │   │
│  │  - Renovation Areas: shower_area, toilet_area, tiles_surfaces                │   │
│  │  - Bathroom Size (m²): 8                                                     │   │
│  │  - Location: Munich                                                          │   │
│  │                                                                              │   │
│  │  ═══════════════════════════════════════════════════════════════════════    │   │
│  │  CRITICAL INSTRUCTIONS:                                                      │   │
│  │  ═══════════════════════════════════════════════════════════════════════    │   │
│  │                                                                              │   │
│  │  1. COST ESTIMATION:                                                         │   │
│  │     - Calculate realistic costs based on retrieved market data               │   │
│  │     - Apply regional price factors (Munich: +15-20%)                         │   │
│  │     - Consider property size, quality level, and renovation scope            │   │
│  │     - Provide itemized breakdown with calculation logic                      │   │
│  │     - Include 15-25% contingency based on project complexity                 │   │
│  │                                                                              │   │
│  │  2. SOURCE CITATIONS:                                                        │   │
│  │     - Always cite sources using [Source X] format                            │   │
│  │     - Reference specific data used in calculations                           │   │
│  │                                                                              │   │
│  │  3. RESPOND IN EXACT JSON FORMAT:                                            │   │
│  │     {                                                                        │   │
│  │       "costEstimate": {                                                      │   │
│  │         "totalEstimatedCost": <calculated_number>,                           │   │
│  │         "breakdown": [...]                                                   │   │
│  │       },                                                                     │   │
│  │       "recommendations": [...]                                               │   │
│  │     }                                                                        │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│ STEP 4: ANALYZE WITH RAG - Part E: Call Gemini LLM                                  │
│ File: financing_rag_service.py → analyze_financing()                                │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  # Generate response using Gemini                                                   │
│  response = self.gemini_model.generate_content(prompt)                              │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │                     GEMINI API CALL                                          │   │
│  │                                                                              │   │
│  │  Augmented Prompt (with RAG context)                                         │   │
│  │           │                                                                  │   │
│  │           ▼                                                                  │   │
│  │  ┌─────────────────────────────────────┐                                     │   │
│  │  │   Gemini 2.0 Flash                  │  ◄──── Google API Call              │   │
│  │  │   (gemini-2.0-flash-exp)            │                                     │   │
│  │  │                                     │                                     │   │
│  │  │   Now the AI has:                   │                                     │   │
│  │  │   ✓ User requirements               │                                     │   │
│  │  │   ✓ 2026 German prices              │                                     │   │
│  │  │   ✓ Regional factors                │                                     │   │
│  │  │   ✓ KfW/BAFA programs               │                                     │   │
│  │  │   ✓ Quality tier pricing            │                                     │   │
│  │  └─────────────────────────────────────┘                                     │   │
│  │           │                                                                  │   │
│  │           ▼                                                                  │   │
│  │  JSON Response with accurate cost estimation                                 │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│  # Parse JSON response                                                              │
│  result = json.loads(self._clean_json_response(response.text))                      │
│                                                                                     │
│  # Add metadata                                                                     │
│  result['metadata'] = {                                                             │
│      'documents_retrieved': len(relevant_docs),                                     │
│      'sources_used': ['German Bathroom Guide 2026', 'KfW Guide 2026', ...],         │
│      'rag_enabled': True,                                                           │
│      'backend': 'ChromaDB + Gemini',                                                │
│      'model': 'gemini-2.0-flash-exp'                                                │
│  }                                                                                  │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│ STEP 5: RETURN RESULT TO FRONTEND                                                   │
│ File: views.py → CostEstimationView.post()                                          │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  response_data = {                                                                  │
│      **cost_estimate,                     # Cost breakdown, total, etc.             │
│      '_originalPrompt': prompt,           # For debugging                           │
│      '_formData': form_data,              # Original user input                     │
│      '_ragEnabled': True,                 # RAG was used                            │
│      '_ragMetadata': rag_metadata,        # Documents retrieved, sources            │
│      '_fullRagResult': rag_result         # Complete RAG response                   │
│  }                                                                                  │
│                                                                                     │
│  return Response(response_data, status=status.HTTP_200_OK)                          │
│                                                                                     │
│  Console Output:                                                                    │
│  ================================================================================   │
│  STEP 5: RETURN RESULT TO FRONTEND                                                  │
│  ================================================================================   │
│  Sending cost estimate back to frontend...                                          │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────┐
│  Frontend       │
│  displays       │
│  cost estimate  │
│  to user        │
└─────────────────┘
```

---

## 3. Step-by-Step Process

### Summary Table

| Step | Action | File | Method |
|------|--------|------|--------|
| 1 | Receive form data | `views.py` | `CostEstimationView.post()` |
| 2 | Build basic prompt | `prompt_builder.py` | `build_cost_estimation_prompt()` |
| 3 | Initialize RAG service | `financing_rag_service.py` | `get_financing_rag_service()` |
| 4a | Build search query | `financing_rag_service.py` | `_build_search_query()` |
| 4b | Generate query embedding | `financing_rag_service.py` | `_embed_query()` |
| 4c | Search ChromaDB | `financing_rag_service.py` | `retrieve_relevant_docs()` |
| 4d | Build augmented prompt | `financing_rag_service.py` | `build_augmented_prompt()` |
| 4e | Call Gemini LLM | `financing_rag_service.py` | `analyze_financing()` |
| 5 | Return result | `views.py` | `Response()` |

---

## 4. Code Deep Dive

### 4.1 API Endpoint (views.py)

```python
# File: core/api/financing/views.py
# Line: 19-194

@method_decorator(csrf_exempt, name='dispatch')
class CostEstimationView(APIView):
    """
    API endpoint for generating cost estimation using Gemini AI
    Receives user's financing form data and returns cost estimate
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            # ═══════════════════════════════════════════════════════════
            # STEP 1: RECEIVE FORM DATA FROM FRONTEND
            # ═══════════════════════════════════════════════════════════
            form_data = request.data
            print(f"Received form data: {form_data}")

            # Validate required fields
            if not form_data.get('renovationType'):
                return Response(
                    {'error': 'renovationType is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # ═══════════════════════════════════════════════════════════
            # STEP 2: CONSTRUCT BASIC PROMPT
            # ═══════════════════════════════════════════════════════════
            prompt_builder = PromptBuilder()
            prompt = prompt_builder.build_cost_estimation_prompt(form_data)

            # ═══════════════════════════════════════════════════════════
            # STEP 3: CALL RAG SERVICE
            # ═══════════════════════════════════════════════════════════
            api_key = os.environ.get('GEMINI_API_KEY')

            try:
                # Get RAG service singleton
                rag_service = get_financing_rag_service(api_key=api_key)

                # Analyze with RAG (this does Steps 4a-4e internally)
                rag_result = rag_service.analyze_financing(
                    form_data=form_data,
                    use_cache=True,      # Cache results for 24 hours
                    debug_mode=True      # Include debug info
                )

                # Extract results
                cost_estimate = rag_result.get('costEstimate', {})
                rag_metadata = rag_result.get('metadata', {})

                print(f"[RAG] Documents Retrieved: {rag_metadata.get('documents_retrieved', 0)}")
                print(f"[RAG] Sources: {rag_metadata.get('sources_used', [])}")

            except Exception as rag_error:
                # ═══════════════════════════════════════════════════════
                # FALLBACK: Direct Gemini if RAG fails
                # ═══════════════════════════════════════════════════════
                print(f"[WARNING] RAG failed: {rag_error}")
                print("Falling back to direct Gemini API...")

                gemini_service = GeminiService(api_key)
                cost_estimate = gemini_service.generate_cost_estimate(prompt)
                rag_metadata = {'rag_enabled': False, 'fallback': True}

            # ═══════════════════════════════════════════════════════════
            # STEP 5: RETURN RESULT TO FRONTEND
            # ═══════════════════════════════════════════════════════════
            response_data = {
                **cost_estimate,
                '_originalPrompt': prompt,
                '_formData': form_data,
                '_ragEnabled': rag_metadata.get('rag_enabled', True),
                '_ragMetadata': rag_metadata,
                '_fullRagResult': rag_result if 'rag_result' in locals() else None
            }

            return Response(response_data, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {'error': 'Failed to generate cost estimation', 'details': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
```

### 4.2 RAG Service - Main Analysis Method

```python
# File: core/services/financing_rag_service.py
# Line: 493-583

def analyze_financing(
    self,
    form_data: Dict[str, Any],
    use_cache: bool = True,
    debug_mode: bool = False
) -> Dict[str, Any]:
    """
    Perform comprehensive RAG analysis for financing

    Args:
        form_data: User's renovation form data
        use_cache: Whether to use response caching
        debug_mode: Whether to include debug information

    Returns:
        Dict containing cost estimate, financing recommendations, and metadata
    """
    # Ensure dependencies are loaded (ChromaDB, Gemini)
    self._ensure_dependencies()

    try:
        # ═══════════════════════════════════════════════════════════
        # CHECK CACHE FIRST
        # ═══════════════════════════════════════════════════════════
        if use_cache:
            cache_key = self._generate_cache_key(form_data)
            cached = self._get_cached_response(cache_key)
            if cached:
                cached['metadata']['cached'] = True
                return cached

        # ═══════════════════════════════════════════════════════════
        # STEP 4a: BUILD SEARCH QUERY
        # ═══════════════════════════════════════════════════════════
        query = self._build_search_query(form_data)
        logger.info(f"[Financing RAG] Search query: {query[:100]}...")

        # ═══════════════════════════════════════════════════════════
        # STEP 4b + 4c: RETRIEVE RELEVANT DOCUMENTS
        # (embedding generation + ChromaDB search happens here)
        # ═══════════════════════════════════════════════════════════
        relevant_docs = self.retrieve_relevant_docs(query=query, k=6)

        if not relevant_docs:
            logger.warning("[Financing RAG] No relevant documents found, using fallback")
            return self._generate_fallback_response(form_data)

        # ═══════════════════════════════════════════════════════════
        # STEP 4d: BUILD AUGMENTED PROMPT
        # ═══════════════════════════════════════════════════════════
        prompt = self.build_augmented_prompt(query, form_data, relevant_docs)

        # ═══════════════════════════════════════════════════════════
        # STEP 4e: CALL GEMINI LLM
        # ═══════════════════════════════════════════════════════════
        logger.info("[Financing RAG] Generating AI response...")
        response = self.gemini_model.generate_content(prompt)

        # Parse JSON response
        result = json.loads(self._clean_json_response(response.text))

        # ═══════════════════════════════════════════════════════════
        # ADD METADATA
        # ═══════════════════════════════════════════════════════════
        result['metadata'] = {
            'documents_retrieved': len(relevant_docs),
            'sources_used': list(set(
                doc.metadata.get('source', 'Unknown') for doc in relevant_docs
            )),
            'rag_enabled': True,
            'backend': 'ChromaDB + Gemini',
            'model': 'gemini-2.0-flash-exp',
            'cached': False,
            'timestamp': datetime.now().isoformat()
        }

        # Cache the result for future requests
        if use_cache:
            self._cache_response(cache_key, result)

        logger.info("[Financing RAG] Analysis completed successfully")
        return result

    except json.JSONDecodeError as e:
        logger.error(f"[Financing RAG] JSON parsing error: {e}")
        return self._generate_fallback_response(form_data, error="JSON parsing failed")
    except Exception as e:
        logger.error(f"[Financing RAG] Error in analysis: {e}")
        return self._generate_fallback_response(form_data, error=str(e))
```

### 4.3 Search Query Builder

```python
# File: core/services/financing_rag_service.py
# Line: 330-374

def _build_search_query(self, form_data: Dict[str, Any]) -> str:
    """Build intelligent search query based on form data"""
    parts = []

    # ═══════════════════════════════════════════════════════════
    # ADD RENOVATION TYPE (most important)
    # ═══════════════════════════════════════════════════════════
    renovation_type = form_data.get('renovationType', '')
    if renovation_type:
        parts.append(renovation_type)

        # Add type-specific keywords for better retrieval
        type_keywords = {
            'bathroom': 'tiles fixtures plumbing waterproofing shower toilet',
            'kitchen': 'cabinets countertops appliances backsplash',
            'basement': 'moisture waterproofing insulation finishing',
            'roofing': 'shingles insulation drainage gutters',
            'electrical': 'wiring outlets switches circuit breaker',
            'plumbing': 'pipes drainage water supply fixtures',
            'hvac': 'heating cooling ventilation air conditioning',
            'flooring': 'tiles laminate parquet installation',
            'windows_doors': 'glazing frames insulation security',
            'exterior': 'facade render insulation painting',
            'general': 'renovation modernization upgrading'
        }

        for key, keywords in type_keywords.items():
            if key in renovation_type.lower():
                parts.append(keywords)
                break

    # ═══════════════════════════════════════════════════════════
    # ADD LOCATION (for regional pricing)
    # ═══════════════════════════════════════════════════════════
    location = form_data.get('location', '')
    if location:
        parts.append(f"regional prices {location}")

    # ═══════════════════════════════════════════════════════════
    # ADD QUALITY KEYWORDS
    # ═══════════════════════════════════════════════════════════
    quality = form_data.get('qualityPreference', 'standard')
    parts.append(f"{quality} quality materials")

    # ═══════════════════════════════════════════════════════════
    # ADD COST ESTIMATION KEYWORDS
    # ═══════════════════════════════════════════════════════════
    parts.append("2026 German market prices cost estimation materials labor")

    # ═══════════════════════════════════════════════════════════
    # ADD FINANCING KEYWORDS
    # ═══════════════════════════════════════════════════════════
    parts.append("KfW BAFA financing programs grants subsidies loans")

    return " ".join(parts)
```

### 4.4 Document Retrieval with Embeddings

```python
# File: core/services/financing_rag_service.py
# Line: 287-328

def retrieve_relevant_docs(
    self,
    query: str,
    k: int = 6,
    filter_metadata: Optional[Dict[str, Any]] = None
) -> List[Document]:
    """Retrieve relevant documents using semantic search"""
    self._ensure_dependencies()

    try:
        if self.collection is None:
            logger.warning("[Financing RAG] Collection not initialized")
            return []

        # ═══════════════════════════════════════════════════════════
        # GENERATE QUERY EMBEDDING
        # Converts text query to 768-dimensional vector
        # ═══════════════════════════════════════════════════════════
        query_embedding = self._embed_query(query)

        # ═══════════════════════════════════════════════════════════
        # SEARCH CHROMADB
        # Finds documents with similar embedding vectors
        # Uses cosine similarity to measure "closeness"
        # ═══════════════════════════════════════════════════════════
        where_filter = filter_metadata if filter_metadata else None

        results = self.collection.query(
            query_embeddings=[query_embedding],  # Our query as a vector
            n_results=k,                          # Return top K results
            where=where_filter                    # Optional metadata filter
        )

        # ═══════════════════════════════════════════════════════════
        # CONVERT TO DOCUMENT OBJECTS
        # ═══════════════════════════════════════════════════════════
        docs = []
        if results and results['documents'] and len(results['documents']) > 0:
            for i in range(len(results['documents'][0])):
                doc = Document(
                    page_content=results['documents'][0][i],
                    metadata=results['metadatas'][0][i] if results['metadatas'] else {}
                )
                docs.append(doc)

        logger.info(f"[Financing RAG] Retrieved {len(docs)} relevant documents")
        return docs

    except Exception as e:
        logger.error(f"[Financing RAG] Error retrieving documents: {e}")
        return []
```

---

## 5. Request & Response Examples

### 5.1 Request Example

```http
POST /api/financing/cost-estimation/ HTTP/1.1
Host: localhost:8000
Content-Type: application/json

{
    "renovationType": "bathroom",
    "bathroomRenovationAreas": ["shower_area", "toilet_area", "tiles_surfaces"],
    "renovationGoal": ["full_renovation"],
    "bathroomType": "main_bathroom",
    "designStyle": "modern",
    "colorSchemeMain": "white",
    "colorSchemeAccent": "gray",
    "metalFinish": "chrome",
    "qualityPreference": "premium",
    "bathroomSize": 8,
    "location": "Munich",
    "bathtubWanted": true,
    "bathtubType": "freestanding",
    "showerType": "walk_in"
}
```

### 5.2 Response Example

```json
{
    "costEstimate": {
        "totalEstimatedCost": 38500,
        "breakdown": [
            {
                "category": "Demolition & Preparation",
                "cost": 2200,
                "description": "Remove old fixtures, tiles, dispose debris. Based on 8m² at €275/m² [Source 1]"
            },
            {
                "category": "Plumbing Work",
                "cost": 5500,
                "description": "New pipes, water supply, drainage. Premium quality fixtures [Source 1]"
            },
            {
                "category": "Electrical Work",
                "cost": 2800,
                "description": "Wiring, outlets, lighting, heated towel rail [Source 1]"
            },
            {
                "category": "Waterproofing",
                "cost": 1400,
                "description": "Professional membrane, DIN 18534 standard [Source 1]"
            },
            {
                "category": "Tiling (Floor & Walls)",
                "cost": 7200,
                "description": "Premium Villeroy & Boch tiles at €65/m², 32m² total coverage [Source 1]"
            },
            {
                "category": "Bathtub (Freestanding)",
                "cost": 4500,
                "description": "Duravit freestanding bathtub, premium range [Source 1]"
            },
            {
                "category": "Walk-in Shower",
                "cost": 4200,
                "description": "Grohe Rainshower system with frameless glass enclosure [Source 1]"
            },
            {
                "category": "Toilet & Basin",
                "cost": 3800,
                "description": "Wall-mounted Grohe toilet + Villeroy & Boch basin with cabinet [Source 1]"
            },
            {
                "category": "Regional Adjustment (Munich)",
                "cost": 5400,
                "description": "+17% Munich premium applied to base cost [Source 1]"
            },
            {
                "category": "Contingency (15%)",
                "cost": 5500,
                "description": "Buffer for unexpected issues [Source 1]"
            }
        ],
        "contingency": 5500,
        "explanation": "This premium bathroom renovation in Munich includes high-end fixtures from German brands (Grohe, Villeroy & Boch, Duravit). The Munich regional factor of +17% has been applied based on 2026 market data. Costs include full demolition, modern plumbing, premium tiles, freestanding bathtub, and walk-in shower. [Source 1: German Bathroom Renovation Guide 2026]"
    },
    "recommendations": [
        {
            "name": "KfW Programme 159 - Barrier-Free Conversion",
            "type": "loan",
            "priority": 1,
            "maxAmount": "€50,000",
            "interestRate": "0.75% - 1.5%",
            "eligibility": "Walk-in shower qualifies for accessibility improvements",
            "pros": ["Low interest", "No age restriction", "Combines with other programs"],
            "cons": ["Must apply through Hausbank"],
            "applicationSteps": ["Contact house bank", "Submit renovation plan", "Get approval before starting"],
            "applicationUrl": "https://www.kfw.de/inlandsfoerderung/Privatpersonen/",
            "matchScore": 85,
            "sources": ["KfW Official Guide 2026"]
        }
    ],
    "sourcesReference": {
        "Source 1": "German Bathroom Renovation Guide 2026",
        "Source 2": "KfW Official Guide 2026"
    },
    "summary": "Your premium 8m² bathroom renovation in Munich is estimated at €38,500. This includes regional pricing adjustments and high-quality German fixtures. Consider KfW Programme 159 for the walk-in shower as it qualifies for accessibility financing.",
    "nextSteps": [
        "Get 3 quotes from certified Munich bathroom contractors",
        "Contact your Hausbank about KfW 159 application",
        "Schedule energy consultant if considering heating upgrades"
    ],
    "_ragEnabled": true,
    "_ragMetadata": {
        "documents_retrieved": 6,
        "sources_used": [
            "German Bathroom Renovation Guide 2026",
            "KfW Official Guide 2026",
            "BAFA Guidelines 2026",
            "Bavaria Regional Programs 2026"
        ],
        "rag_enabled": true,
        "backend": "ChromaDB + Gemini",
        "model": "gemini-2.0-flash-exp",
        "cached": false,
        "timestamp": "2026-01-14T19:45:32.123456"
    }
}
```

---

## 6. ChromaDB & Embeddings Explained

### 6.1 What are Embeddings?

Embeddings are numerical representations of text that capture semantic meaning. Similar texts have similar embeddings.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         EMBEDDING EXAMPLE                                   │
└─────────────────────────────────────────────────────────────────────────────┘

Text 1: "bathroom renovation cost Munich"
Embedding: [0.234, -0.567, 0.891, 0.123, -0.456, ...]

Text 2: "toilet and shower installation price Bavaria"
Embedding: [0.228, -0.554, 0.883, 0.118, -0.449, ...]
                 ↑         ↑        ↑
              Very similar values = semantically related!

Text 3: "kitchen cabinet installation"
Embedding: [-0.345, 0.678, -0.234, 0.567, 0.123, ...]
                 ↑         ↑        ↑
              Very different values = different topic
```

### 6.2 How ChromaDB Stores Documents

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    CHROMADB COLLECTION STRUCTURE                            │
│                    "german_financing_2026"                                  │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ Document 1                                                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│ ID: "doc_20260114_0"                                                        │
│                                                                             │
│ Content: "# Bathroom Renovation Costs - Germany 2026                        │
│           ## Average Costs by Size                                          │
│           - Small Bathroom (4-6 m²): €8,000 - €15,000                       │
│           - Medium Bathroom (6-10 m²): €15,000 - €28,000..."                │
│                                                                             │
│ Embedding: [0.0234, -0.0567, 0.0891, 0.0123, -0.0456, ...] (768 dims)       │
│                                                                             │
│ Metadata: {                                                                 │
│   "source": "German Bathroom Renovation Guide 2026",                        │
│   "type": "bathroom",                                                       │
│   "category": "costs",                                                      │
│   "chunk_index": 0,                                                         │
│   "chunk_count": 3                                                          │
│ }                                                                           │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ Document 2                                                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│ ID: "doc_20260114_1"                                                        │
│                                                                             │
│ Content: "### Premium Quality Materials (2026 Prices)                       │
│           - Tiles (Villeroy & Boch): €45-80/m²                              │
│           - Walk-in Shower (Grohe): €2,500 - €4,500..."                     │
│                                                                             │
│ Embedding: [0.0198, -0.0534, 0.0867, 0.0145, -0.0423, ...] (768 dims)       │
│                                                                             │
│ Metadata: {                                                                 │
│   "source": "German Bathroom Renovation Guide 2026",                        │
│   "type": "bathroom",                                                       │
│   "category": "costs",                                                      │
│   "chunk_index": 1,                                                         │
│   "chunk_count": 3                                                          │
│ }                                                                           │
└─────────────────────────────────────────────────────────────────────────────┘

... (more documents for KfW, BAFA, regional programs, etc.)
```

### 6.3 How Similarity Search Works

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      COSINE SIMILARITY CALCULATION                          │
└─────────────────────────────────────────────────────────────────────────────┘

Query: "bathroom tiles Munich premium"
Query Embedding: A = [0.0230, -0.0560, 0.0888, ...]

Document 1 Embedding: B = [0.0234, -0.0567, 0.0891, ...]
Document 2 Embedding: C = [0.0198, -0.0534, 0.0867, ...]
Document 3 Embedding: D = [-0.0345, 0.0678, -0.0234, ...]

                         A · B
Similarity(A, B) = ─────────────────  =  0.97  (97% similar!)
                    ||A|| × ||B||

                         A · C
Similarity(A, C) = ─────────────────  =  0.89  (89% similar)
                    ||A|| × ||C||

                         A · D
Similarity(A, D) = ─────────────────  =  0.23  (23% - not relevant)
                    ||A|| × ||D||


Result: Return documents sorted by similarity
1. Document 1 (97%)  ← Most relevant
2. Document 2 (89%)
3. Document 3 (23%)  ← Filtered out (below threshold)
```

---

## 7. Prompt Engineering

### 7.1 Augmented Prompt Structure

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    AUGMENTED PROMPT STRUCTURE                               │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ SECTION 1: ROLE DEFINITION                                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│ "You are an expert German home renovation cost estimator with access to     │
│  2026 market data."                                                         │
│                                                                             │
│ Purpose: Sets AI behavior and expertise level                               │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ SECTION 2: RETRIEVED KNOWLEDGE (RAG CONTEXT)                                │
├─────────────────────────────────────────────────────────────────────────────┤
│ [Source 1] (German Bathroom Renovation Guide 2026):                         │
│   - Actual 2026 prices                                                      │
│   - Regional factors                                                        │
│   - Quality tier pricing                                                    │
│                                                                             │
│ [Source 2] (KfW Official Guide 2026):                                       │
│   - Program details                                                         │
│   - Interest rates                                                          │
│   - Eligibility requirements                                                │
│                                                                             │
│ Purpose: Provides ACCURATE, UP-TO-DATE information for calculations         │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ SECTION 3: USER PROJECT DETAILS                                             │
├─────────────────────────────────────────────────────────────────────────────┤
│ - Renovation Type: bathroom                                                 │
│ - Size: 8 m²                                                                │
│ - Quality: premium                                                          │
│ - Location: Munich                                                          │
│ - Features: walk-in shower, freestanding bathtub                            │
│                                                                             │
│ Purpose: Specific user requirements for personalized calculation            │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ SECTION 4: INSTRUCTIONS                                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│ 1. Calculate costs using retrieved market data                              │
│ 2. Apply regional price factors                                             │
│ 3. Include 15-25% contingency                                               │
│ 4. Cite sources using [Source X] format                                     │
│ 5. Return valid JSON only                                                   │
│                                                                             │
│ Purpose: Controls AI output format and behavior                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ SECTION 5: OUTPUT FORMAT (JSON Schema)                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│ {                                                                           │
│   "costEstimate": {                                                         │
│     "totalEstimatedCost": <number>,                                         │
│     "breakdown": [...],                                                     │
│     "contingency": <number>,                                                │
│     "explanation": <string>                                                 │
│   },                                                                        │
│   "recommendations": [...],                                                 │
│   "sourcesReference": {...}                                                 │
│ }                                                                           │
│                                                                             │
│ Purpose: Ensures consistent, parseable response format                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 8. Error Handling & Fallbacks

### 8.1 Error Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ERROR HANDLING FLOW                                 │
└─────────────────────────────────────────────────────────────────────────────┘

                    ┌─────────────────┐
                    │  RAG Analysis   │
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
              ▼              ▼              ▼
        ┌──────────┐  ┌──────────┐  ┌──────────┐
        │ ChromaDB │  │ Embedding│  │  Gemini  │
        │  Error   │  │  Error   │  │  Error   │
        └────┬─────┘  └────┬─────┘  └────┬─────┘
             │             │             │
             └──────────┬──┴─────────────┘
                        │
                        ▼
              ┌─────────────────┐
              │ Fallback Mode   │
              │                 │
              │ - Generic costs │
              │ - Basic KfW info│
              │ - No RAG context│
              └────────┬────────┘
                       │
                       ▼
              ┌─────────────────┐
              │ Return Response │
              │ with fallback   │
              │ flag = true     │
              └─────────────────┘
```

### 8.2 Fallback Response Code

```python
# File: financing_rag_service.py
# Line: 898-973

def _generate_fallback_response(
    self,
    form_data: Dict[str, Any],
    error: str = None
) -> Dict[str, Any]:
    """Generate fallback response when RAG fails"""
    renovation_type = form_data.get('renovationType', 'general')

    return {
        'costEstimate': {
            'totalEstimatedCost': 35000,  # Generic estimate
            'breakdown': [
                {
                    'category': 'Materials and Fixtures',
                    'cost': 15000,
                    'description': 'Estimated materials cost (fallback estimate)'
                },
                {
                    'category': 'Labor and Installation',
                    'cost': 12000,
                    'description': 'Estimated labor cost (fallback estimate)'
                },
                {
                    'category': 'Planning and Permits',
                    'cost': 3000,
                    'description': 'Administrative costs'
                },
                {
                    'category': 'Contingency Reserve',
                    'cost': 5000,
                    'description': '15% buffer for unexpected costs'
                }
            ],
            'contingency': 5000,
            'explanation': 'This is a fallback estimate. For accurate pricing, '
                          'please ensure the knowledge base is properly initialized.'
        },
        'recommendations': [
            {
                'name': 'Standard Bank Renovation Loan',
                'type': 'loan',
                'priority': 1,
                'maxAmount': '€50,000',
                'interestRate': '3.5% - 6.5%',
                'eligibility': 'Good credit score, stable income',
                'pros': ['Flexible use', 'Quick approval'],
                'cons': ['Higher interest than subsidized programs'],
                'applicationSteps': [
                    'Check your SCHUFA score',
                    'Gather required documents',
                    'Contact your bank',
                    'Submit application'
                ],
                'applicationUrl': 'https://www.kfw.de/',
                'matchScore': 70,
                'sources': ['Fallback data']
            }
        ],
        'metadata': {
            'documents_retrieved': 0,
            'sources_used': [],
            'rag_enabled': False,
            'backend': 'Fallback',
            'fallback': True,
            'error': error,
            'timestamp': datetime.now().isoformat()
        }
    }
```

---

## Quick Reference Card

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    COST ESTIMATION - QUICK REFERENCE                        │
└─────────────────────────────────────────────────────────────────────────────┘

API ENDPOINT:
  POST /api/financing/cost-estimation/

KEY FILES:
  views.py                    → API endpoint
  financing_rag_service.py    → RAG logic
  prompt_builder.py           → Prompt construction

KEY METHODS:
  analyze_financing()         → Main RAG analysis
  _build_search_query()       → Create search query
  _embed_query()              → Generate embedding
  retrieve_relevant_docs()    → Search ChromaDB
  build_augmented_prompt()    → Create final prompt

CHROMADB:
  Location: data/financing_kb/chromadb/
  Collection: german_financing_2026
  Documents: 10+ chunks

MODELS USED:
  Embeddings: text-embedding-004
  LLM: gemini-2.0-flash-exp

RESPONSE FLAGS:
  _ragEnabled: true/false     → Was RAG used?
  _ragMetadata.fallback       → Is this fallback data?
  _ragMetadata.documents_retrieved → How many docs found?

DEBUG COMMANDS:
  python scripts/test_financing_rag.py      → Test RAG
  python scripts/ingest_renovation_knowledge.py → Reload KB
```

---

*Last Updated: January 2026*
*Document Version: 2.0*
