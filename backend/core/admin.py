from django.contrib import admin
from .models import Project, Contractor, RenovationPlan, FinancingResult


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
	list_display = ("id", "name")


@admin.register(Contractor)
class ContractorAdmin(admin.ModelAdmin):
	list_display = ("id", "name", "city", "state", "rating")
	list_filter = ("kfw_eligible", "state")
	search_fields = ("name", "city", "email", "project_types")


@admin.register(RenovationPlan)
class RenovationPlanAdmin(admin.ModelAdmin):
    list_display = ['id', 'plan_name', 'user', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(FinancingResult)
class FinancingResultAdmin(admin.ModelAdmin):
	list_display = ("id", "result_name", "renovation_type", "total_estimated_cost", "user_identifier", "created_at", "rag_enabled")
	list_filter = ("renovation_type", "rag_enabled", "created_at")
	search_fields = ("result_name", "user_identifier", "property_location", "notes")
	readonly_fields = ("created_at", "updated_at")
	ordering = ("-created_at",)

	fieldsets = (
		("Basic Information", {
			"fields": ("renovation_type", "property_location", "result_name", "user_identifier")
		}),
		("Cost Estimate", {
			"fields": ("total_estimated_cost", "cost_breakdown", "cost_explanation")
		}),
		("Financing Options", {
			"fields": ("financing_options", "financing_summary"),
			"classes": ("collapse",)
		}),
		("Image & Visualization", {
			"fields": ("image_base64", "image_prompt"),
			"classes": ("collapse",)
		}),
		("RAG Analysis", {
			"fields": ("rag_enabled", "rag_metadata"),
			"classes": ("collapse",)
		}),
		("Form Data", {
			"fields": ("form_data",),
			"classes": ("collapse",)
		}),
		("User Notes", {
			"fields": ("notes",),
		}),
		("Timestamps", {
			"fields": ("created_at", "updated_at"),
		}),
	)


