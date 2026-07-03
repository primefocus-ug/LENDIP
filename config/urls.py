from django.conf import settings
from django.contrib import admin
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import include, path


def home(request):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")
    return HttpResponse(
        """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>ABA Uganda</title></head>
<body>
<h1>ABA Uganda</h1>
<p>Django is running locally.</p>
<ul>
  <li><a href="/accounts/login/">Sign in</a></li>
  <li><a href="/admin/">Django admin</a></li>
</ul>
</body>
</html>""",
        content_type="text/html; charset=utf-8",
    )


urlpatterns = [
    path("", home, name="home"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("clients/", include("clients.urls")),
    path("loans/", include("loans.urls")),
    path("payments/", include("payments.urls")),
    path("reports/", include("reports.urls")),
]

if settings.DEBUG:
    try:
        import importlib
        if importlib.util.find_spec("debug_toolbar") is not None:
            urlpatterns.insert(0, path("__debug__/", include("debug_toolbar.urls")))
    except Exception:
        # Skip adding debug toolbar URLs when package isn't installed.
        pass
