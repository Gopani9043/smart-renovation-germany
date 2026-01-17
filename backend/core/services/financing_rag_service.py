"""
RAG Service for Financing Module
Uses ChromaDB + Gemini Embeddings for German renovation financing knowledge

This service is specifically designed for the financing module and handles:
- Cost estimation for all renovation types
- German financing programs (KfW, BAFA, etc.)
- Regional price adjustments
- Quality tier pricing
"""

import os
import logging
import json
from typing import List, Dict, Any, Optional
from pathlib import Path
import hashlib
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# Don't import chromadb at module level to avoid Python 3.14 compatibility issues
# Import will happen lazily inside the class when needed
DEPENDENCIES_AVAILABLE = None  # Will be checked lazily


class Document:
    """Simple document class for RAG"""
    def __init__(self, page_content: str, metadata: Dict[str, Any] = None):
        self.page_content = page_content
        self.metadata = metadata or {}


class SimpleTextSplitter:
    """Text splitter for chunking documents with intelligent overlap"""
    def __init__(self, chunk_size: int = 1500, chunk_overlap: int = 300):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split_text(self, text: str) -> List[str]:
        """Split text into overlapping chunks"""
        chunks = []
        start = 0
        text_len = len(text)

        while start < text_len:
            end = start + self.chunk_size

            # Try to break at sentence boundary
            if end < text_len:
                # Look for sentence ending within last 200 chars
                sentence_end = text.rfind('.', end - 200, end)
                if sentence_end > start:
                    end = sentence_end + 1

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            start = end - self.chunk_overlap if end < text_len else end

        return chunks

    def split_documents(self, documents: List[Document]) -> List[Document]:
        """Split documents into chunks while preserving metadata"""
        chunked_docs = []

        for doc in documents:
            chunks = self.split_text(doc.page_content)
            for i, chunk in enumerate(chunks):
                chunked_doc = Document(
                    page_content=chunk,
                    metadata={
                        **doc.metadata,
                        'chunk_index': i,
                        'chunk_count': len(chunks)
                    }
                )
                chunked_docs.append(chunked_doc)

        return chunked_docs


