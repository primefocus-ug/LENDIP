"""aba_uganda/urls.py — root URL configuration."""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/",      admin.site.urls),
    path("accounts/",   include("accounts.urls",  namespace="accounts")),
    path("clients/",    include("clients.urls",   namespace="clients")),
    path("loans/",      include("loans.urls",     namespace="loans")),
    path("payments/",   include("payments.urls",  namespace="payments")),
    path("reports/",    include("reports.urls",   namespace="reports")),
    # Convenience redirects so /dashboard/ and / both work
    path("dashboard/",  RedirectView.as_view(pattern_name="accounts:dashboard", permanent=False)),
    path("",            RedirectView.as_view(pattern_name="accounts:dashboard", permanent=False)),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
