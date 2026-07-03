"""
aba_uganda/templatetags/aba_filters.py
=======================================
Custom Django template filters for ABA Uganda.

Usage in templates:
    {% load aba_filters %}
    {{ loan.principal_amount|ugx }}        →  UGX 1,500,000
    {{ loan.interest_rate_monthly|pct }}   →  5.00%
    {{ loan.status|loan_badge }}           →  <span class="badge badge-green">Active</span>
"""

from django import template
from decimal import Decimal, InvalidOperation

from accounts.models import CompanySettings

register = template.Library()


def get_currency_symbol():
    try:
        return CompanySettings.get().currency_symbol or "UGX"
    except Exception:
        return "UGX"


@register.filter
def money(value, symbol=None):
    """
    Format a number with the configured currency symbol and comma separators.
    Usage: {{ amount|money }}  →  UGX 1,500,000
    """
    if symbol is None:
        symbol = get_currency_symbol()
    try:
        num = Decimal(str(value))
        formatted = f"{int(num):,}"
        return f"{symbol} {formatted}"
    except (InvalidOperation, TypeError, ValueError):
        return f"{symbol} 0"


@register.filter
def ugx(value):
    """
    Legacy alias for money formatting.
    Usage: {{ amount|ugx }}  →  UGX 1,500,000
    """
    return money(value)


@register.filter
def ugx_plain(value):
    """
    Format number with commas only, no currency symbol.
    Usage: {{ amount|ugx_plain }}  →  1,500,000
    """
    try:
        return f"{int(Decimal(str(value))):,}"
    except (InvalidOperation, TypeError, ValueError):
        return "0"


@register.filter
def pct(value, decimals=2):
    """
    Format a decimal as a percentage string.
    Usage: {{ rate|pct }}  →  5.00%
    """
    try:
        return f"{Decimal(str(value)):.{decimals}f}%"
    except (InvalidOperation, TypeError, ValueError):
        return "0.00%"


@register.filter
def loan_status_badge(status):
    """
    Return a Bootstrap-style badge HTML string for a loan status.
    Usage: {{ loan.status|loan_status_badge }}
    """
    mapping = {
        "DRAFT":     ("badge-muted",  "Draft"),
        "PENDING":   ("badge-amber",  "Pending"),
        "APPROVED":  ("badge-blue",   "Approved"),
        "ACTIVE":    ("badge-green",  "Active"),
        "COMPLETED": ("badge-teal",   "Completed"),
        "REJECTED":  ("badge-red",    "Rejected"),
        "DEFAULTED": ("badge-red",    "Defaulted"),
    }
    css, label = mapping.get(status, ("badge-muted", status))
    return f'<span class="badge {css}">{label}</span>'


@register.filter
def schedule_status_badge(status):
    """Badge for a LoanSchedule status."""
    mapping = {
        "PENDING": ("badge-muted",  "Pending"),
        "PAID":    ("badge-green",  "Paid"),
        "PARTIAL": ("badge-amber",  "Partial"),
        "OVERDUE": ("badge-red",    "Overdue"),
        "WAIVED":  ("badge-blue",   "Waived"),
    }
    css, label = mapping.get(status, ("badge-muted", status))
    return f'<span class="badge {css}">{label}</span>'


@register.filter
def initials(user):
    """
    Return two-letter initials from a user object.
    Usage: {{ user|initials }}  →  JD
    """
    try:
        first = (user.first_name or user.username or "?")[0].upper()
        last  = (user.last_name or "")[0].upper() if user.last_name else ""
        return f"{first}{last}"
    except Exception:
        return "?"


@register.simple_tag
def overdue_days(due_date):
    """
    Return the number of days a date is overdue (0 if not overdue).
    Usage: {% overdue_days entry.due_date %}
    """
    from django.utils import timezone
    today = timezone.localdate()
    if due_date < today:
        return (today - due_date).days
    return 0