class FinancingRAGService:
    """
    Production-ready RAG system for German renovation financing

    Features:
    - ChromaDB for vector storage
    - Gemini embeddings (text-embedding-004)
    - Response caching for performance
    - Support for all 11 renovation types
    - Regional price adjustments
    - Quality tier pricing
    """

    def __init__(self, api_key: Optional[str] = None):
        """Initialize RAG service"""
        # Lazy import to avoid Python 3.14 compatibility issues at module load time
        self._chromadb = None
        self._genai = None
        self._dependencies_checked = False

        self.api_key = api_key or os.getenv('GEMINI_API_KEY')

        if not self.api_key:
            raise ValueError("GEMINI_API_KEY not found in environment variables")

        # ChromaDB setup (will be initialized lazily)
        self.persist_directory = Path(__file__).parent.parent.parent / "data" / "financing_kb" / "chromadb"
        self.collection_name = "german_financing_2026"
        self.chroma_client = None
        self.collection = None
        self.gemini_model = None

        # Response cache (in-memory with TTL)
        self._cache = {}
        self._cache_ttl = timedelta(hours=24)

        logger.info("[Financing RAG] Service initialized (lazy loading enabled)")

    def _ensure_dependencies(self):
        """Lazy load dependencies when first needed"""
        if self._dependencies_checked:
            return

        self._dependencies_checked = True

        try:
            import google.generativeai as genai

            self._genai = genai

            # Configure Gemini
            genai.configure(api_key=self.api_key)
            self.gemini_model = genai.GenerativeModel('gemini-2.0-flash-exp')

            # Try to initialize ChromaDB
            try:
                import chromadb
                self._chromadb = chromadb

                # Check if we have the full chromadb package or just chromadb-client
                # chromadb-client only supports HTTP client mode
                has_persistent_client = hasattr(chromadb, 'PersistentClient')

                if has_persistent_client:
                    # Full chromadb package - use PersistentClient
                    from chromadb.config import Settings
                    self._Settings = Settings

                    # ChromaDB setup
                    self.persist_directory.mkdir(parents=True, exist_ok=True)

                    self.chroma_client = chromadb.PersistentClient(
                        path=str(self.persist_directory),
                        settings=Settings(
                            anonymized_telemetry=False,
                            allow_reset=True
                        )
                    )

                    # Initialize collection
                    try:
                        self.collection = self.chroma_client.get_collection(name=self.collection_name)
                        doc_count = self.collection.count()
                        logger.info(f"[Financing RAG] Loaded collection with {doc_count} document chunks")
                    except Exception:
                        self.collection = None
                        logger.warning("[Financing RAG] Collection not found. Run ingestion script first.")

                    logger.info("[Financing RAG] Full ChromaDB initialized with PersistentClient")
                else:
                    # chromadb-client package - HTTP only, cannot use local persistence
                    logger.warning(
                        "[Financing RAG] chromadb-client (HTTP-only) detected. "
                        "Local persistence not available. Install full 'chromadb' package: "
                        "pip uninstall chromadb-client && pip install chromadb"
                    )
                    self.chroma_client = None
                    self.collection = None

            except ImportError as e:
                logger.warning(f"[Financing RAG] ChromaDB not available: {e}. RAG will use fallback mode.")
                self._chromadb = None
                self.chroma_client = None
                self.collection = None

            logger.info("[Financing RAG] Dependencies loaded (ChromaDB: %s)",
                       "available" if self.chroma_client else "fallback mode")

        except ImportError as e:
            logger.error(f"[Financing RAG] Core dependencies not available: {e}")
            raise ImportError(
                "Google Generative AI not available. "
                "Please install: pip install google-generativeai. "
                "Original error: " + str(e)
            )

    def _generate_cache_key(self, form_data: Dict[str, Any]) -> str:
        """Generate cache key from form data"""
        # Create deterministic hash from relevant form fields
        relevant_fields = {
            'renovationType': form_data.get('renovationType'),
            'propertySize': form_data.get('propertySize'),
            'qualityPreference': form_data.get('qualityPreference'),
            # Add other relevant fields
        }
        data_str = json.dumps(relevant_fields, sort_keys=True)
        return hashlib.md5(data_str.encode()).hexdigest()

    def _get_cached_response(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Get cached response if still valid"""
        if cache_key in self._cache:
            cached_data, timestamp = self._cache[cache_key]
            if datetime.now() - timestamp < self._cache_ttl:
                logger.info(f"[Financing RAG] Cache hit for key: {cache_key[:8]}...")
                return cached_data
            else:
                # Expired
                del self._cache[cache_key]
        return None

    def _cache_response(self, cache_key: str, response: Dict[str, Any]):
        """Cache response with timestamp"""
        self._cache[cache_key] = (response, datetime.now())
        logger.info(f"[Financing RAG] Cached response for key: {cache_key[:8]}...")

    def _embed_text(self, text: str) -> List[float]:
        """Generate embedding for text using Gemini"""
        self._ensure_dependencies()
        try:
            result = self._genai.embed_content(
                model="models/text-embedding-004",
                content=text,
                task_type="retrieval_document"
            )
            return result['embedding']
        except Exception as e:
            logger.error(f"[Financing RAG] Error generating embedding: {e}")
            raise

    def _embed_query(self, query: str) -> List[float]:
        """Generate embedding for search query"""
        self._ensure_dependencies()
        try:
            result = self._genai.embed_content(
                model="models/text-embedding-004",
                content=query,
                task_type="retrieval_query"
            )
            return result['embedding']
        except Exception as e:
            logger.error(f"[Financing RAG] Error generating query embedding: {e}")
            raise

    def add_documents(
        self,
        documents: List[Document],
        chunk_size: int = 1500,
        chunk_overlap: int = 300
    ) -> int:
        """Add documents to ChromaDB collection"""
        self._ensure_dependencies()

        try:
            # Split documents into chunks
            splitter = SimpleTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
            chunks = splitter.split_documents(documents)

            # Prepare data for ChromaDB
            ids = []
            texts = []
            embeddings = []
            metadatas = []

            logger.info(f"[Financing RAG] Generating embeddings for {len(chunks)} chunks...")
            for i, doc in enumerate(chunks):
                doc_id = f"doc_{datetime.now().strftime('%Y%m%d')}_{i}"
                ids.append(doc_id)
                texts.append(doc.page_content)
                embeddings.append(self._embed_text(doc.page_content))
                metadatas.append(doc.metadata)

                if (i + 1) % 10 == 0:
                    logger.info(f"[Financing RAG] Processed {i + 1}/{len(chunks)} chunks")

            # Create or get collection
            if self.collection is None:
                self.collection = self.chroma_client.create_collection(
                    name=self.collection_name,
                    metadata={"description": "German renovation financing knowledge base 2026"}
                )

            # Add to ChromaDB
            self.collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas
            )

            logger.info(f"[Financing RAG] Successfully added {len(chunks)} document chunks")
            return len(chunks)

        except Exception as e:
            logger.error(f"[Financing RAG] Error adding documents: {e}")
            raise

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

            # Generate query embedding
            query_embedding = self._embed_query(query)

            # Search with optional metadata filter
            where_filter = filter_metadata if filter_metadata else None

            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=k,
                where=where_filter
            )

            # Convert to Document objects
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

    def _build_search_query(self, form_data: Dict[str, Any]) -> str:
        """Build intelligent search query based on form data"""
        parts = []

        # Renovation type is most important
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

        # Add location for regional pricing
        location = form_data.get('location', '')
        if location:
            parts.append(f"regional prices {location}")

        # Add quality keywords
        quality = form_data.get('qualityPreference', 'standard')
        parts.append(f"{quality} quality materials")

        # Add cost estimation keywords
        parts.append("2026 German market prices cost estimation materials labor")

        # Add financing keywords
        parts.append("KfW BAFA financing programs grants subsidies loans")

        return " ".join(parts)

    def build_augmented_prompt(
        self,
        query: str,
        form_data: Dict[str, Any],
        retrieved_docs: List[Document]
    ) -> str:
        """Build comprehensive augmented prompt with retrieved context"""
        # Build context from retrieved documents
        context_parts = []
        for i, doc in enumerate(retrieved_docs, 1):
            source = doc.metadata.get('source', 'Unknown')
            context_parts.append(
                f"[Source {i}] ({source}):\n{doc.page_content}\n"
            )

        context = "\n".join(context_parts)

        # Extract relevant form data
        renovation_type = form_data.get('renovationType', 'Not specified')

        prompt = f"""You are an expert German home renovation cost estimator and financing advisor with access to 2026 market data.

RETRIEVED KNOWLEDGE BASE (use this for accurate calculations):
{context}

USER PROJECT DETAILS:
- Renovation Type: {renovation_type}
{self._format_form_data(form_data)}

CRITICAL INSTRUCTIONS:

1. COST ESTIMATION:
   - Calculate realistic costs based on retrieved market data
   - Apply regional price factors if location is provided
   - Consider property size, quality level, and renovation scope
   - Provide itemized breakdown with calculation logic
   - Include 15-25% contingency based on project complexity

2. FINANCING RECOMMENDATIONS:
   - Recommend 3-5 most relevant programs from KfW, BAFA, banks
   - Calculate match scores based on project and user profile
   - Provide detailed application steps
   - Use ONLY official URLs from retrieved documents
   - Explain eligibility requirements clearly

3. SOURCE CITATIONS:
   - Always cite sources using [Source X] format
   - Reference specific data used in calculations
   - Create sourcesReference section

RESPOND IN EXACT JSON FORMAT:
{{
  "costEstimate": {{
    "totalEstimatedCost": <calculated_number>,
    "breakdown": [
      {{
        "category": "Category name",
        "cost": <calculated_number>,
        "description": "Detailed calculation with sources [Source X]"
      }}
    ],
    "contingency": <calculated_number>,
    "explanation": "Detailed cost methodology explanation"
  }},
  "recommendations": [
    {{
      "name": "Program name",
      "type": "loan|grant|subsidy",
      "priority": 1,
      "maxAmount": "€XX,XXX",
      "interestRate": "X.X%",
      "eligibility": "Detailed requirements",
      "pros": ["advantage 1", "advantage 2"],
      "cons": ["consideration 1"],
      "applicationSteps": ["Step 1", "Step 2"],
      "applicationUrl": "https://official-url.de",
      "matchScore": 85,
      "sources": ["Source 1", "Source 2"]
    }}
  ],
  "sourcesReference": {{
    "Source 1": "Description",
    "Source 2": "Description"
  }},
  "summary": "Personalized recommendation",
  "nextSteps": ["Actionable step 1", "Actionable step 2"]
}}

IMPORTANT: Return ONLY valid JSON, no markdown, no explanations."""

        return prompt

    def _format_form_data(self, form_data: Dict[str, Any]) -> str:
        """Format form data for prompt"""
        lines = []

        # Add all relevant fields
        field_labels = {
            'qualityPreference': 'Quality Preference',
            'bathroomRenovationAreas': 'Renovation Areas',
            'renovationGoal': 'Renovation Goals',
            'bathroomSize': 'Bathroom Size (m²)',
            'propertyAge': 'Property Age',
            'location': 'Location',
            # Add more fields as needed
        }

        for field, label in field_labels.items():
            value = form_data.get(field)
            if value:
                if isinstance(value, list):
                    lines.append(f"- {label}: {', '.join(str(v) for v in value)}")
                else:
                    lines.append(f"- {label}: {value}")

        return "\n".join(lines) if lines else "- No additional details provided"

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
        # Ensure dependencies are loaded
        self._ensure_dependencies()

        try:
            # Check cache first
            if use_cache:
                cache_key = self._generate_cache_key(form_data)
                cached = self._get_cached_response(cache_key)
                if cached:
                    cached['metadata']['cached'] = True
                    return cached

            # Build search query
            query = self._build_search_query(form_data)
            logger.info(f"[Financing RAG] Search query: {query[:100]}...")

            # Retrieve relevant documents
            relevant_docs = self.retrieve_relevant_docs(query=query, k=6)

            if not relevant_docs:
                logger.warning("[Financing RAG] No relevant documents found, using fallback")
                return self._generate_fallback_response(form_data)

            # Build augmented prompt
            prompt = self.build_augmented_prompt(query, form_data, relevant_docs)

            # Generate response using Gemini
            logger.info("[Financing RAG] Generating AI response...")
            response = self.gemini_model.generate_content(prompt)

            # Parse JSON response
            result = json.loads(self._clean_json_response(response.text))

            # Add metadata
            result['metadata'] = {
                'documents_retrieved': len(relevant_docs),
                'sources_used': list(set(doc.metadata.get('source', 'Unknown') for doc in relevant_docs)),
                'rag_enabled': True,
                'backend': 'ChromaDB + Gemini',
                'model': 'gemini-2.0-flash-exp',
                'cached': False,
                'timestamp': datetime.now().isoformat()
            }

            # Add debug information if requested
            if debug_mode:
                result['debug'] = {
                    'form_data': form_data,
                    'search_query': query,
                    'retrieved_documents': [
                        {
                            'content_preview': doc.page_content[:200] + '...',
                            'source': doc.metadata.get('source', 'Unknown'),
                            'chunk_index': doc.metadata.get('chunk_index', 0)
                        }
                        for doc in relevant_docs
                    ],
                    'prompt_length': len(prompt),
                    'raw_response_preview': response.text[:500] + '...'
                }

            # Cache the result
            if use_cache:
                self._cache_response(cache_key, result)

            logger.info("[Financing RAG] Analysis completed successfully")
            return result

        except json.JSONDecodeError as e:
            logger.error(f"[Financing RAG] JSON parsing error: {e}")
            return self._generate_fallback_response(form_data, error="JSON parsing failed")
        except Exception as e:
            logger.error(f"[Financing RAG] Error in analysis: {e}", exc_info=True)
            return self._generate_fallback_response(form_data, error=str(e))

    def analyze_financing_options_only(
        self,
        form_data: Dict[str, Any],
        cost_estimate: Dict[str, Any],
        original_prompt: str,
        use_cache: bool = False,
        debug_mode: bool = False
    ) -> Dict[str, Any]:
        """
        Generate financing options based on existing cost estimate (RAG-enhanced)

        This method is specifically for the financing options endpoint, which is called
        AFTER cost estimation has already been completed.

        Args:
            form_data: User's renovation form data
            cost_estimate: Previously generated cost estimate
            original_prompt: Original prompt used for cost estimation
            use_cache: Whether to use response caching
            debug_mode: Whether to include debug information

        Returns:
            Dict containing financing recommendations and metadata
        """
        # Ensure dependencies are loaded
        self._ensure_dependencies()

        try:
            # Build search query focused on financing programs
            query = self._build_financing_search_query(form_data, cost_estimate)
            logger.info(f"[Financing Options RAG] Search query: {query[:100]}...")

            # Retrieve relevant financing documents
            relevant_docs = self.retrieve_relevant_docs(query=query, k=8)

            if not relevant_docs:
                logger.warning("[Financing Options RAG] No relevant documents found, using fallback")
                return self._generate_financing_options_fallback(form_data, cost_estimate)

            # Build financing-focused prompt
            prompt = self._build_financing_options_prompt(
                form_data, cost_estimate, relevant_docs
            )

            # Generate response using Gemini
            logger.info("[Financing Options RAG] Generating AI response...")
            response = self.gemini_model.generate_content(prompt)

            # Parse JSON response
            result = json.loads(self._clean_json_response(response.text))

            # Add metadata
            result['metadata'] = {
                'documents_retrieved': len(relevant_docs),
                'sources_used': list(set(doc.metadata.get('source', 'Unknown') for doc in relevant_docs)),
                'rag_enabled': True,
                'backend': 'ChromaDB + Gemini',
                'model': 'gemini-2.5-flash',
                'cached': False,
                'timestamp': datetime.now().isoformat()
            }

            # Add debug information if requested
            if debug_mode:
                result['debug'] = {
                    'form_data': form_data,
                    'search_query': query,
                    'retrieved_documents': [
                        {
                            'content_preview': doc.page_content[:200] + '...',
                            'source': doc.metadata.get('source', 'Unknown'),
                            'chunk_index': doc.metadata.get('chunk_index', 0)
                        }
                        for doc in relevant_docs
                    ],
                    'prompt_length': len(prompt)
                }

            logger.info("[Financing Options RAG] Financing options generated successfully")
            return result

        except json.JSONDecodeError as e:
            logger.error(f"[Financing Options RAG] JSON parsing error: {e}")
            return self._generate_financing_options_fallback(form_data, cost_estimate, error="JSON parsing failed")
        except Exception as e:
            logger.error(f"[Financing Options RAG] Error in analysis: {e}", exc_info=True)
            return self._generate_financing_options_fallback(form_data, cost_estimate, error=str(e))

    def _build_financing_search_query(self, form_data: Dict[str, Any], cost_estimate: Dict[str, Any]) -> str:
        """Build search query specifically for financing programs"""
        parts = []

        # Add renovation type
        reno_type = form_data.get('renovationType', '')
        if reno_type:
            parts.append(reno_type + " renovation financing")

        # Add cost range
        total_cost = cost_estimate.get('totalEstimatedCost', 0)
        if total_cost > 0:
            if total_cost < 25000:
                parts.append("small renovation financing microloans")
            elif total_cost < 75000:
                parts.append("medium renovation financing bank loans KfW")
            else:
                parts.append("large renovation financing KfW BAFA subsidies")

        # Add location for state-specific programs
        location = form_data.get('propertyLocation', '')
        if location:
            parts.append(f"{location} state programs regional financing")

        # Add energy efficiency keywords
        if 'energy' in str(form_data).lower() or 'insulation' in str(form_data).lower():
            parts.append("energy efficiency KfW 261 KfW 262 BAFA BEG subsidies grants")

        # Add general financing keywords
        parts.append("KfW programs BAFA grants bank loans subsidies interest rates 2026")

        return " ".join(parts)

    def _build_financing_options_prompt(
        self,
        form_data: Dict[str, Any],
        cost_estimate: Dict[str, Any],
        retrieved_docs: List[Document]
    ) -> str:
        """Build prompt specifically for financing options generation"""
        # Build context from retrieved documents
        context_parts = []
        for i, doc in enumerate(retrieved_docs, 1):
            source = doc.metadata.get('source', 'Unknown')
            context_parts.append(
                f"[Source {i}] ({source}):\n{doc.page_content}\n"
            )

        context = "\n".join(context_parts)

        # Extract data
        renovation_type = form_data.get('renovationType', 'general')
        total_cost = cost_estimate.get('totalEstimatedCost', 0)
        location = form_data.get('propertyLocation', 'Germany')

        prompt = f"""You are a German home renovation financing expert with access to 2026 financing programs database.

RETRIEVED FINANCING PROGRAMS DATABASE:
{context}

PROJECT COST ESTIMATE:
- Total Estimated Cost: €{total_cost:,}
- Renovation Type: {renovation_type}
- Location: {location}

USER PROFILE:
{self._format_form_data(form_data)}

CRITICAL INSTRUCTIONS:

1. FINANCING RECOMMENDATIONS (3-5 programs):
   - Analyze ALL retrieved programs and select the BEST matches
   - KfW programs (261, 262, 159, etc.)
   - BAFA grants and subsidies
   - State-specific programs based on location
   - Standard bank loans as fallback

2. FOR EACH RECOMMENDATION:
   - Calculate match score (0-100) based on:
     * Project type relevance
     * Cost range compatibility
     * User eligibility likelihood
     * Benefit amount potential
   - Provide accurate max amounts from retrieved data
   - List specific eligibility requirements
   - Include 3-5 concrete pros and 2-3 cons
   - Provide step-by-step application process
   - **USE ONLY OFFICIAL URLs from retrieved documents**

3. SOURCE CITATIONS:
   - Always cite sources [Source X]
   - Create sourcesReference section

4. PRIORITIZATION:
   - Highest priority: Grants and subsidies (free money)
   - Medium priority: Low-interest loans (KfW)
   - Lower priority: Standard bank loans
   - Sort by match score within each category

RESPOND IN EXACT JSON FORMAT:
{{
  "recommendations": [
    {{
      "name": "Program name",
      "type": "loan|grant|subsidy",
      "provider": "KfW|BAFA|Bank Name",
      "priority": 1,
      "maxAmount": "€XX,XXX",
      "estimatedAmount": "€XX,XXX (for this project)",
      "interestRate": "X.X%" (or "N/A" for grants),
      "term": "X years" (or "N/A" for grants),
      "eligibility": "Detailed requirements from [Source X]",
      "pros": ["specific advantage 1", "specific advantage 2", "..."],
      "cons": ["specific limitation 1", "specific limitation 2"],
      "applicationSteps": ["Detailed step 1", "Detailed step 2", "..."],
      "applicationUrl": "https://official-url.de",
      "matchScore": 85,
      "recommendationReason": "Why this program is recommended for this user",
      "sources": ["Source 1", "Source 2"]
    }}
  ],
  "sourcesReference": {{
    "Source 1": "Description",
    "Source 2": "Description"
  }},
  "summary": "Personalized financing strategy summary",
  "nextSteps": ["Actionable step 1", "Actionable step 2", "..."]
}}

IMPORTANT: Return ONLY valid JSON, no markdown, no explanations."""

        return prompt

    def _generate_financing_options_fallback(
        self,
        form_data: Dict[str, Any],
        cost_estimate: Dict[str, Any],
        error: str = None
    ) -> Dict[str, Any]:
        """Generate fallback financing options when RAG fails"""
        total_cost = cost_estimate.get('totalEstimatedCost', 35000)

        return {
            'recommendations': [
                {
                    'name': 'KfW 261 - Wohngebäude Kredit',
                    'type': 'loan',
                    'provider': 'KfW',
                    'priority': 1,
                    'maxAmount': '€150,000',
                    'estimatedAmount': f'€{min(total_cost, 150000):,}',
                    'interestRate': '0.01% - 2.5%',
                    'term': '10-30 years',
                    'eligibility': 'Energy-efficient renovation projects',
                    'pros': ['Very low interest rates', 'Long repayment terms', 'Can be combined with grants'],
                    'cons': ['Requires energy efficiency certificate', 'Complex application process'],
                    'applicationSteps': [
                        'Contact your house bank (Hausbank)',
                        'Hire energy consultant',
                        'Submit application before starting work',
                        'Implement energy-efficient measures'
                    ],
                    'applicationUrl': 'https://www.kfw.de/inlandsfoerderung/Privatpersonen/',
                    'matchScore': 75,
                    'recommendationReason': 'Fallback recommendation - Best for energy-efficient projects',
                    'sources': ['Fallback data']
                },
                {
                    'name': 'Standard Bank Loan',
                    'type': 'loan',
                    'provider': 'Commercial Banks',
                    'priority': 2,
                    'maxAmount': '€100,000',
                    'estimatedAmount': f'€{min(total_cost, 100000):,}',
                    'interestRate': '4% - 8%',
                    'term': '5-15 years',
                    'eligibility': 'Good credit score (SCHUFA)',
                    'pros': ['Quick approval', 'Flexible use', 'No specific requirements'],
                    'cons': ['Higher interest rates', 'Shorter terms'],
                    'applicationSteps': [
                        'Check your SCHUFA score',
                        'Compare offers from multiple banks',
                        'Submit application with income proof',
                        'Sign loan agreement'
                    ],
                    'applicationUrl': 'https://www.kfw.de/',
                    'matchScore': 50,
                    'recommendationReason': 'Fallback option for general renovations',
                    'sources': ['Fallback data']
                }
            ],
            'sourcesReference': {
                'Fallback data': 'Generic financing options (RAG system unavailable)'
            },
            'summary': f'Based on your €{total_cost:,} renovation project, we recommend starting with KfW programs if your project includes energy efficiency improvements, otherwise consider standard bank loans.',
            'nextSteps': [
                'Review the recommended financing options',
                'Check your SCHUFA credit score',
                'Contact your house bank for KfW programs',
                'Gather required documents (income proof, property documents)'
            ],
            'metadata': {
                'documents_retrieved': 0,
                'sources_used': [],
                'rag_enabled': False,
                'backend': 'Fallback',
                'error': error,
                'fallback': True
            }
        }

    def _clean_json_response(self, response: str) -> str:
        """Clean AI response to extract JSON"""
        # Remove markdown code blocks
        response = response.replace('```json', '').replace('```', '')

        # Find JSON object boundaries
        start = response.find('{')
        end = response.rfind('}') + 1

        if start != -1 and end > start:
            return response[start:end]

        return response

    def _generate_fallback_response(
        self,
        form_data: Dict[str, Any],
        error: str = None
    ) -> Dict[str, Any]:
        """Generate fallback response when RAG fails"""
        renovation_type = form_data.get('renovationType', 'general')

        return {
            'costEstimate': {
                'totalEstimatedCost': 35000,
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
                'explanation': 'This is a fallback estimate. For accurate pricing, please ensure the knowledge base is properly initialized.'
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
                    'applicationUrl': 'https://www.kfw.de/inlandsfoerderung/Privatpersonen/',
                    'matchScore': 70,
                    'sources': ['Fallback data']
                }
            ],
            'sourcesReference': {
                'Fallback': 'Knowledge base not available or retrieval failed'
            },
            'summary': 'Fallback recommendation. The RAG system encountered an issue. Please contact support for accurate cost estimates.',
            'nextSteps': [
                'Contact a local renovation advisor for accurate estimates',
                'Get quotes from 3-5 contractors',
                'Check your eligibility for KfW/BAFA programs online'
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

    def clear_cache(self):
        """Clear the response cache"""
        count = len(self._cache)
        self._cache.clear()
        logger.info(f"[Financing RAG] Cleared {count} cached responses")


# Singleton instance
_financing_rag_instance = None

def get_financing_rag_service(api_key: Optional[str] = None) -> FinancingRAGService:
    """Get or create Financing RAG service singleton"""
    global _financing_rag_instance

    if _financing_rag_instance is None:
        _financing_rag_instance = FinancingRAGService(api_key=api_key)

    return _financing_rag_instance
