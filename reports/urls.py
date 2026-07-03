from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path("",                  views.report_index,          name="index"),
    path("loan-book/",        views.loan_book,             name="loan_book"),
    path("collections/",      views.collections_report,    name="collections"),
    path("cash-flow/",        views.cash_flow_report,      name="cash_flow"),
    path("overdue/",          views.overdue_report,        name="overdue"),
    path("income/",           views.income_statement,      name="income"),
    path("disbursements/",    views.disbursements_report,  name="disbursements"),
    path("repayments/",       views.repayments_report,     name="repayments"),
    path("defaulted/",        views.defaulted_loans_report,name="defaulted"),
    path("closed-loans/",     views.closed_loans_report,   name="closed_loans"),
    path("par/",              views.par_report,            name="par"),
    path("client-statement/", views.client_statement,      name="client_statement"),
]
