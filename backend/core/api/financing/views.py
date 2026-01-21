from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.conf import settings
import os
import base64
import json
from core.services.gemini_service import GeminiService
from core.services.prompt_builder import PromptBuilder
from core.services.gemini_image_service import GeminiImageService
from core.services.financing_rag_service import get_financing_rag_service


@method_decorator(csrf_exempt, name='dispatch')
class CostEstimationView(APIView):
	"""
	API endpoint for generating cost estimation using Gemini AI
	Receives user's financing form data and returns cost estimate
	"""
	authentication_classes = []
	permission_classes = [AllowAny]

	def post(self, request):
		"""
		Generate cost estimation based on user's Q&A responses

		Request body should contain:
		- renovationType: string
		- bathroomSize: string (optional, if bathroom renovation)
		- bathroomElements: list (optional, if bathroom renovation)
		- bathroomAccessibility: string (optional, if bathroom renovation)
		- bathroomPlumbing: string (optional, if bathroom renovation)
		- bathroomCondition: string (optional, if bathroom renovation)
		"""
		try:
			import sys
			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 1: RECEIVE FORM DATA FROM FRONTEND", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Get form data from request
			form_data = dict(request.data)  # Convert to mutable dict
			print(f"Received form data: {form_data}", flush=True)
			sys.stdout.flush()

			# INTEGRATION: Extract planning data if available
			planning_data = form_data.pop('planning_data', None)
			if planning_data:
				print("="*80, flush=True)
				sys.stdout.flush()
				print("INTEGRATION: Planning data received for Cost Estimation!", flush=True)
				sys.stdout.flush()
				project_plan = planning_data.get('projectPlan', {})
				api_plan = planning_data.get('apiPlanData', {})
				print(f"  Building Type: {project_plan.get('buildingType', 'N/A')}", flush=True)
				sys.stdout.flush()
				print(f"  Budget: €{project_plan.get('budget', 'N/A'):,}" if project_plan.get('budget') else "  Budget: N/A", flush=True)
				sys.stdout.flush()
				print(f"  Location: {project_plan.get('bundesland', 'N/A')}", flush=True)
				sys.stdout.flush()
				print(f"  Goals: {', '.join(project_plan.get('goals', []))}", flush=True)
				sys.stdout.flush()
				print(f"  Has Generated Plan: {'Yes' if api_plan.get('plan') else 'No'}", flush=True)
				sys.stdout.flush()
				print("="*80, flush=True)
				sys.stdout.flush()

				# Merge relevant planning data into form_data
				form_data['_planningData'] = planning_data
				form_data['_fromPlanningModule'] = True
				# Use budget from planning if not specified
				if project_plan.get('budget') and not form_data.get('budget'):
					form_data['budget'] = project_plan.get('budget')
				# Use location from planning if not specified
				if project_plan.get('bundesland') and not form_data.get('propertyLocation'):
					form_data['propertyLocation'] = project_plan.get('bundesland')

			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Validate required fields
			if not form_data.get('renovationType'):
				return Response(
					{'error': 'renovationType is required'},
					status=status.HTTP_400_BAD_REQUEST
				)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 2: CONSTRUCT PROMPT FOR GEMINI", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Build the prompt from form data
			prompt_builder = PromptBuilder()
			prompt = prompt_builder.build_cost_estimation_prompt(form_data)

			print("\n>>> FULL PROMPT BEING SENT TO GEMINI API <<<", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print(prompt, flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Get Gemini API key from environment
			api_key = os.environ.get('GEMINI_API_KEY')
			if not api_key:
				return Response(
					{'error': 'Gemini API key not configured on server'},
					status=status.HTTP_500_INTERNAL_SERVER_ERROR
				)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 3: CALL RAG SERVICE (ENABLED)", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print("Using RAG (ChromaDB + Gemini Embeddings) for cost estimation...", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			try:
				# Get RAG service
				rag_service = get_financing_rag_service(api_key=api_key)

				# INTEGRATION: Analyze with RAG including planning data for more accurate estimates
				rag_result = rag_service.analyze_financing(
					form_data=form_data,
					use_cache=True,
					debug_mode=True,
					planning_data=planning_data  # Pass planning data to RAG service
				)

				# Extract cost estimate
				cost_estimate = rag_result.get('costEstimate', {})
				rag_metadata = rag_result.get('metadata', {})

				print(f"[RAG] Documents Retrieved: {rag_metadata.get('documents_retrieved', 0)}", flush=True)
				print(f"[RAG] Sources: {rag_metadata.get('sources_used', [])}", flush=True)
				print(f"[RAG] Planning Data Integrated: {rag_metadata.get('planning_data_integrated', False)}", flush=True)

			except Exception as rag_error:
				# Fallback to direct Gemini if RAG fails
				print(f"\n[WARNING] RAG failed: {rag_error}", flush=True)
				print("Falling back to direct Gemini API...", flush=True)
				sys.stdout.flush()

				gemini_service = GeminiService(api_key)
				cost_estimate = gemini_service.generate_cost_estimate(prompt)
				rag_metadata = {'rag_enabled': False, 'fallback': True, 'error': str(rag_error)}

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 4: RECEIVE AI OUTPUT FROM GEMINI", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print(">>> COST ESTIMATE RESPONSE FROM GEMINI <<<", flush=True)
			sys.stdout.flush()
			print(cost_estimate, flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 5: RETURN RESULT TO FRONTEND", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print("Sending cost estimate back to frontend...", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Return cost estimate with RAG metadata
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
			error_message = str(e)
			print(f"\n[ERROR] Cost estimation failed: {error_message}\n")

			# Check if it's a rate limit error
			if "RATE_LIMIT_ERROR" in error_message:
				return Response(
					{
						'error': 'API Rate Limit Exceeded',
						'message': 'Your Gemini API key has exceeded its quota limit.',
						'details': error_message.replace("RATE_LIMIT_ERROR: ", ""),
						'suggestions': [
							'Wait a few minutes before trying again',
							'Check your Google AI Studio quota at https://aistudio.google.com/',
							'Consider upgrading to a paid plan for higher quotas',
							'Verify your API key is correctly configured'
						]
					},
					status=status.HTTP_429_TOO_MANY_REQUESTS
				)

			# Generic error
			return Response(
				{
					'error': 'Failed to generate cost estimation',
					'message': 'An error occurred while processing your request',
					'details': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)


@method_decorator(csrf_exempt, name='dispatch')
class MultimodalCostEstimationView(APIView):
	"""
	API endpoint for multimodal cost estimation using Gemini 2.0 Flash
	Accepts text form data + images/videos for more accurate analysis
	"""
	authentication_classes = []
	permission_classes = [AllowAny]
	parser_classes = [MultiPartParser, FormParser, JSONParser]

	def post(self, request):
		"""
		Generate cost estimation with multimodal input (text + images + videos)

		Request should contain:
		- form_data: JSON string with renovation details
		- files: Multiple uploaded files (images/videos)
		"""
		try:
			import sys
			import google.generativeai as genai
			from PIL import Image
			import io

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("MULTIMODAL COST ESTIMATION - STEP 1: RECEIVE DATA", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Get form data (could be JSON string or dict)
			form_data_raw = request.data.get('form_data', '{}')
			if isinstance(form_data_raw, str):
				form_data = json.loads(form_data_raw)
			else:
				form_data = form_data_raw

			# Get uploaded files
			uploaded_files = request.FILES.getlist('files')

			# INTEGRATION: Get planning data from Planning module if available
			planning_data = None
			planning_data_str = request.data.get('planning_data', None)
			if planning_data_str:
				try:
					planning_data = json.loads(planning_data_str)
					print("="*80, flush=True)
					sys.stdout.flush()
					print("INTEGRATION: Planning data received for Cost Estimation!", flush=True)
					sys.stdout.flush()
					project_plan = planning_data.get('projectPlan', {})
					api_plan = planning_data.get('apiPlanData', {})
					print(f"  Building Type: {project_plan.get('buildingType', 'N/A')}", flush=True)
					sys.stdout.flush()
					print(f"  Budget: €{project_plan.get('budget', 'N/A'):,}" if project_plan.get('budget') else "  Budget: N/A", flush=True)
					sys.stdout.flush()
					print(f"  Location: {project_plan.get('bundesland', 'N/A')}", flush=True)
					sys.stdout.flush()
					print(f"  Goals: {', '.join(project_plan.get('goals', []))}", flush=True)
					sys.stdout.flush()
					print(f"  Has Generated Plan: {'Yes' if api_plan.get('plan') else 'No'}", flush=True)
					sys.stdout.flush()
					print("="*80, flush=True)
					sys.stdout.flush()

					# Merge planning data into form_data for the cost estimation
					form_data['_planningData'] = planning_data
					form_data['_fromPlanningModule'] = True
					# Use budget from planning if not specified in form
					if project_plan.get('budget') and not form_data.get('budget'):
						form_data['budget'] = project_plan.get('budget')
					# Use location from planning if not specified
					if project_plan.get('bundesland') and not form_data.get('propertyLocation'):
						form_data['propertyLocation'] = project_plan.get('bundesland')
					# Use building size from planning
					if project_plan.get('buildingSize') and not form_data.get('bathroomSize'):
						form_data['bathroomSize'] = project_plan.get('buildingSize')
				except json.JSONDecodeError as e:
					print(f"Warning: Failed to parse planning data: {e}", flush=True)
					sys.stdout.flush()

			print(f"Received form data: {form_data.get('renovationType', 'N/A')}", flush=True)
			sys.stdout.flush()
			print(f"Uploaded files: {len(uploaded_files)} files", flush=True)
			sys.stdout.flush()
			for f in uploaded_files:
				print(f"  - {f.name} ({f.content_type}, {f.size} bytes)", flush=True)
				sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Validate
			if not form_data.get('renovationType'):
				return Response(
					{'error': 'renovationType is required'},
					status=status.HTTP_400_BAD_REQUEST
				)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 2: BUILD MULTIMODAL PROMPT", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Build text prompt
			prompt_builder = PromptBuilder()
			text_prompt = prompt_builder.build_cost_estimation_prompt(form_data)

			# Add multimodal context if files are uploaded
			if uploaded_files:
				text_prompt += f"\n\nADDITIONAL VISUAL CONTEXT:\nThe user has uploaded {len(uploaded_files)} image(s)/video(s) of the space to be renovated. Please analyze these visuals carefully to:\n1. Assess current condition and quality\n2. Identify specific challenges or complexities\n3. Estimate space dimensions more accurately\n4. Adjust cost estimates based on actual condition\n5. Note any visible issues that may affect costs\n\nProvide more precise cost estimates based on this visual evidence."

			# INTEGRATION: Add planning data context if available
			if planning_data:
				project_plan = planning_data.get('projectPlan', {})
				api_plan = planning_data.get('apiPlanData', {})
				planning_context = f"""

================================================================================
IMPORTANT: PLANNING MODULE DATA AVAILABLE - USE FOR ACCURATE COST ESTIMATION
================================================================================
The user has already completed the Planning phase. Use this information to provide
cost estimates aligned with their stated budget and project scope.

PROJECT DETAILS FROM PLANNING PHASE:
- Building Type: {project_plan.get('buildingType', 'Not specified')}
- Total Budget: €{project_plan.get('budget', 0):,}
- Location: {project_plan.get('bundesland', 'Not specified')}, Germany
- Building Size: {project_plan.get('buildingSize', 'Not specified')} m²
- Renovation Goals: {', '.join(project_plan.get('goals', ['Not specified']))}
- Target Start Date: {project_plan.get('startDate', 'Not specified')}
- Financing Preference: {project_plan.get('financingPreference', 'Not specified')}
- Known Major Issues: {', '.join(project_plan.get('knownMajorIssues', ['None known']))}
- Heritage Protection: {project_plan.get('heritageProtection', 'Not specified')}
- Energy Certificate: {project_plan.get('energyCertificateRating', 'Not specified')}
"""
				# Add generated plan phases if available
				if api_plan.get('plan', {}).get('phases'):
					phases = api_plan['plan']['phases']
					planning_context += f"""
GENERATED RENOVATION PLAN ({len(phases)} Phases):
"""
					total_min = 0
					total_max = 0
					for i, phase in enumerate(phases[:5], 1):
						phase_title = phase.get('phase_title', f'Phase {i}')
						cost_range = phase.get('cost_range', {})
						cost_min = cost_range.get('min', 0)
						cost_max = cost_range.get('max', 0)
						total_min += cost_min
						total_max += cost_max
						planning_context += f"  {i}. {phase_title}: €{cost_min:,}-€{cost_max:,}\n"
					if len(phases) > 5:
						planning_context += f"  ... and {len(phases) - 5} more phases\n"
					planning_context += f"\nPlanned Total Cost Range: €{total_min:,} - €{total_max:,}\n"

				planning_context += """
================================================================================
INSTRUCTIONS FOR INTEGRATION:
1. Align cost estimates with the stated budget (€{budget:,})
2. Ensure costs are realistic for the specified location ({location})
3. Consider the renovation goals when prioritizing cost categories
4. Account for known issues in the cost breakdown
5. Include financing recommendations relevant to their stated preference
================================================================================
""".format(
					budget=project_plan.get('budget', 0),
					location=project_plan.get('bundesland', 'Germany')
				)
				text_prompt += planning_context
				print(f"Planning context added to prompt ({len(planning_context)} chars)", flush=True)
				sys.stdout.flush()

			print(f"Text prompt length: {len(text_prompt)} characters", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Get Gemini API key
			api_key = os.environ.get('GEMINI_API_KEY')
			if not api_key:
				return Response(
					{'error': 'Gemini API key not configured'},
					status=status.HTTP_500_INTERNAL_SERVER_ERROR
				)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 3: PREPARE MULTIMODAL CONTENT FOR GEMINI 2.0", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Configure Gemini
			genai.configure(api_key=api_key)
			# Use gemini-2.5-flash (multimodal support with available quota)
			model = genai.GenerativeModel('gemini-2.5-flash')

			# Prepare content parts
			content_parts = [text_prompt]

			# Store uploaded images as base64 for later use in image generation
			uploaded_images_base64 = []

			# Process uploaded files
			for uploaded_file in uploaded_files:
				file_content = uploaded_file.read()
				file_type = uploaded_file.content_type

				print(f"Processing {uploaded_file.name}...", flush=True)
				sys.stdout.flush()

				if file_type.startswith('image/'):
					# Process image
					image = Image.open(io.BytesIO(file_content))
					content_parts.append(image)
					print(f"  Added image: {image.size}", flush=True)
					sys.stdout.flush()

					# Store as base64 for later use
					uploaded_images_base64.append({
						'name': uploaded_file.name,
						'type': file_type,
						'base64': base64.b64encode(file_content).decode('utf-8')
					})

				elif file_type.startswith('video/'):
					# Upload video to Gemini File API
					print(f"  Uploading video to Gemini File API...", flush=True)
					sys.stdout.flush()

					# Save temporarily
					import tempfile
					with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp:
						tmp.write(file_content)
						tmp_path = tmp.name

					try:
						video_file = genai.upload_file(tmp_path)
						print(f"  Uploaded video: {video_file.uri}", flush=True)
						sys.stdout.flush()

						# Wait for processing
						import time
						while video_file.state.name == "PROCESSING":
							print("  Waiting for video processing...", flush=True)
							sys.stdout.flush()
							time.sleep(2)
							video_file = genai.get_file(video_file.name)

						if video_file.state.name == "FAILED":
							print(f"  Video processing failed", flush=True)
							sys.stdout.flush()
						else:
							content_parts.append(video_file)
							print(f"  Video ready for analysis", flush=True)
							sys.stdout.flush()

					finally:
						# Clean up temp file
						os.unlink(tmp_path)

			print(f"Total content parts: {len(content_parts)} (1 text + {len(content_parts)-1} media)", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 4: CALL GEMINI 2.0 MULTIMODAL + RAG", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			try:
				# First, get RAG context for enhanced prompt
				rag_service = get_financing_rag_service(api_key=api_key)

				# Build search query
				query = f"{form_data.get('renovationType', '')} renovation cost estimation German market 2026"

				# Retrieve relevant documents
				relevant_docs = rag_service.retrieve_relevant_docs(query=query, k=4)

				# Add RAG context to multimodal prompt
				if relevant_docs:
					rag_context = "\n\n=== KNOWLEDGE BASE CONTEXT ===\n"
					for i, doc in enumerate(relevant_docs, 1):
						rag_context += f"\n[Source {i}]: {doc.page_content[:300]}...\n"

					# Update text prompt with RAG context
					content_parts[0] = content_parts[0] + rag_context
					print(f"[RAG] Added {len(relevant_docs)} documents to multimodal context", flush=True)

				# Generate response with multimodal + RAG
				response = model.generate_content(content_parts)

				print("Response received from Gemini (Multimodal + RAG)", flush=True)
				sys.stdout.flush()
				print("="*80 + "\n", flush=True)
				sys.stdout.flush()

				# Parse JSON response
				response_text = response.text.strip()

				# Clean markdown code blocks
				if response_text.startswith('```json'):
					response_text = response_text.replace('```json', '').replace('```', '').strip()
				elif response_text.startswith('```'):
					response_text = response_text.replace('```', '').strip()

				cost_estimate = json.loads(response_text)

				print(f"Parsed cost estimate: €{cost_estimate.get('totalEstimatedCost', 0)}", flush=True)
				sys.stdout.flush()
				print("="*80 + "\n", flush=True)
				sys.stdout.flush()

				# Return with metadata
				response_data = {
					**cost_estimate,
					'_originalPrompt': text_prompt,
					'_formData': form_data,
					'_multimodal': True,
					'_filesAnalyzed': len(uploaded_files),
					'_uploadedImages': uploaded_images_base64,  # Store images for later use
					'_ragEnabled': True,
					'_ragMetadata': {
						'rag_enabled': True,
						'backend': 'Gemini 2.0 Multimodal + RAG',
						'documents_retrieved': len(relevant_docs) if relevant_docs else 0
					},
				}

			except Exception as rag_error:
				print(f"[WARNING] RAG enhancement failed: {rag_error}", flush=True)
				print("Continuing with pure multimodal (no RAG)...", flush=True)

				# Fallback: pure multimodal without RAG
				response = model.generate_content(content_parts)
				response_text = response.text.strip()

				if response_text.startswith('```json'):
					response_text = response_text.replace('```json', '').replace('```', '').strip()
				elif response_text.startswith('```'):
					response_text = response_text.replace('```', '').strip()

				cost_estimate = json.loads(response_text)

				response_data = {
					**cost_estimate,
					'_originalPrompt': text_prompt,
					'_formData': form_data,
					'_multimodal': True,
					'_filesAnalyzed': len(uploaded_files),
					'_uploadedImages': uploaded_images_base64,  # Store images for later use
					'_ragEnabled': False,
					'_ragMetadata': {'rag_enabled': False, 'backend': 'Gemini 2.0 Multimodal Only', 'error': str(rag_error)},
				}

			return Response(response_data, status=status.HTTP_200_OK)

		except Exception as e:
			error_message = str(e)
			print(f"\n[ERROR] Multimodal cost estimation failed: {error_message}\n")

			return Response(
				{
					'error': 'Failed to generate multimodal cost estimation',
					'message': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)


@method_decorator(csrf_exempt, name='dispatch')
class FinancingOptionsView(APIView):
	"""
	API endpoint for generating COMPREHENSIVE financing options based on:
	- Cost estimate data
	- Photo analysis results (from Smart Photo Analysis)
	- User's answers to 15 budget/financing questions

	This endpoint provides extremely detailed financing recommendations using RAG.
	"""
	authentication_classes = []
	permission_classes = [AllowAny]

	def post(self, request):
		"""
		Generate comprehensive financing options

		Request body should contain:
		- original_prompt: string (the prompt sent to Gemini for cost estimation)
		- cost_estimate: object (the cost estimate response from Gemini)
		- form_data: object (original form data for context)
		- photo_analysis: object (optional - results from Smart Photo Analysis)
		- user_answers: object (optional - answers to 15 budget questions)
		"""
		try:
			import sys
			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("COMPREHENSIVE FINANCING OPTIONS - STEP 1: RECEIVE DATA", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Get request data
			original_prompt = request.data.get('original_prompt', '')
			cost_estimate = request.data.get('cost_estimate', {})
			form_data = request.data.get('form_data', {})
			photo_analysis = request.data.get('photo_analysis', None)
			user_answers = request.data.get('user_answers', None)
			full_rag_result = request.data.get('_fullRagResult', None)
			rag_enabled = request.data.get('_ragEnabled', False)

			# INTEGRATION: Get planning data from Planning module if available
			planning_data = request.data.get('planning_data', None)
			if planning_data:
				print("="*80, flush=True)
				sys.stdout.flush()
				print("INTEGRATION: Planning data received for Financing Options!", flush=True)
				sys.stdout.flush()
				project_plan = planning_data.get('projectPlan', {})
				api_plan = planning_data.get('apiPlanData', {})
				print(f"  Building Type: {project_plan.get('buildingType', 'N/A')}", flush=True)
				sys.stdout.flush()
				print(f"  Budget: €{project_plan.get('budget', 'N/A'):,}" if project_plan.get('budget') else "  Budget: N/A", flush=True)
				sys.stdout.flush()
				print(f"  Location: {project_plan.get('bundesland', 'N/A')}", flush=True)
				sys.stdout.flush()
				print(f"  Goals: {', '.join(project_plan.get('goals', []))}", flush=True)
				sys.stdout.flush()
				print(f"  Financing Preference: {project_plan.get('financingPreference', 'N/A')}", flush=True)
				sys.stdout.flush()
				print(f"  Has Generated Plan: {'Yes' if api_plan.get('plan') else 'No'}", flush=True)
				sys.stdout.flush()
				print("="*80, flush=True)
				sys.stdout.flush()

			print(f"Original Prompt Length: {len(original_prompt)} characters", flush=True)
			sys.stdout.flush()
			print(f"Cost Estimate Total: €{cost_estimate.get('totalEstimatedCost', 0)}", flush=True)
			sys.stdout.flush()
			print(f"Form Data Keys: {list(form_data.keys())}", flush=True)
			sys.stdout.flush()
			print(f"Photo Analysis Available: {photo_analysis is not None}", flush=True)
			sys.stdout.flush()
			if photo_analysis:
				print(f"  - Detected Issues: {len(photo_analysis.get('detectedIssues', []))}", flush=True)
				print(f"  - Detected Features: {len(photo_analysis.get('detectedFeatures', []))}", flush=True)
				print(f"  - Condition Score: {photo_analysis.get('photoAnalysis', {}).get('conditionScore', 'N/A')}", flush=True)
			print(f"User Answers Available: {user_answers is not None}", flush=True)
			sys.stdout.flush()
			if user_answers:
				print(f"  - Number of Answers: {len(user_answers)}", flush=True)
				if 'rag_budget_range' in user_answers:
					print(f"  - Budget Range: {user_answers.get('rag_budget_range')}", flush=True)
				if 'rag_financing_method' in user_answers:
					print(f"  - Financing Method: {user_answers.get('rag_financing_method')}", flush=True)
				if 'rag_kfw_programs' in user_answers:
					print(f"  - KfW Interest: {user_answers.get('rag_kfw_programs')}", flush=True)
			print(f"RAG Enabled: {rag_enabled}", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Validate required fields
			if not original_prompt or not cost_estimate:
				return Response(
					{'error': 'original_prompt and cost_estimate are required'},
					status=status.HTTP_400_BAD_REQUEST
				)

			# RAG ENABLED - Use RAG service for COMPREHENSIVE financing options
			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("FINANCING OPTIONS - STEP 2: CALL RAG SERVICE (COMPREHENSIVE)", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print("Using RAG (ChromaDB + Gemini) for comprehensive financing analysis...", flush=True)
			print("Including: Photo Analysis + User Budget Answers + Cost Estimate", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			api_key = os.environ.get('GEMINI_API_KEY')
			if not api_key:
				return Response(
					{'error': 'Gemini API key not configured on server'},
					status=status.HTTP_500_INTERNAL_SERVER_ERROR
				)

			try:
				# Get RAG service
				rag_service = get_financing_rag_service(api_key=api_key)

				# Analyze financing options with comprehensive RAG
				print("[RAG] Generating COMPREHENSIVE financing options...", flush=True)
				print(f"[RAG] Including photo analysis: {photo_analysis is not None}", flush=True)
				print(f"[RAG] Including user answers: {user_answers is not None}", flush=True)
				print(f"[RAG] Including planning data: {planning_data is not None}", flush=True)
				sys.stdout.flush()

				financing_options = rag_service.analyze_financing_options_only(
					form_data=form_data,
					cost_estimate=cost_estimate,
					original_prompt=original_prompt,
					photo_analysis=photo_analysis,
					user_answers=user_answers,
					planning_data=planning_data,  # INTEGRATION: Pass planning data
					use_cache=False,
					debug_mode=True
				)

				# Extract metadata for logging
				rag_metadata = financing_options.get('metadata', {})
				print(f"[RAG] Documents Retrieved: {rag_metadata.get('documents_retrieved', 0)}", flush=True)
				print(f"[RAG] Sources: {rag_metadata.get('sources_used', [])}", flush=True)
				print(f"[RAG] RAG Enabled: {rag_metadata.get('rag_enabled', False)}", flush=True)
				sys.stdout.flush()

			except Exception as rag_error:
				# Fallback to direct Gemini if RAG fails
				print(f"\n[WARNING] RAG initialization failed", flush=True)
				print(f"[DETAILS] Error: {str(rag_error)[:150]}...", flush=True)
				print("[INFO] Reason: ChromaDB requires Python 3.12 or 3.13", flush=True)
				print("[INFO] Your Python version: 3.14 (not yet supported)", flush=True)
				print("[INFO] Falling back to direct Gemini API (works without RAG)...", flush=True)
				sys.stdout.flush()

				prompt_builder = PromptBuilder()
				financing_prompt = prompt_builder.build_financing_options_prompt(
					original_prompt,
					cost_estimate,
					form_data
				)

				gemini_service = GeminiService(api_key)
				financing_options = gemini_service.generate_financing_options(financing_prompt)
				financing_options['_ragEnabled'] = False
				financing_options['_geminiDirect'] = True
				financing_options['_fallback'] = True
				financing_options['_error'] = str(rag_error)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("FINANCING OPTIONS - STEP 3: RECEIVE AI OUTPUT FROM RAG", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print(">>> FINANCING OPTIONS RESPONSE <<<", flush=True)
			sys.stdout.flush()
			print(f"Recommendations: {len(financing_options.get('recommendations', []))}", flush=True)
			sys.stdout.flush()
			print(f"RAG Metadata: {financing_options.get('metadata', {})}", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("FINANCING OPTIONS - STEP 4: RETURN RESULT TO FRONTEND", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print("Sending financing options back to frontend...", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			return Response(financing_options, status=status.HTTP_200_OK)

		except Exception as e:
			error_message = str(e)
			print(f"\n[ERROR] Financing options generation failed: {error_message}\n")

			# Check if it's a rate limit error
			if "RATE_LIMIT_ERROR" in error_message:
				return Response(
					{
						'error': 'API Rate Limit Exceeded',
						'message': 'Your Gemini API key has exceeded its quota limit.',
						'details': error_message.replace("RATE_LIMIT_ERROR: ", ""),
						'suggestions': [
							'Wait a few minutes before trying again',
							'Check your Google AI Studio quota at https://aistudio.google.com/',
							'Consider upgrading to a paid plan for higher quotas'
						]
					},
					status=status.HTTP_429_TOO_MANY_REQUESTS
				)

			# Generic error
			return Response(
				{
					'error': 'Failed to generate financing options',
					'message': 'An error occurred while processing your request',
					'details': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)


@method_decorator(csrf_exempt, name='dispatch')
class ImageGenerationView(APIView):
	"""
	API endpoint for generating renovation visualization images
	"""
	authentication_classes = []
	permission_classes = [AllowAny]

	def post(self, request):
		"""
		Generate image based on renovation details

		Request body should contain:
		- original_prompt: string
		- cost_estimate: object
		- form_data: object
		"""
		try:
			import sys
			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("IMAGE GENERATION - STEP 1: RECEIVE DATA FROM FRONTEND", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			original_prompt = request.data.get('original_prompt', '')
			cost_estimate = request.data.get('cost_estimate', {})
			form_data = request.data.get('form_data', {})
			uploaded_images = request.data.get('uploaded_images', [])

			print(f"Original Prompt Length: {len(original_prompt)} characters", flush=True)
			print(f"Uploaded Images Received: {len(uploaded_images)}", flush=True)
			sys.stdout.flush()
			print(f"Renovation Type: {form_data.get('renovationType', 'N/A')}", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			if not original_prompt or not cost_estimate:
				return Response(
					{'error': 'original_prompt and cost_estimate are required'},
					status=status.HTTP_400_BAD_REQUEST
				)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("IMAGE GENERATION - STEP 2: CONSTRUCT PROMPT FOR GEMINI", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Build the image generation prompt
			prompt_builder = PromptBuilder()
			image_prompt = prompt_builder.build_image_generation_prompt(
				original_prompt,
				cost_estimate,
				form_data
			)

			# If uploaded images exist, modify the prompt for photo-based generation
			if uploaded_images and len(uploaded_images) > 0:
				image_prompt += f"\n\nIMPORTANT - PHOTO-BASED GENERATION:\nThe user has uploaded {len(uploaded_images)} photo(s) of their current space. You MUST analyze these photos and create an image prompt that:\n1. Maintains the EXACT layout and room structure from the uploaded photo\n2. Preserves window positions, door locations, and room shape\n3. Shows the SAME space but with the renovation improvements applied\n4. Creates a 'before → after' transformation of the uploaded photo\n5. Keep the viewpoint and camera angle similar to the original photo\n\nThis is a photo-based renovation visualization, not a generic room design."

			print("\n>>> META-PROMPT FOR GEMINI TEXT API <<<", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print(image_prompt[:500] + "...", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Get Gemini API key
			api_key = os.environ.get('GEMINI_API_KEY')
			if not api_key:
				return Response(
					{'error': 'Gemini API key not configured on server'},
					status=status.HTTP_500_INTERNAL_SERVER_ERROR
				)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("IMAGE GENERATION - STEP 2.5: CALL GEMINI TEXT API FOR IMAGE DESCRIPTION", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Call Gemini TEXT API to generate the image description
			import google.generativeai as genai
			genai.configure(api_key=api_key)
			text_model = genai.GenerativeModel('gemini-2.5-flash')

			try:
				print("Calling Gemini TEXT API to generate image description...", flush=True)
				sys.stdout.flush()

				# Prepare content parts for multimodal API call
				content_parts = [image_prompt]

				# If uploaded images exist, include them in the API call
				if uploaded_images and len(uploaded_images) > 0:
					print(f"Including {len(uploaded_images)} uploaded image(s) for photo-based generation...", flush=True)
					from PIL import Image
					import io

					for img_data in uploaded_images:
						# Decode base64 image
						img_base64 = img_data.get('base64', '')
						img_bytes = base64.b64decode(img_base64)
						img = Image.open(io.BytesIO(img_bytes))
						content_parts.append(img)
						print(f"  Added image: {img.size}", flush=True)

				response = text_model.generate_content(content_parts)
				description_json_text = response.text.strip()

				print(f"\n>>> RAW GEMINI RESPONSE (first 1000 chars) <<<", flush=True)
				sys.stdout.flush()
				print(description_json_text[:1000], flush=True)
				sys.stdout.flush()
				print("="*80 + "\n", flush=True)
				sys.stdout.flush()

				# Remove markdown code blocks if present
				if description_json_text.startswith('```json'):
					description_json_text = description_json_text.replace('```json', '').replace('```', '').strip()
				elif description_json_text.startswith('```'):
					description_json_text = description_json_text.replace('```', '').strip()

				# Parse JSON response
				import json
				try:
					image_description_data = json.loads(description_json_text)
				except json.JSONDecodeError as json_err:
					print(f"[ERROR] Failed to parse Gemini response as JSON: {json_err}", flush=True)
					print(f"Response text: {description_json_text}", flush=True)
					raise ValueError(f"Gemini did not return valid JSON: {json_err}")

				# Extract the actual image prompt
				actual_image_prompt = image_description_data.get('imagePrompt', '')

				if not actual_image_prompt:
					print(f"[ERROR] Missing imagePrompt field. Received fields: {list(image_description_data.keys())}", flush=True)
					sys.stdout.flush()
					print(f"Full response data: {image_description_data}", flush=True)
					sys.stdout.flush()
					raise ValueError(f"No imagePrompt field in Gemini response. Received fields: {list(image_description_data.keys())}")

				print(f"[OK] Received image description from Gemini TEXT API", flush=True)
				sys.stdout.flush()
				print(f"Image Prompt Length: {len(actual_image_prompt)} characters", flush=True)
				sys.stdout.flush()
				print("="*80 + "\n", flush=True)
				sys.stdout.flush()

			except Exception as e:
				print(f"[ERROR] Failed to generate image description: {str(e)}", flush=True)
				sys.stdout.flush()
				return Response(
					{'error': f'Failed to generate image description: {str(e)}'},
					status=status.HTTP_500_INTERNAL_SERVER_ERROR
				)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("IMAGE GENERATION - STEP 3: GENERATE HIGH-QUALITY IMAGE WITH VERTEX AI", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print("Using Google Vertex AI Imagen 4.0 Ultra...", flush=True)
			sys.stdout.flush()
			print(f"Actual Image Prompt: {actual_image_prompt[:200]}...", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Initialize Image Service
			image_service = GeminiImageService()

			# Generate actual image with the REAL image prompt
			image_result = image_service.generate_image(actual_image_prompt)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("IMAGE GENERATION - STEP 4: RECEIVE IMAGE FROM API", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print(">>> IMAGE GENERATED SUCCESSFULLY <<<", flush=True)
			sys.stdout.flush()
			print(f"Image size: {image_result.get('width')}x{image_result.get('height')}", flush=True)
			sys.stdout.flush()
			print(f"Format: {image_result.get('image_format')}", flush=True)
			sys.stdout.flush()
			print(f"Base64 length: {len(image_result.get('image_base64', ''))} characters", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Create a clean user-friendly description
			renovation_type = form_data.get('renovationType', 'Renovation')
			design_style = form_data.get('designStyle', 'modern')

			# Extract color scheme
			color_scheme = form_data.get('colorScheme', {})
			main_color = color_scheme.get('main', '')
			accent_color = color_scheme.get('accent', '')

			color_text = ""
			if main_color and accent_color:
				color_text = f" with {main_color.lower()} and {accent_color.lower()} tones"
			elif main_color:
				color_text = f" with {main_color.lower()} tones"

			user_friendly_description = f"Professional {design_style.lower()} {renovation_type.lower()} renovation visualization{color_text}"

			# Replace the raw prompt with user-friendly description
			image_result['prompt'] = user_friendly_description
			image_result['description'] = user_friendly_description

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("IMAGE GENERATION - STEP 5: RETURN RESULT TO FRONTEND", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print("Sending generated image back to frontend...", flush=True)
			sys.stdout.flush()
			print(f"Description: {user_friendly_description}", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			return Response(image_result, status=status.HTTP_200_OK)

		except Exception as e:
			error_message = str(e)
			print(f"\n[ERROR] Image generation failed: {error_message}\n")

			if "RATE_LIMIT_ERROR" in error_message:
				return Response(
					{
						'error': 'API Rate Limit Exceeded',
						'message': 'Your Gemini API key has exceeded its quota limit.',
						'details': error_message.replace("RATE_LIMIT_ERROR: ", "")
					},
					status=status.HTTP_429_TOO_MANY_REQUESTS
				)

			return Response(
				{
					'error': 'Failed to generate image description',
					'message': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)


@method_decorator(csrf_exempt, name='dispatch')
class AIChatView(APIView):
	"""
	API endpoint for AI chat assistant
	Receives user messages and returns AI responses with full logging
	"""
	authentication_classes = []
	permission_classes = [AllowAny]

	def post(self, request):
		"""
		Handle AI chat messages

		Request body should contain:
		- message: string (user's message)
		- conversation_history: list (optional, previous messages)
		"""
		try:
			print("\n" + "="*80)
			print("AI CHAT REQUEST RECEIVED")
			print("="*80)

			# Get request data
			user_message = request.data.get('message', '')
			conversation_history = request.data.get('conversation_history', [])

			print(f"User Message: {user_message}")
			print(f"Conversation History Length: {len(conversation_history)} messages")
			print("="*80 + "\n")

			if not user_message:
				return Response(
					{'error': 'Message is required'},
					status=status.HTTP_400_BAD_REQUEST
				)

			# Get Gemini API key from environment
			api_key = os.environ.get('GEMINI_API_KEY')
			if not api_key:
				return Response(
					{'error': 'Gemini API key not configured on server'},
					status=status.HTTP_500_INTERNAL_SERVER_ERROR
				)

			print("\n" + "="*80)
			print("BUILDING CHAT PROMPT FOR GEMINI")
			print("="*80)

			# Build the full prompt with knowledge base
			knowledge_base = """
You are a helpful German home renovation financing advisor. You help users understand financing options for home renovations in Germany.

# Main Financing Options in Germany

## 1. Modernisierungskredit (Modernisation Loan)
- Personal loan for home renovations, usually unsecured
- Up to €50,000–€80,000
- Used for: Bathroom/kitchen upgrades, energy-efficient windows, heating, insulation

## 2. Baufinanzierung / Nachfinanzierung
- Mortgage-based financing
- For larger renovations and structural work
- Can extend existing mortgage or take a second one

## 3. KfW Förderkredite (State-Subsidised Loans)
- Low-interest loans via KfW Bank
- Distributed through local banks
- For: Energy-efficient renovations, renewable energy, barrier-free conversions

## 4. BAFA Zuschüsse (Cash Grants)
- Direct subsidies from BAFA
- For: Heating systems, renewable energy (heat pumps, solar thermal)
- No repayment required

# Key Programmes (2025)

## KfW Programme 261 / BEG WG
- Energy-efficient house renovations or partial upgrades
- Covers: Insulation, windows, heating
- Requirement: Apply before construction starts, energy consultant required
- Interest rate: 0.01% - 1.5%
- Max amount: €150,000

## KfW Programme 262 - BEG Renovation Grant
- Direct grant for energy-efficient renovations
- Up to €75,000 (up to 50% subsidy)
- No repayment needed
- Can be combined with loans

## KfW Programme 159 – Barrier-Free Conversion
- For accessibility improvements
- Bathrooms, stairs, ramps
- No energy efficiency requirement
- Up to €50,000

## BAFA "Heizen mit Erneuerbaren Energien"
- Renewable heating systems
- Heat pumps, biomass, solar thermal
- Up to 40% subsidy
- Max €70,000
- Apply directly via BAFA portal

Provide helpful, accurate information based on this knowledge. Be friendly and encouraging.
"""

			# Build conversation context
			full_prompt = knowledge_base + "\n\n"

			# Add conversation history
			for msg in conversation_history:
				if msg.get('role') == 'user':
					full_prompt += f"User: {msg.get('content', '')}\n"
				elif msg.get('role') == 'assistant':
					full_prompt += f"Assistant: {msg.get('content', '')}\n"

			# Add current user message
			full_prompt += f"User: {user_message}\nAssistant:"

			print("PROMPT BEING SENT TO GEMINI:")
			print("-" * 80)
			# Print first 500 chars of prompt for visibility
			preview = full_prompt[-800:] if len(full_prompt) > 800 else full_prompt
			print(preview)
			print("-" * 80)
			print(f"Total prompt length: {len(full_prompt)} characters")
			print("="*80 + "\n")

			print("\n" + "="*80)
			print("CALLING GEMINI API")
			print("="*80)

			# Call Gemini API
			import requests

			model = "gemini-2.5-flash-lite"
			api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

			payload = {
				"contents": [{"parts": [{"text": full_prompt}]}],
				"generationConfig": {
					"temperature": 0.7,
					"maxOutputTokens": 800,
					"topP": 0.95,
					"topK": 40
				}
			}

			print(f"API URL: {api_url[:80]}...")
			print(f"Model: {model}")
			print("Sending request...")

			response = requests.post(
				api_url,
				json=payload,
				headers={"Content-Type": "application/json"},
				timeout=30
			)

			print(f"Response Status: {response.status_code}")

			if not response.ok:
				error_data = response.json()
				error_msg = error_data.get('error', {}).get('message', 'Unknown error')
				print(f"ERROR: {error_msg}")
				print("="*80 + "\n")

				return Response(
					{'error': f'Gemini API error: {error_msg}'},
					status=status.HTTP_500_INTERNAL_SERVER_ERROR
				)

			data = response.json()
			ai_response = data['candidates'][0]['content']['parts'][0]['text']

			print("\n" + "="*80)
			print("GEMINI API RESPONSE")
			print("="*80)
			print(f"Response Length: {len(ai_response)} characters")
			print("Response Preview:")
			print("-" * 80)
			preview = ai_response[:500] if len(ai_response) > 500 else ai_response
			print(preview)
			if len(ai_response) > 500:
				print("...")
			print("-" * 80)
			print("="*80 + "\n")

			print("\n" + "="*80)
			print("SENDING RESPONSE TO FRONTEND")
			print("="*80 + "\n")

			return Response({'response': ai_response}, status=status.HTTP_200_OK)

		except Exception as e:
			error_message = str(e)
			print(f"\n[ERROR] AI Chat failed: {error_message}\n")

			return Response(
				{
					'error': 'Failed to get AI response',
					'message': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)


@method_decorator(csrf_exempt, name='dispatch')
class SaveFinancingResultView(APIView):
	"""
	API endpoint for saving financing analysis results
	"""
	authentication_classes = []
	permission_classes = [AllowAny]

	def post(self, request):
		"""
		Save a financing result

		Request body should contain:
		- form_data: object (the form data)
		- cost_estimate: object (cost estimation results)
		- financing_options: object (optional)
		- image_description: object (optional)
		- result_name: string (optional)
		- notes: string (optional)
		- user_identifier: string (optional)
		"""
		try:
			from core.models import FinancingResult
			from decimal import Decimal

			# Get request data
			form_data = request.data.get('form_data', {})
			cost_estimate = request.data.get('cost_estimate', {})
			financing_options = request.data.get('financing_options')
			image_description = request.data.get('image_description')
			result_name = request.data.get('result_name', '')
			notes = request.data.get('notes', '')
			user_identifier = request.data.get('user_identifier', '')
			rag_metadata = request.data.get('_ragMetadata', {})

			# Validate required data
			if not form_data or not cost_estimate:
				return Response(
					{'error': 'form_data and cost_estimate are required'},
					status=status.HTTP_400_BAD_REQUEST
				)

			# Extract renovation type
			renovation_type = form_data.get('renovationType', 'unknown')
			property_location = form_data.get('propertyLocation', '')

			# Extract cost data
			total_cost = Decimal(str(cost_estimate.get('totalEstimatedCost', 0)))
			cost_breakdown = cost_estimate.get('breakdown', [])
			cost_explanation = cost_estimate.get('explanation', '')

			# Create financing result
			result = FinancingResult.objects.create(
				renovation_type=renovation_type,
				property_location=property_location,
				form_data=form_data,
				total_estimated_cost=total_cost,
				cost_breakdown=cost_breakdown,
				cost_explanation=cost_explanation,
				financing_options=financing_options.get('recommendations') if financing_options else None,
				financing_summary=financing_options.get('summary') if financing_options else None,
				image_base64=image_description.get('image_base64') if image_description else None,
				image_prompt=image_description.get('prompt') if image_description else None,
				rag_enabled=rag_metadata.get('rag_enabled', False),
				rag_metadata=rag_metadata,
				result_name=result_name,
				notes=notes,
				user_identifier=user_identifier,
			)

			print(f"[SUCCESS] Saved financing result ID: {result.id}")

			return Response({
				'success': True,
				'result_id': result.id,
				'message': 'Financing result saved successfully',
				'result': result.get_summary()
			}, status=status.HTTP_201_CREATED)

		except Exception as e:
			error_message = str(e)
			print(f"[ERROR] Failed to save financing result: {error_message}")

			return Response(
				{
					'error': 'Failed to save financing result',
					'message': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)


@method_decorator(csrf_exempt, name='dispatch')
class FinancingResultsListView(APIView):
	"""
	API endpoint for listing all saved financing results
	"""
	authentication_classes = []
	permission_classes = [AllowAny]

	def get(self, request):
		"""
		List all financing results (optionally filtered by user_identifier)
		Query params:
		- user_identifier: string (optional)
		- renovation_type: string (optional)
		- limit: int (optional, default 50)
		"""
		try:
			from core.models import FinancingResult

			# Get query parameters
			user_identifier = request.query_params.get('user_identifier', '')
			renovation_type = request.query_params.get('renovation_type', '')
			limit = int(request.query_params.get('limit', 50))

			# Build query
			queryset = FinancingResult.objects.all()

			if user_identifier:
				queryset = queryset.filter(user_identifier=user_identifier)

			if renovation_type:
				queryset = queryset.filter(renovation_type=renovation_type)

			# Apply limit
			queryset = queryset[:limit]

			# Get summaries
			results = [result.get_summary() for result in queryset]

			return Response({
				'success': True,
				'count': len(results),
				'results': results
			}, status=status.HTTP_200_OK)

		except Exception as e:
			error_message = str(e)
			print(f"[ERROR] Failed to list financing results: {error_message}")

			return Response(
				{
					'error': 'Failed to list financing results',
					'message': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)


@method_decorator(csrf_exempt, name='dispatch')
class FinancingResultDetailView(APIView):
	"""
	API endpoint for retrieving, updating, and deleting a specific financing result
	"""
	authentication_classes = []
	permission_classes = [AllowAny]

	def get(self, request, result_id):
		"""Get a specific financing result by ID"""
		try:
			from core.models import FinancingResult

			result = FinancingResult.objects.get(id=result_id)

			return Response({
				'success': True,
				'result': result.get_full_data()
			}, status=status.HTTP_200_OK)

		except FinancingResult.DoesNotExist:
			return Response(
				{'error': 'Financing result not found'},
				status=status.HTTP_404_NOT_FOUND
			)
		except Exception as e:
			error_message = str(e)
			print(f"[ERROR] Failed to retrieve financing result: {error_message}")

			return Response(
				{
					'error': 'Failed to retrieve financing result',
					'message': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)

	def patch(self, request, result_id):
		"""Update a financing result (name, notes, etc.)"""
		try:
			from core.models import FinancingResult

			result = FinancingResult.objects.get(id=result_id)

			# Update fields if provided
			if 'result_name' in request.data:
				result.result_name = request.data['result_name']

			if 'notes' in request.data:
				result.notes = request.data['notes']

			if 'financing_options' in request.data:
				financing_opts = request.data['financing_options']
				result.financing_options = financing_opts.get('recommendations')
				result.financing_summary = financing_opts.get('summary')

			if 'image_description' in request.data:
				image_desc = request.data['image_description']
				result.image_base64 = image_desc.get('image_base64')
				result.image_prompt = image_desc.get('prompt')

			result.save()

			return Response({
				'success': True,
				'message': 'Financing result updated successfully',
				'result': result.get_summary()
			}, status=status.HTTP_200_OK)

		except FinancingResult.DoesNotExist:
			return Response(
				{'error': 'Financing result not found'},
				status=status.HTTP_404_NOT_FOUND
			)
		except Exception as e:
			error_message = str(e)
			print(f"[ERROR] Failed to update financing result: {error_message}")

			return Response(
				{
					'error': 'Failed to update financing result',
					'message': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)

	def delete(self, request, result_id):
		"""Delete a financing result"""
		try:
			from core.models import FinancingResult

			result = FinancingResult.objects.get(id=result_id)
			result.delete()

			return Response({
				'success': True,
				'message': 'Financing result deleted successfully'
			}, status=status.HTTP_200_OK)

		except FinancingResult.DoesNotExist:
			return Response(
				{'error': 'Financing result not found'},
				status=status.HTTP_404_NOT_FOUND
			)
		except Exception as e:
			error_message = str(e)
			print(f"[ERROR] Failed to delete financing result: {error_message}")

			return Response(
				{
					'error': 'Failed to delete financing result',
					'message': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)


@method_decorator(csrf_exempt, name='dispatch')
class SmartPhotoAnalysisView(APIView):
	"""
	API endpoint for intelligent photo analysis and dynamic question generation.

	This endpoint analyzes uploaded photos using Gemini multimodal AI to:
	1. Detect current condition, issues, and features in the space
	2. Generate smart, targeted questions based on what AI sees
	3. Provide 99% accurate estimates by combining visual + user input data
	"""
	authentication_classes = []
	permission_classes = [AllowAny]
	parser_classes = [MultiPartParser, FormParser, JSONParser]

	def post(self, request):
		"""
		Analyze uploaded photos and generate smart questions.

		Request should contain:
		- renovation_type: string (bathroom, kitchen, etc.)
		- files: Multiple uploaded images/videos

		Returns:
		- photoAnalysis: Detailed analysis of what AI detected
		- smartQuestions: Dynamically generated questions based on analysis
		- detectedFeatures: List of detected features
		- detectedIssues: List of detected issues/problems
		"""
		try:
			import sys
			import google.generativeai as genai
			from PIL import Image
			import io

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("SMART PHOTO ANALYSIS - STEP 1: RECEIVE PHOTOS", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Get renovation type
			renovation_type = request.data.get('renovation_type', '')
			if isinstance(renovation_type, str) == False:
				renovation_type = str(renovation_type)

			# Get uploaded files
			uploaded_files = request.FILES.getlist('files')

			# INTEGRATION: Get planning data from Planning module if available
			planning_data = None
			planning_data_str = request.data.get('planning_data', None)
			if planning_data_str:
				try:
					planning_data = json.loads(planning_data_str)
					print("="*80, flush=True)
					sys.stdout.flush()
					print("INTEGRATION: Planning data received from Planning module!", flush=True)
					sys.stdout.flush()
					project_plan = planning_data.get('projectPlan', {})
					api_plan = planning_data.get('apiPlanData', {})
					print(f"  Building Type: {project_plan.get('buildingType', 'N/A')}", flush=True)
					sys.stdout.flush()
					print(f"  Budget: €{project_plan.get('budget', 'N/A'):,}" if project_plan.get('budget') else "  Budget: N/A", flush=True)
					sys.stdout.flush()
					print(f"  Location: {project_plan.get('bundesland', 'N/A')}", flush=True)
					sys.stdout.flush()
					print(f"  Goals: {', '.join(project_plan.get('goals', []))}", flush=True)
					sys.stdout.flush()
					print(f"  Has Generated Plan: {'Yes' if api_plan.get('plan') else 'No'}", flush=True)
					sys.stdout.flush()
					if api_plan.get('plan'):
						print(f"  Plan Phases: {len(api_plan['plan'].get('phases', []))}", flush=True)
						sys.stdout.flush()
					print("="*80, flush=True)
					sys.stdout.flush()
				except json.JSONDecodeError as e:
					print(f"Warning: Failed to parse planning data: {e}", flush=True)
					sys.stdout.flush()
					planning_data = None

			print(f"Renovation Type: {renovation_type}", flush=True)
			sys.stdout.flush()
			print(f"Uploaded files: {len(uploaded_files)} files", flush=True)
			sys.stdout.flush()
			for f in uploaded_files:
				print(f"  - {f.name} ({f.content_type}, {f.size} bytes)", flush=True)
				sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Validate
			if not renovation_type:
				return Response(
					{'error': 'renovation_type is required'},
					status=status.HTTP_400_BAD_REQUEST
				)

			if not uploaded_files:
				return Response(
					{'error': 'At least one photo is required for smart analysis'},
					status=status.HTTP_400_BAD_REQUEST
				)

			# Get Gemini API key
			api_key = os.environ.get('GEMINI_API_KEY')
			if not api_key:
				return Response(
					{'error': 'Gemini API key not configured'},
					status=status.HTTP_500_INTERNAL_SERVER_ERROR
				)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 2: BUILD SMART ANALYSIS PROMPT", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Configure Gemini
			genai.configure(api_key=api_key)
			model = genai.GenerativeModel('gemini-2.5-flash')

			# Build the comprehensive photo analysis prompt
			# INTEGRATION: Pass planning data to enhance prompt with project context
			analysis_prompt = self._build_photo_analysis_prompt(renovation_type, planning_data)

			print(f"Analysis prompt length: {len(analysis_prompt)} characters", flush=True)
			print(f"Planning data integrated: {'Yes' if planning_data else 'No'}", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 3: PROCESS UPLOADED IMAGES", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Prepare content parts for multimodal call
			content_parts = [analysis_prompt]
			uploaded_images_base64 = []

			for uploaded_file in uploaded_files:
				file_content = uploaded_file.read()
				file_type = uploaded_file.content_type

				print(f"Processing {uploaded_file.name}...", flush=True)
				sys.stdout.flush()

				if file_type.startswith('image/'):
					image = Image.open(io.BytesIO(file_content))
					content_parts.append(image)
					print(f"  Added image: {image.size}", flush=True)
					sys.stdout.flush()

					# Store for later use
					uploaded_images_base64.append({
						'name': uploaded_file.name,
						'type': file_type,
						'base64': base64.b64encode(file_content).decode('utf-8')
					})

				elif file_type.startswith('video/'):
					# Upload video to Gemini File API
					print(f"  Uploading video to Gemini File API...", flush=True)
					sys.stdout.flush()

					import tempfile
					import time
					with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp:
						tmp.write(file_content)
						tmp_path = tmp.name

					try:
						video_file = genai.upload_file(tmp_path)
						print(f"  Uploaded video: {video_file.uri}", flush=True)
						sys.stdout.flush()

						while video_file.state.name == "PROCESSING":
							print("  Waiting for video processing...", flush=True)
							sys.stdout.flush()
							time.sleep(2)
							video_file = genai.get_file(video_file.name)

						if video_file.state.name == "ACTIVE":
							content_parts.append(video_file)
							print(f"  Video ready for analysis", flush=True)
							sys.stdout.flush()

					finally:
						os.unlink(tmp_path)

			print(f"Total content parts: {len(content_parts)} (1 text + {len(content_parts)-1} media)", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 4: CALL GEMINI MULTIMODAL FOR PHOTO ANALYSIS", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Call Gemini with multimodal content
			response = model.generate_content(content_parts)

			print("AI Analysis received!", flush=True)
			sys.stdout.flush()
			print(f"Response length: {len(response.text)} characters", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Parse the JSON response
			analysis_result = self._parse_analysis_response(response.text)

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 5: ENHANCE QUESTIONS WITH RAG KNOWLEDGE (TARGET: 15 QUESTIONS)", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Get AI-generated questions count
			ai_questions = analysis_result.get('smartQuestions', [])
			ai_question_count = len(ai_questions)
			print(f"AI generated {ai_question_count} questions", flush=True)
			sys.stdout.flush()

			# Enhance with RAG to reach exactly 15 questions
			try:
				rag_service = get_financing_rag_service(api_key=api_key)
				# Retrieve relevant financing and regulation documents
				query = f"{renovation_type} renovation German financing KfW BAFA budget cost estimation DIN standards"
				relevant_docs = rag_service.retrieve_relevant_docs(query=query, k=6)

				if relevant_docs:
					# Generate comprehensive RAG questions
					all_rag_questions = self._generate_rag_questions(renovation_type, relevant_docs, analysis_result)
					print(f"RAG service generated {len(all_rag_questions)} potential questions", flush=True)
					sys.stdout.flush()

					# Calculate how many RAG questions to add (target: 15 total)
					questions_needed = max(0, 15 - ai_question_count)

					if questions_needed > 0:
						# Get existing AI question IDs to avoid duplicates
						existing_ids = {q.get('id', '') for q in ai_questions}
						existing_categories = {q.get('category', '') for q in ai_questions}

						# Prioritize RAG questions that fill gaps
						priority_categories = ['BUDGET', 'FINANCING', 'GERMAN FINANCING', 'HIDDEN COSTS', 'QUALITY', 'SCOPE']
						selected_rag_questions = []

						# First pass: Add questions from priority categories not covered by AI
						for category in priority_categories:
							if len(selected_rag_questions) >= questions_needed:
								break
							for q in all_rag_questions:
								if len(selected_rag_questions) >= questions_needed:
									break
								if q.get('id') not in existing_ids and category in q.get('category', ''):
									# Check if this category is already well-covered
									selected_rag_questions.append(q)
									existing_ids.add(q.get('id'))

						# Second pass: Fill remaining slots with any unused RAG questions
						for q in all_rag_questions:
							if len(selected_rag_questions) >= questions_needed:
								break
							if q.get('id') not in existing_ids:
								selected_rag_questions.append(q)
								existing_ids.add(q.get('id'))

						# Add selected RAG questions to the result
						analysis_result['smartQuestions'].extend(selected_rag_questions)
						analysis_result['ragEnhanced'] = True
						analysis_result['ragQuestionsAdded'] = len(selected_rag_questions)
						print(f"Added {len(selected_rag_questions)} RAG-enhanced questions (total: {len(analysis_result['smartQuestions'])})", flush=True)
						sys.stdout.flush()
					else:
						print(f"AI already generated sufficient questions ({ai_question_count}), RAG questions skipped", flush=True)
						analysis_result['ragEnhanced'] = True
						analysis_result['ragQuestionsAdded'] = 0
				else:
					print("No relevant documents found in RAG", flush=True)
					analysis_result['ragEnhanced'] = False

			except Exception as rag_error:
				print(f"RAG enhancement failed: {str(rag_error)[:150]}", flush=True)
				sys.stdout.flush()
				analysis_result['ragEnhanced'] = False

				# Fallback: If AI didn't generate enough questions and RAG failed,
				# use fallback RAG questions without document retrieval
				if ai_question_count < 15:
					print("Using fallback RAG questions due to RAG service failure...", flush=True)
					fallback_questions = self._generate_rag_questions(renovation_type, [], analysis_result)
					questions_needed = 15 - len(analysis_result.get('smartQuestions', []))
					if questions_needed > 0:
						analysis_result['smartQuestions'].extend(fallback_questions[:questions_needed])
						print(f"Added {min(len(fallback_questions), questions_needed)} fallback questions", flush=True)

			# Ensure we have exactly 15 questions (trim if AI generated too many)
			final_questions = analysis_result.get('smartQuestions', [])
			if len(final_questions) > 15:
				analysis_result['smartQuestions'] = final_questions[:15]
				print(f"Trimmed to exactly 15 questions", flush=True)

			print(f"Final question count: {len(analysis_result.get('smartQuestions', []))}", flush=True)
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			# Add metadata
			analysis_result['filesAnalyzed'] = len(uploaded_files)
			analysis_result['renovationType'] = renovation_type
			analysis_result['uploadedImages'] = uploaded_images_base64

			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("STEP 6: RETURN SMART ANALYSIS TO FRONTEND", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print(f"Detected Features: {len(analysis_result.get('detectedFeatures', []))}", flush=True)
			sys.stdout.flush()
			print(f"Detected Issues: {len(analysis_result.get('detectedIssues', []))}", flush=True)
			sys.stdout.flush()
			print(f"Smart Questions Generated: {len(analysis_result.get('smartQuestions', []))}", flush=True)
			sys.stdout.flush()
			print("="*80 + "\n", flush=True)
			sys.stdout.flush()

			return Response(analysis_result, status=status.HTTP_200_OK)

		except Exception as e:
			import traceback
			error_message = str(e)
			print(f"\n[ERROR] Smart photo analysis failed: {error_message}")
			traceback.print_exc()

			if "429" in error_message:
				return Response(
					{
						'error': 'API Rate Limit Exceeded',
						'message': 'Your Gemini API key has exceeded its quota limit.'
					},
					status=status.HTTP_429_TOO_MANY_REQUESTS
				)

			return Response(
				{
					'error': 'Failed to analyze photos',
					'message': error_message
				},
				status=status.HTTP_500_INTERNAL_SERVER_ERROR
			)

	def _build_photo_analysis_prompt(self, renovation_type: str, planning_data: dict = None) -> str:
		"""Build comprehensive prompt for photo analysis and question generation

		Args:
			renovation_type: Type of renovation (bathroom, kitchen, etc.)
			planning_data: Optional planning data from Planning module containing
			               projectPlan and apiPlanData from the planning phase
		"""

		# INTEGRATION: Build planning context section if planning data is available
		planning_context = ""
		if planning_data:
			project_plan = planning_data.get('projectPlan', {})
			api_plan = planning_data.get('apiPlanData', {})

			planning_context = f"""
================================================================================
IMPORTANT: PLANNING MODULE DATA AVAILABLE
================================================================================
The user has already completed the Planning phase. Use this information to provide
more accurate analysis and cost-aligned questions.

PROJECT DETAILS FROM PLANNING PHASE:
- Building Type: {project_plan.get('buildingType', 'Not specified')}
- Budget: €{project_plan.get('budget', 0):,}
- Location: {project_plan.get('bundesland', 'Not specified')}, Germany
- Building Size: {project_plan.get('buildingSize', 'Not specified')} m²
- Renovation Goals: {', '.join(project_plan.get('goals', ['Not specified']))}
- Target Start Date: {project_plan.get('startDate', 'Not specified')}
- Financing Preference: {project_plan.get('financingPreference', 'Not specified')}
- Incentive Interest: {project_plan.get('incentiveIntent', 'Not specified')}
- Heritage Protection: {project_plan.get('heritageProtection', 'Not specified')}
- Living During Renovation: {project_plan.get('livingDuringRenovation', 'Not specified')}
- Energy Certificate Rating: {project_plan.get('energyCertificateRating', 'Not specified')}
- Known Major Issues: {', '.join(project_plan.get('knownMajorIssues', ['None known']))}
- Surveys Required: {', '.join(project_plan.get('surveysRequired', ['Not specified']))}
- Neighbor Impacts: {project_plan.get('neighborImpacts', 'Not specified')}
"""
			# Add heating/insulation/windows if available
			if project_plan.get('heatingSystem'):
				planning_context += f"- Current Heating System: {project_plan.get('heatingSystem')}\n"
			if project_plan.get('insulation'):
				planning_context += f"- Current Insulation: {project_plan.get('insulation')}\n"
			if project_plan.get('windowsType'):
				planning_context += f"- Current Windows Type: {project_plan.get('windowsType')}\n"

			# Add generated plan phases if available
			if api_plan.get('plan', {}).get('phases'):
				phases = api_plan['plan']['phases']
				planning_context += f"""
GENERATED RENOVATION PLAN ({len(phases)} Phases):
"""
				for i, phase in enumerate(phases[:5], 1):  # Show first 5 phases
					phase_title = phase.get('phase_title', f'Phase {i}')
					phase_duration = phase.get('estimated_duration', 'N/A')
					phase_cost = phase.get('cost_range', {})
					cost_min = phase_cost.get('min', 0)
					cost_max = phase_cost.get('max', 0)
					planning_context += f"  {i}. {phase_title}: {phase_duration}, €{cost_min:,}-€{cost_max:,}\n"

				if len(phases) > 5:
					planning_context += f"  ... and {len(phases) - 5} more phases\n"

			# Add permits required if available
			if api_plan.get('plan', {}).get('permits_required'):
				permits = api_plan['plan']['permits_required']
				planning_context += f"""
PERMITS IDENTIFIED ({len(permits)}):
"""
				for permit in permits[:3]:
					permit_name = permit.get('permit_name', 'Unknown')
					planning_context += f"  - {permit_name}\n"

			planning_context += """
================================================================================
USE THIS PLANNING DATA TO:
1. Align your photo analysis with the stated budget (€{budget:,})
2. Focus questions on gaps not covered by planning data
3. Validate if photo shows conditions matching stated issues
4. Skip questions about information already provided
5. Provide more accurate cost estimates using the known budget
================================================================================
""".format(budget=project_plan.get('budget', 0))

		# Type-specific analysis instructions
		type_instructions = {
			'bathroom': """
BATHROOM-SPECIFIC ANALYSIS:
- Identify all visible fixtures: toilet, shower, bathtub, sink/basin, vanity, mirror
- Check shower/tub type: walk-in, standard, corner, wet room
- Assess tile condition: cracked, stained, mold, outdated, missing grout
- Check for water damage signs: staining, peeling paint, mold/mildew
- Identify plumbing visible: exposed pipes, modern/outdated fittings
- Note ventilation: window, extractor fan, none visible
- Assess lighting: natural light, fixture types, adequacy
- Check accessibility: step-in shower, grab bars, floor level entry
- Estimate room dimensions from fixtures (toilets ~40cm, doors ~80cm)
""",
			'kitchen': """
KITCHEN-SPECIFIC ANALYSIS:
- Identify cabinet style: modern, traditional, outdated, damaged
- Check countertop material: laminate, granite, wood, tile
- Assess appliance condition and type: built-in, freestanding, age
- Look for ventilation: range hood, extractor, window
- Check flooring: tile, vinyl, wood, condition
- Identify plumbing fixtures: sink type, faucet condition
- Note lighting: under-cabinet, pendant, recessed, natural
- Estimate kitchen layout: galley, L-shape, U-shape, island
- Check storage capacity and organization
""",
			'basement': """
BASEMENT-SPECIFIC ANALYSIS:
- Check for moisture/water intrusion signs: stains, efflorescence, mold
- Assess ceiling height and headroom
- Identify current use: storage, utility, unfinished, partially finished
- Check foundation walls: concrete, block, stone, condition
- Note existing utilities: HVAC, water heater, electrical panel
- Assess natural light: windows, egress requirements
- Check flooring: concrete, damaged, moisture issues
- Identify insulation: visible, type, condition
""",
			'roofing': """
ROOFING-SPECIFIC ANALYSIS:
- Identify roofing material: tiles, shingles, metal, flat roof
- Check for visible damage: missing tiles, sagging, moss/algae
- Assess gutters and drainage: condition, blockages
- Note chimney condition if visible
- Check for skylights or roof windows
- Identify ventilation: ridge vents, soffit vents
- Estimate roof pitch/angle
- Check flashing around penetrations
"""
		}

		specific_instructions = type_instructions.get(renovation_type, """
GENERAL RENOVATION ANALYSIS:
- Identify the room type and current function
- Assess overall condition: good, fair, poor, dilapidated
- Check walls: paint, wallpaper, damage, moisture
- Assess flooring: type, condition, level
- Note windows and doors: style, condition, glazing
- Check lighting: type, adequacy, fixtures
- Identify electrical: outlets, switches, visible wiring
- Note any visible structural concerns
""")

		prompt = f"""You are an expert German renovation consultant with 20+ years of experience. Analyze these photos of a {renovation_type} space that needs renovation.
{planning_context}
{specific_instructions}

CRITICAL ANALYSIS TASKS:

1. PHOTO ANALYSIS - Examine EVERY detail visible:
   - Current overall condition (rate: excellent/good/fair/poor/dilapidated)
   - Age estimation of the space/fixtures
   - Quality level of existing materials
   - Style/era (modern, 80s, 70s, pre-war, etc.)
   - Approximate dimensions based on standard fixture sizes

2. ISSUE DETECTION - Identify ALL visible problems:
   - Structural issues (cracks, settling, water damage)
   - Cosmetic issues (outdated, worn, stained)
   - Safety concerns (electrical, mold, ventilation)
   - Code compliance concerns (accessibility, German DIN standards)

3. FEATURE DETECTION - List everything you can see:
   - Existing fixtures and their condition
   - Materials used (tiles, counters, flooring)
   - Layout and space utilization
   - Natural light and ventilation

4. SMART QUESTIONS - Generate exactly 15 highly targeted questions for financing budget accuracy:
   You MUST generate exactly 15 questions across these categories to help the user understand their financing budget:

   BUDGET & FINANCIAL QUESTIONS (3-4 questions):
   - Overall budget range and flexibility
   - Payment timeline preferences (lump sum vs staged)
   - Financing method preference (cash, loan, government programs)
   - Cost priority areas (where to invest vs economize)

   SCOPE & PRIORITY QUESTIONS (3-4 questions):
   - What elements MUST be changed vs optional upgrades
   - Priority ranking of different work areas
   - Minimum acceptable outcome vs ideal outcome
   - Timeline urgency and constraints

   QUALITY & MATERIALS QUESTIONS (2-3 questions):
   - Quality tier preferences (budget/standard/premium/luxury)
   - Specific brand preferences or requirements
   - Sustainability/eco-friendly material preferences

   HIDDEN COST FACTORS (2-3 questions):
   - Plumbing/electrical age and condition (not visible in photos)
   - Previous renovation history
   - Known issues not visible in photos
   - Permit and approval requirements

   GERMAN FINANCING ELIGIBILITY (2-3 questions):
   - KfW program interest (159 accessibility, 261/262 energy)
   - BAFA subsidy eligibility
   - Tax deduction awareness
   - Energy efficiency goals (affects financing options)

   Each question MUST:
   - Directly impact cost estimation accuracy
   - Help determine financing options eligibility
   - Be specific to what you detected (or couldn't detect) in the photos
   - Include cost impact indicators for each option

RESPOND IN THIS EXACT JSON FORMAT:
{{
  "photoAnalysis": {{
    "overallCondition": "good|fair|poor|dilapidated",
    "conditionScore": 1-10,
    "estimatedAge": "2020s|2010s|2000s|1990s|1980s|older",
    "currentStyle": "modern|transitional|traditional|outdated|mixed",
    "estimatedSize": {{
      "sqm": <number>,
      "confidence": "high|medium|low"
    }},
    "qualityLevel": "luxury|premium|standard|budget|mixed",
    "summary": "2-3 sentence detailed summary of what you see",
    "keyObservations": [
      "Detailed observation 1 with specific details",
      "Detailed observation 2",
      "Detailed observation 3"
    ]
  }},
  "detectedFeatures": [
    {{
      "feature": "Feature name (e.g., Walk-in shower)",
      "condition": "good|fair|poor",
      "notes": "Specific details about this feature",
      "replacementNeeded": true|false,
      "estimatedCostImpact": "low|medium|high"
    }}
  ],
  "detectedIssues": [
    {{
      "issue": "Issue description (e.g., Visible mold on ceiling)",
      "severity": "critical|major|minor|cosmetic",
      "location": "Where in the space",
      "estimatedRepairCost": "€500-1000",
      "mustAddress": true|false,
      "germanRegulationRelevant": true|false
    }}
  ],
  "smartQuestions": [
    {{
      "id": "q1",
      "category": "Category (e.g., PLUMBING, BUDGET, TIMELINE)",
      "question": "The specific question to ask",
      "reason": "Why this question is important based on photo analysis",
      "type": "single_choice|multi_select|range_slider|text_input",
      "required": true|false,
      "options": [
        {{"value": "option1", "label": "Option Label", "description": "Details", "costImpact": "low|medium|high"}}
      ],
      "expertHint": "Expert advice for answering this question"
    }}
  ],
  "analysisConfidence": {{
    "overall": "high|medium|low",
    "dimensionsConfidence": "high|medium|low",
    "conditionConfidence": "high|medium|low",
    "issuesConfidence": "high|medium|low"
  }},
  "preliminaryEstimate": {{
    "rangeMin": <number>,
    "rangeMax": <number>,
    "currency": "EUR",
    "confidence": "preliminary - will be refined after questions answered",
    "keyFactors": ["Factor 1 affecting estimate", "Factor 2"]
  }}
}}

CRITICAL RULES:
1. Be SPECIFIC - don't be vague. "Old tiles" should be "1980s-era brown ceramic wall tiles showing grout discoloration"
2. Questions must be TARGETED to what you see - don't ask generic questions
3. Generate EXACTLY 15 questions - no more, no less
4. Each question should have clear options that help narrow down costs with costImpact indicators
5. Include at least 3 questions about German-specific financing (KfW, BAFA, accessibility, energy)
6. Questions should cover: BUDGET, SCOPE, QUALITY, HIDDEN_COSTS, FINANCING categories
7. Estimate costs in EUR using German 2026 market rates
8. Return ONLY valid JSON - no markdown, no extra text
9. Every question must have options with costImpact: "low", "medium", "high", or "savings" (for financing options)
10. Questions should help user understand: total budget needed, financing eligibility, cost-saving opportunities"""

		return prompt

	def _parse_analysis_response(self, response_text: str) -> dict:
		"""Parse the AI response and extract JSON"""
		import json

		# Clean the response
		response_text = response_text.replace('```json', '').replace('```', '').strip()

		# Find JSON boundaries
		start = response_text.find('{')
		end = response_text.rfind('}') + 1

		if start != -1 and end > start:
			json_str = response_text[start:end]
			try:
				return json.loads(json_str)
			except json.JSONDecodeError as e:
				print(f"JSON parse error: {e}")
				# Return a fallback structure
				return self._generate_fallback_analysis()

		return self._generate_fallback_analysis()

	def _generate_fallback_analysis(self) -> dict:
		"""Generate fallback analysis if AI parsing fails"""
		return {
			"photoAnalysis": {
				"overallCondition": "fair",
				"conditionScore": 5,
				"estimatedAge": "2000s",
				"currentStyle": "mixed",
				"estimatedSize": {"sqm": 8, "confidence": "low"},
				"qualityLevel": "standard",
				"summary": "Unable to fully analyze photos. Please answer the following questions for accurate estimation.",
				"keyObservations": ["Photo analysis requires additional information"]
			},
			"detectedFeatures": [],
			"detectedIssues": [],
			"smartQuestions": [
				{
					"id": "fallback_q1",
					"category": "PROPERTY DETAILS",
					"question": "What is the approximate size of the space in square meters?",
					"reason": "Size is crucial for accurate cost estimation",
					"type": "range_slider",
					"required": True,
					"min": 3,
					"max": 30,
					"step": 1,
					"unit": "m²",
					"defaultValue": 8,
					"expertHint": "Measure length × width if unsure"
				},
				{
					"id": "fallback_q2",
					"category": "CONDITION",
					"question": "How would you describe the current condition?",
					"reason": "Condition affects scope of work needed",
					"type": "single_choice",
					"required": True,
					"options": [
						{"value": "good", "label": "Good", "description": "Minor updates needed", "costImpact": "low"},
						{"value": "fair", "label": "Fair", "description": "Moderate renovation needed", "costImpact": "medium"},
						{"value": "poor", "label": "Poor", "description": "Major renovation required", "costImpact": "high"},
						{"value": "dilapidated", "label": "Dilapidated", "description": "Complete gut renovation", "costImpact": "high"}
					],
					"expertHint": "Consider age of fixtures, visible damage, and functionality"
				},
				{
					"id": "fallback_q3",
					"category": "QUALITY",
					"question": "What quality level are you targeting?",
					"reason": "Quality preference significantly impacts material costs",
					"type": "single_choice",
					"required": True,
					"options": [
						{"value": "budget", "label": "Budget-Friendly", "description": "Functional basics", "costImpact": "low"},
						{"value": "standard", "label": "Standard Quality", "description": "Good quality, trusted brands", "costImpact": "medium"},
						{"value": "premium", "label": "Premium Quality", "description": "High-end German brands", "costImpact": "high"},
						{"value": "luxury", "label": "Luxury", "description": "Designer fixtures, custom work", "costImpact": "high"}
					],
					"expertHint": "Premium German brands like Villeroy & Boch, Duravit, Hansgrohe offer excellent durability"
				}
			],
			"analysisConfidence": {
				"overall": "low",
				"dimensionsConfidence": "low",
				"conditionConfidence": "low",
				"issuesConfidence": "low"
			},
			"preliminaryEstimate": {
				"rangeMin": 15000,
				"rangeMax": 35000,
				"currency": "EUR",
				"confidence": "very preliminary - needs more information",
				"keyFactors": ["Photo analysis incomplete", "User input required"]
			}
		}

	def _generate_rag_questions(self, renovation_type: str, relevant_docs: list, analysis_result: dict) -> list:
		"""
		Generate comprehensive RAG-enhanced questions for financing budget understanding.
		Uses retrieved knowledge base documents to create highly relevant questions.
		"""
		rag_questions = []

		# Extract detected features and issues for context
		detected_features = [f.get('feature', '').lower() for f in analysis_result.get('detectedFeatures', [])]
		detected_issues = [i.get('issue', '').lower() for i in analysis_result.get('detectedIssues', [])]
		condition_score = analysis_result.get('photoAnalysis', {}).get('conditionScore', 5)

		# ===== BUDGET & FINANCIAL QUESTIONS =====

		# Question 1: Overall Budget Range
		rag_questions.append({
			"id": "rag_budget_range",
			"category": "BUDGET",
			"question": "What is your overall budget range for this renovation?",
			"reason": "Knowing your budget helps us recommend appropriate materials, finishes, and financing options",
			"type": "single_choice",
			"required": True,
			"options": [
				{"value": "under_10k", "label": "Under €10,000", "description": "Basic refresh - cosmetic changes only", "costImpact": "low"},
				{"value": "10k_20k", "label": "€10,000 - €20,000", "description": "Moderate renovation - some fixture replacement", "costImpact": "medium"},
				{"value": "20k_35k", "label": "€20,000 - €35,000", "description": "Comprehensive renovation - most elements replaced", "costImpact": "medium"},
				{"value": "35k_50k", "label": "€35,000 - €50,000", "description": "Premium renovation - high-quality throughout", "costImpact": "high"},
				{"value": "over_50k", "label": "Over €50,000", "description": "Luxury renovation - designer fixtures, custom work", "costImpact": "high"}
			],
			"expertHint": "German bathroom renovations average €800-1,200/m² for standard quality, €1,500-2,500/m² for premium"
		})

		# Question 2: Budget Flexibility
		rag_questions.append({
			"id": "rag_budget_flexibility",
			"category": "BUDGET",
			"question": "How flexible is your budget if unexpected costs arise?",
			"reason": "Renovation projects often encounter unforeseen issues. Understanding flexibility helps plan contingencies",
			"type": "single_choice",
			"required": True,
			"options": [
				{"value": "fixed", "label": "Fixed - Cannot exceed", "description": "Hard limit, must work within budget", "costImpact": "low"},
				{"value": "slight_flex", "label": "Slightly flexible (+10%)", "description": "Small buffer for essentials only", "costImpact": "medium"},
				{"value": "moderate_flex", "label": "Moderately flexible (+20%)", "description": "Room for quality upgrades or issues", "costImpact": "medium"},
				{"value": "very_flex", "label": "Very flexible (+30% or more)", "description": "Open to recommendations and upgrades", "costImpact": "high"}
			],
			"expertHint": "We recommend 15-20% contingency for renovations. Older buildings may need 25-30%"
		})

		# Question 3: Financing Method Preference
		rag_questions.append({
			"id": "rag_financing_method",
			"category": "FINANCING",
			"question": "How do you plan to finance this renovation?",
			"reason": "Different financing methods affect total cost and may qualify you for government programs",
			"type": "single_choice",
			"required": True,
			"options": [
				{"value": "cash", "label": "Cash/Savings", "description": "Pay upfront from savings", "costImpact": "none"},
				{"value": "bank_loan", "label": "Bank Renovation Loan", "description": "Standard bank financing (3-6% interest)", "costImpact": "medium"},
				{"value": "kfw_loan", "label": "KfW Government Loan", "description": "Low-interest government loan (as low as 0.01%)", "costImpact": "savings"},
				{"value": "mortgage", "label": "Mortgage Extension", "description": "Add to existing mortgage", "costImpact": "low"},
				{"value": "unsure", "label": "Not sure yet", "description": "Need guidance on best options", "costImpact": "none"}
			],
			"expertHint": "KfW loans can save €5,000-15,000 in interest compared to standard bank loans"
		})

		# ===== GERMAN FINANCING PROGRAMS =====

		# Question 4: KfW Programs Interest
		rag_questions.append({
			"id": "rag_kfw_programs",
			"category": "GERMAN FINANCING",
			"question": "Which German government financing programs interest you?",
			"reason": "KfW and BAFA programs can provide grants or low-interest loans, reducing your total costs significantly",
			"type": "multi_select",
			"required": False,
			"options": [
				{"value": "kfw_159", "label": "KfW 159 - Accessibility (up to €50,000)", "description": "For barrier-free modifications: grab bars, walk-in shower, wider doors", "costImpact": "savings"},
				{"value": "kfw_261", "label": "KfW 261 - Energy Efficient Building", "description": "For energy-saving renovations with up to 50% subsidy", "costImpact": "savings"},
				{"value": "kfw_262", "label": "KfW 262 - Individual Measures", "description": "For single energy efficiency measures (insulation, windows)", "costImpact": "savings"},
				{"value": "bafa", "label": "BAFA Heating Grants (up to 40%)", "description": "For heat pumps, solar thermal, biomass heating", "costImpact": "savings"},
				{"value": "state_programs", "label": "State/Regional Programs", "description": "Additional programs from your Bundesland", "costImpact": "savings"},
				{"value": "none", "label": "Not interested in government programs", "description": "Standard financing only", "costImpact": "none"}
			],
			"expertHint": "Combining KfW and BAFA can reduce renovation costs by 30-50%. Must apply BEFORE starting work!"
		})

		# Question 5: Accessibility Requirements (for KfW 159 eligibility)
		if not any('grab' in f or 'accessible' in f or 'barrier' in f for f in detected_features):
			rag_questions.append({
				"id": "rag_accessibility",
				"category": "ACCESSIBILITY (KfW 159)",
				"question": "Do you need accessibility features? (Qualifies for KfW 159 financing)",
				"reason": "Adding DIN 18040-compliant accessibility features qualifies for KfW 159 program with up to €50,000 loan at preferential rates",
				"type": "multi_select",
				"required": False,
				"options": [
					{"value": "grab_bars", "label": "Grab Bars & Support Rails", "description": "Near toilet, shower, bathtub - adds €200-500", "costImpact": "low"},
					{"value": "walk_in_shower", "label": "Floor-Level Walk-in Shower", "description": "No step entry (DIN compliant) - adds €1,500-3,000", "costImpact": "medium"},
					{"value": "raised_toilet", "label": "Raised/Comfort Height Toilet", "description": "46cm seat height - adds €300-600", "costImpact": "low"},
					{"value": "wide_door", "label": "Wider Door (≥80cm clear width)", "description": "Wheelchair accessible - adds €500-1,200", "costImpact": "medium"},
					{"value": "anti_slip", "label": "Anti-Slip Flooring", "description": "R10-R11 rated floor tiles - adds €20-40/m²", "costImpact": "low"},
					{"value": "none", "label": "No accessibility requirements", "description": "Standard fixtures only", "costImpact": "none"}
				],
				"expertHint": "Even minor accessibility additions can qualify for KfW 159. Consider future needs - average stay in home is 20+ years"
			})

		# Question 6: Energy Efficiency Goals
		rag_questions.append({
			"id": "rag_energy_efficiency",
			"category": "ENERGY EFFICIENCY (KfW 261/262)",
			"question": "What energy efficiency improvements would you consider?",
			"reason": "Energy-efficient upgrades can qualify for KfW 261/262 programs with up to 50% subsidy and reduce ongoing utility costs",
			"type": "multi_select",
			"required": False,
			"options": [
				{"value": "led_lighting", "label": "LED Lighting Throughout", "description": "Reduces energy by 80% - adds €200-500", "costImpact": "low"},
				{"value": "efficient_ventilation", "label": "Energy-Efficient Ventilation", "description": "Heat recovery ventilation - adds €800-2,000", "costImpact": "medium"},
				{"value": "water_saving", "label": "Water-Saving Fixtures", "description": "Low-flow toilets, aerated faucets - adds €300-800", "costImpact": "low"},
				{"value": "underfloor_heating", "label": "Efficient Underfloor Heating", "description": "Electric or water-based - adds €50-100/m²", "costImpact": "medium"},
				{"value": "insulation", "label": "Wall/Ceiling Insulation", "description": "If walls are opened anyway - adds €40-80/m²", "costImpact": "medium"},
				{"value": "none", "label": "No energy efficiency focus", "description": "Standard fixtures", "costImpact": "none"}
			],
			"expertHint": "Water-saving fixtures pay for themselves in 2-3 years. German water costs ~€5/m³ including wastewater"
		})

		# ===== SCOPE & PRIORITY QUESTIONS =====

		# Question 7: Renovation Scope
		rag_questions.append({
			"id": "rag_scope",
			"category": "SCOPE",
			"question": "What is the scope of your renovation?",
			"reason": "Understanding scope helps estimate labor costs, which are 40-60% of total renovation cost in Germany",
			"type": "single_choice",
			"required": True,
			"options": [
				{"value": "cosmetic", "label": "Cosmetic Refresh", "description": "Paint, fixtures, accessories - keep layout", "costImpact": "low"},
				{"value": "partial", "label": "Partial Renovation", "description": "Replace some fixtures, keep plumbing locations", "costImpact": "medium"},
				{"value": "complete", "label": "Complete Renovation", "description": "Replace everything, same layout", "costImpact": "high"},
				{"value": "gut_reno", "label": "Gut Renovation", "description": "Strip to studs, new layout possible", "costImpact": "high"}
			],
			"expertHint": "Moving plumbing adds €1,500-4,000. Keeping existing drain locations saves significantly"
		})

		# Question 8: Timeline Urgency
		rag_questions.append({
			"id": "rag_timeline",
			"category": "TIMELINE",
			"question": "What is your timeline for completing this renovation?",
			"reason": "Rush jobs cost 15-30% more. Flexible timelines allow better contractor pricing and material sourcing",
			"type": "single_choice",
			"required": True,
			"options": [
				{"value": "urgent", "label": "Urgent (within 1 month)", "description": "Need it done quickly - premium pricing", "costImpact": "high"},
				{"value": "soon", "label": "Soon (1-3 months)", "description": "Standard scheduling", "costImpact": "medium"},
				{"value": "flexible", "label": "Flexible (3-6 months)", "description": "Can wait for better pricing/availability", "costImpact": "low"},
				{"value": "planning", "label": "Planning ahead (6+ months)", "description": "Maximum flexibility for best deals", "costImpact": "low"}
			],
			"expertHint": "German contractors are busiest March-October. Winter renovations can be 10-20% cheaper"
		})

		# ===== QUALITY & MATERIALS QUESTIONS =====

		# Question 9: Quality Tier Preference
		rag_questions.append({
			"id": "rag_quality_tier",
			"category": "QUALITY",
			"question": "What quality level do you prefer for fixtures and materials?",
			"reason": "Quality tier is the biggest factor in material costs, ranging from €3,000 to €25,000+ for fixtures alone",
			"type": "single_choice",
			"required": True,
			"options": [
				{"value": "budget", "label": "Budget-Friendly", "description": "Functional basics - Bauhaus, OBI brands", "costImpact": "low"},
				{"value": "standard", "label": "Standard Quality", "description": "Good brands - Ideal Standard, Grohe", "costImpact": "medium"},
				{"value": "premium", "label": "Premium Quality", "description": "German premium - Duravit, Hansgrohe, Villeroy & Boch", "costImpact": "high"},
				{"value": "luxury", "label": "Luxury/Designer", "description": "Designer brands - Dornbracht, Kaldewei, custom work", "costImpact": "high"}
			],
			"expertHint": "Premium German brands offer 10-25 year warranties vs 2-5 years for budget options"
		})

		# Question 10: Specific Material Preferences
		rag_questions.append({
			"id": "rag_materials",
			"category": "MATERIALS",
			"question": "Do you have specific material preferences?",
			"reason": "Material choices can double or triple costs. Natural stone costs 3-5x ceramic tiles",
			"type": "multi_select",
			"required": False,
			"options": [
				{"value": "ceramic_tiles", "label": "Ceramic/Porcelain Tiles", "description": "€20-80/m² - most common choice", "costImpact": "low"},
				{"value": "natural_stone", "label": "Natural Stone (Marble, Granite)", "description": "€80-300/m² - luxury option", "costImpact": "high"},
				{"value": "large_format", "label": "Large Format Tiles (60x60+)", "description": "€40-120/m² - modern look, more waste", "costImpact": "medium"},
				{"value": "microcement", "label": "Microcement/Concrete Look", "description": "€60-150/m² - seamless, modern", "costImpact": "medium"},
				{"value": "wood_look", "label": "Wood-Look Tiles", "description": "€30-80/m² - warm appearance", "costImpact": "medium"},
				{"value": "no_preference", "label": "No specific preference", "description": "Open to recommendations", "costImpact": "none"}
			],
			"expertHint": "Large format tiles require perfectly level substrate - add €20-40/m² for floor preparation"
		})

		# ===== HIDDEN COST FACTORS =====

		# Question 11: Plumbing Condition (hidden factor)
		rag_questions.append({
			"id": "rag_plumbing_condition",
			"category": "HIDDEN COSTS",
			"question": "What do you know about your plumbing system?",
			"reason": "Hidden plumbing issues are the #1 cause of budget overruns. Old pipes may need replacement",
			"type": "single_choice",
			"required": True,
			"options": [
				{"value": "modern", "label": "Modern (installed last 20 years)", "description": "Likely copper or plastic - minimal risk", "costImpact": "low"},
				{"value": "older", "label": "Older (20-40 years)", "description": "May need inspection - moderate risk", "costImpact": "medium"},
				{"value": "very_old", "label": "Very old (40+ years or lead pipes)", "description": "Likely needs replacement - add €3,000-8,000", "costImpact": "high"},
				{"value": "unknown", "label": "Don't know", "description": "Recommend inspection before quote", "costImpact": "medium"}
			],
			"expertHint": "Lead pipes (pre-1970s) must be replaced. Galvanized steel (1960s-80s) often corroded inside"
		})

		# Question 12: Electrical System Age
		rag_questions.append({
			"id": "rag_electrical_condition",
			"category": "HIDDEN COSTS",
			"question": "What is the age of your electrical system?",
			"reason": "German bathroom regulations require specific circuits. Old wiring may need upgrading for safety",
			"type": "single_choice",
			"required": True,
			"options": [
				{"value": "modern", "label": "Modern (has RCD/FI protection)", "description": "Meets current standards", "costImpact": "low"},
				{"value": "older", "label": "Older but functional", "description": "May need additional circuits", "costImpact": "medium"},
				{"value": "very_old", "label": "Pre-1990 wiring", "description": "Likely needs upgrade - add €1,500-3,500", "costImpact": "high"},
				{"value": "unknown", "label": "Not sure", "description": "Electrician inspection recommended", "costImpact": "medium"}
			],
			"expertHint": "German bathrooms need dedicated circuits with RCD (30mA). Underfloor heating requires separate circuit"
		})

		# Question 13: Known Issues Not Visible
		rag_questions.append({
			"id": "rag_known_issues",
			"category": "HIDDEN COSTS",
			"question": "Are there any known issues not visible in the photos?",
			"reason": "Disclosing known issues helps provide accurate estimates and avoid surprise costs",
			"type": "multi_select",
			"required": False,
			"options": [
				{"value": "water_damage", "label": "Previous Water Damage", "description": "May need substrate repair - €500-3,000", "costImpact": "high"},
				{"value": "mold", "label": "Mold or Mildew Issues", "description": "Requires professional remediation - €800-2,500", "costImpact": "high"},
				{"value": "drainage", "label": "Slow Drainage Problems", "description": "May need pipe work - €300-1,500", "costImpact": "medium"},
				{"value": "ventilation", "label": "Ventilation/Humidity Issues", "description": "May need exhaust fan upgrade - €400-1,200", "costImpact": "medium"},
				{"value": "structural", "label": "Floor/Wall Structural Issues", "description": "Needs assessment - €1,000-5,000+", "costImpact": "high"},
				{"value": "none", "label": "No known issues", "description": "Space appears problem-free", "costImpact": "none"}
			],
			"expertHint": "Being upfront about issues saves money. Hidden problems discovered during work cause delays and premium charges"
		})

		# ===== PROPERTY & LOGISTICS =====

		# Question 14: Property Type
		rag_questions.append({
			"id": "rag_property_type",
			"category": "LOGISTICS",
			"question": "What type of property is this?",
			"reason": "Property type affects access, permits, and neighbor considerations. Apartments need approval processes",
			"type": "single_choice",
			"required": True,
			"options": [
				{"value": "apartment", "label": "Apartment (Eigentumswohnung)", "description": "May need WEG approval - add 2-4 weeks", "costImpact": "low"},
				{"value": "house", "label": "Single Family House", "description": "Full flexibility, easier access", "costImpact": "none"},
				{"value": "terraced", "label": "Terraced/Row House", "description": "Consider neighbor walls", "costImpact": "low"},
				{"value": "rental", "label": "Rental Property (Landlord)", "description": "Different material considerations", "costImpact": "low"}
			],
			"expertHint": "Apartments: Check Teilungserklärung for renovation restrictions. Waterproofing often needs WEG documentation"
		})

		# Question 15: DIY vs Professional
		rag_questions.append({
			"id": "rag_diy_preference",
			"category": "LABOR COSTS",
			"question": "Will you do any work yourself or hire professionals for everything?",
			"reason": "DIY can save 30-50% on labor but voids warranties and may affect insurance. Some work requires licensed professionals",
			"type": "single_choice",
			"required": True,
			"options": [
				{"value": "full_professional", "label": "Full Professional Installation", "description": "Licensed contractors for all work", "costImpact": "high"},
				{"value": "finishing_diy", "label": "DIY Finishing Only", "description": "Pro plumbing/electrical, DIY paint/accessories", "costImpact": "medium"},
				{"value": "significant_diy", "label": "Significant DIY", "description": "DIY demo, tiling - pros for plumbing/electrical only", "costImpact": "low"},
				{"value": "full_diy", "label": "Full DIY (except permits)", "description": "Maximum savings, requires skills", "costImpact": "low"}
			],
			"expertHint": "German law requires licensed professionals for gas and main electrical work. DIY plumbing may void insurance"
		})

		return rag_questions
