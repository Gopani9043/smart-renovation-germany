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
			form_data = request.data
			print(f"Received form data: {form_data}", flush=True)
			sys.stdout.flush()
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

				# Analyze with RAG
				rag_result = rag_service.analyze_financing(
					form_data=form_data,
					use_cache=True,
					debug_mode=True
				)

				# Extract cost estimate
				cost_estimate = rag_result.get('costEstimate', {})
				rag_metadata = rag_result.get('metadata', {})

				print(f"[RAG] Documents Retrieved: {rag_metadata.get('documents_retrieved', 0)}", flush=True)
				print(f"[RAG] Sources: {rag_metadata.get('sources_used', [])}", flush=True)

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
	API endpoint for generating financing options based on cost estimate
	Receives original prompt and cost estimate response
	"""
	authentication_classes = []
	permission_classes = [AllowAny]

	def post(self, request):
		"""
		Generate financing options based on cost estimate

		Request body should contain:
		- original_prompt: string (the prompt sent to Gemini for cost estimation)
		- cost_estimate: object (the cost estimate response from Gemini)
		- form_data: object (original form data for context)
		"""
		try:
			import sys
			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("FINANCING OPTIONS - STEP 1: RECEIVE DATA FROM FRONTEND", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()

			# Get request data
			original_prompt = request.data.get('original_prompt', '')
			cost_estimate = request.data.get('cost_estimate', {})
			form_data = request.data.get('form_data', {})
			full_rag_result = request.data.get('_fullRagResult', None)
			rag_enabled = request.data.get('_ragEnabled', False)

			print(f"Original Prompt Length: {len(original_prompt)} characters", flush=True)
			sys.stdout.flush()
			print(f"Cost Estimate Total: €{cost_estimate.get('totalEstimatedCost', 0)}", flush=True)
			sys.stdout.flush()
			print(f"Form Data Keys: {list(form_data.keys())}", flush=True)
			sys.stdout.flush()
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

			# RAG ENABLED - Use RAG service for financing options
			print("\n" + "="*80, flush=True)
			sys.stdout.flush()
			print("FINANCING OPTIONS - STEP 2: CALL RAG SERVICE", flush=True)
			sys.stdout.flush()
			print("="*80, flush=True)
			sys.stdout.flush()
			print("Using RAG (ChromaDB + Gemini Embeddings) for financing options...", flush=True)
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

				# Analyze financing options with RAG
				print("[RAG] Generating financing options with knowledge base retrieval...", flush=True)
				sys.stdout.flush()

				financing_options = rag_service.analyze_financing_options_only(
					form_data=form_data,
					cost_estimate=cost_estimate,
					original_prompt=original_prompt,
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
