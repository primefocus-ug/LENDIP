from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import BankTransaction, CapitalInjection, Expense, User, OfficeChargeTier


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "role", "is_staff", "is_active")
    list_filter = ("role", "is_staff", "is_active")
    search_fields = ("username", "email", "first_name", "last_name")
    ordering = ("username",)

    fieldsets = BaseUserAdmin.fieldsets + (
        ("ABA Uganda", {"fields": ("role", "phone")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("ABA Uganda", {"fields": ("role", "phone")}),
    )


@admin.register(OfficeChargeTier)
class OfficeChargeTierAdmin(admin.ModelAdmin):
    list_display = ("__str__", "is_active")
    list_filter = ("is_active", "created_at")
    list_editable = ("is_active",)
    ordering = ("min_amount",)
    fieldsets = (
        ("Loan Amount Range", {
            "fields": ("min_amount", "max_amount"),
            "description": "Leave max_amount blank for 'above' tier",
        }),
        ("Office Charge", {
            "fields": ("office_charge",),
        }),
        ("Status", {
            "fields": ("is_active",),
        }),
    )

    def has_add_permission(self, request):
        return request.user.is_superuser or request.user.role == "CEO"

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser or request.user.role == "CEO"

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser or request.user.role == "CEO"


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("expense_date", "category", "amount", "created_by")
    list_filter = ("category", "expense_date")
    search_fields = ("description", "created_by__username", "created_by__first_name", "created_by__last_name")


@admin.register(BankTransaction)
class BankTransactionAdmin(admin.ModelAdmin):
    list_display = ("transaction_date", "bank_account", "transaction_type", "amount", "branch")
    list_filter = ("transaction_type", "branch", "transaction_date")
    search_fields = ("category", "reference_number", "bank_account__account_name", "bank_account__bank_name")


@admin.register(CapitalInjection)
class CapitalInjectionAdmin(admin.ModelAdmin):
    list_display = ("injected_date", "source", "amount", "investor")
    list_filter = ("injected_date",)
    search_fields = ("source", "investor", "notes")
