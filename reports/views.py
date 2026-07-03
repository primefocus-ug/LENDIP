"""reports/views.py — all management reports for ABA Uganda."""

from datetime import date
from decimal import Decimal
from collections import defaultdict

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.contrib import messages
from django.db.models import Sum

from loans.models import Loan, LoanSchedule, LoanProduct
from payments.models import Payment
from clients.models import Client


def _require_manager(view_fn):
    from functools import wraps
    @wraps(view_fn)
    @login_required
    def wrapper(request, *args, **kwargs):
        if request.user.is_cashier:
            messages.error(request, "Reports are available to Managers and CEO only.")
            return redirect("accounts:dashboard")
        return view_fn(request, *args, **kwargs)
    return wrapper


@_require_manager
def report_index(request):
    return render(request, "reports/index.html")


@_require_manager
def loan_book(request):
    today      = date.today()
    date_from  = request.GET.get("date_from", "")
    date_to    = request.GET.get("date_to",   "")
    product_id = request.GET.get("product",   "")

    from loans.models import LoanProduct
    products = LoanProduct.objects.filter(is_active=True)

    qs = Loan.objects.filter(
        status__in=["ACTIVE", "COMPLETED", "DEFAULTED"]
    ).select_related("client", "product").order_by("-disbursement_date")

    if date_from:
        qs = qs.filter(disbursement_date__gte=date_from)
    if date_to:
        qs = qs.filter(disbursement_date__lte=date_to)
    if product_id:
        qs = qs.filter(product_id=product_id)

    total_principal   = sum(l.principal_amount    for l in qs)
    total_outstanding = sum(l.outstanding_balance for l in qs)
    total_paid        = sum(l.total_paid          for l in qs)

    return render(request, "reports/loan_book.html", {
        "loans":             qs,
        "total_principal":   total_principal,
        "total_outstanding": total_outstanding,
        "total_paid":        total_paid,
        "products":          products,
        "date_from":         date_from,
        "date_to":           date_to,
        "product_id":        product_id,
    })


@_require_manager
def collections_report(request):
    today      = date.today()
    date_from  = request.GET.get("date_from", today.replace(day=1).isoformat())
    date_to    = request.GET.get("date_to",   today.isoformat())

    payments = Payment.objects.filter(
        payment_date__gte=date_from,
        payment_date__lte=date_to,
        status="ALLOCATED",
    ).select_related("loan__client", "recorded_by").order_by("recorded_by__last_name", "-payment_date")

    by_cashier = defaultdict(list)
    for p in payments:
        by_cashier[p.recorded_by].append(p)

    cashier_totals = [
        {
            "user":     user,
            "payments": pmts,
            "total":    sum(p.amount_received for p in pmts),
            "count":    len(pmts),
        }
        for user, pmts in by_cashier.items()
    ]

    grand_total = sum(r["total"] for r in cashier_totals)

    return render(request, "reports/collections.html", {
        "cashier_totals": cashier_totals,
        "grand_total":    grand_total,
        "date_from":      date_from,
        "date_to":        date_to,
        "payment_count":  payments.count(),
    })


@_require_manager
def overdue_report(request):
    today = date.today()

    overdue = LoanSchedule.objects.filter(
        due_date__lt=today,
        status__in=["PENDING", "PARTIAL"],
        loan__status="ACTIVE",
    ).select_related("loan__client", "loan__product").order_by("due_date")

    # Annotate days overdue
    rows = []
    for entry in overdue:
        days = (today - entry.due_date).days
        rows.append({
            "entry":         entry,
            "days_overdue":  days,
            "overdue_amount": entry.total_payment - entry.amount_paid,
        })

    rows.sort(key=lambda r: r["days_overdue"], reverse=True)
    total_overdue = sum(r["overdue_amount"] for r in rows)

    return render(request, "reports/overdue.html", {
        "rows":          rows,
        "total_overdue": total_overdue,
        "today":         today,
    })


@_require_manager
def income_statement(request):
    today      = date.today()
    month_str  = request.GET.get("month", today.strftime("%Y-%m"))

    try:
        year, month = int(month_str[:4]), int(month_str[5:7])
    except (ValueError, IndexError):
        year, month = today.year, today.month

    from dateutil.relativedelta import relativedelta as rd
    period_start = date(year, month, 1)
    period_end   = period_start + rd(months=1)

    payments = Payment.objects.filter(
        payment_date__gte=period_start,
        payment_date__lt=period_end,
        status="ALLOCATED",
    )

    total_received  = sum(p.amount_received for p in payments)
    total_principal = sum(p.principal_paid  for p in payments)
    total_interest  = sum(p.interest_paid   for p in payments)
    total_penalties = sum(p.penalty_paid    for p in payments)

    # Loans disbursed this month
    disbursed = Loan.objects.filter(
        disbursement_date__gte=period_start,
        disbursement_date__lt=period_end,
    )
    total_disbursed = sum(l.principal_amount for l in disbursed)

    return render(request, "reports/income_statement.html", {
        "month_str":       month_str,
        "period_start":    period_start,
        "period_end":      period_end - rd(days=1),
        "total_received":  total_received,
        "total_principal": total_principal,
        "total_interest":  total_interest,
        "total_penalties": total_penalties,
        "total_disbursed": total_disbursed,
        "loan_count":      disbursed.count(),
        "payment_count":   payments.count(),
    })


@_require_manager
def cash_flow_report(request):
    today      = date.today()
    date_from  = request.GET.get("date_from", today.replace(day=1).isoformat())
    date_to    = request.GET.get("date_to", today.isoformat())

    payments = list(Payment.objects.filter(
        payment_date__gte=date_from,
        payment_date__lte=date_to,
        status="ALLOCATED",
    ).select_related("loan__client", "recorded_by").order_by("payment_date"))

    disbursements = list(Loan.objects.filter(
        disbursement_date__gte=date_from,
        disbursement_date__lte=date_to,
        status__in=[Loan.Status.ACTIVE, Loan.Status.COMPLETED],
    ).select_related("client", "product").order_by("disbursement_date"))

    total_cash_in = sum(p.amount_received for p in payments)
    total_principal = sum(p.principal_paid for p in payments)
    total_interest = sum(p.interest_paid for p in payments)
    total_penalties = sum(p.penalty_paid for p in payments)
    total_cash_out = sum(l.cash_disbursed for l in disbursements)
    total_processing_fees = sum(l.effective_processing_fee for l in disbursements)
    total_cash_in += total_processing_fees

    ledger = []
    for p in payments:
        ledger.append({
            "date": p.payment_date,
            "type": "Payment",
            "loan": p.loan,
            "client": p.client,
            "cash_in": p.amount_received,
            "cash_out": Decimal("0"),
            "processing_fee": Decimal("0"),
            "principal": p.principal_paid,
            "interest": p.interest_paid,
            "penalty": p.penalty_paid,
            "description": f"Payment received ({p.get_payment_method_display()})",
            "sort_order": 1,
        })

    for l in disbursements:
        ledger.append({
            "date": l.disbursement_date,
            "type": "Disbursement",
            "loan": l,
            "client": l.client,
            "cash_in": l.effective_processing_fee,
            "cash_out": l.cash_disbursed,
            "processing_fee": l.effective_processing_fee,
            "office_charge": l.effective_processing_fee,
            "principal": l.principal_amount,
            "interest": Decimal("0"),
            "penalty": Decimal("0"),
            "description": "Loan disbursed",
            "sort_order": 0,
        })

    ledger.sort(key=lambda row: (row["date"], row["sort_order"], row["type"]))

    return render(request, "reports/cash_flow.html", {
        "date_from": date_from,
        "date_to": date_to,
        "ledger": ledger,
        "total_cash_in": total_cash_in,
        "total_cash_out": total_cash_out,
        "total_processing_fees": total_processing_fees,
        "total_principal": total_principal,
        "total_interest": total_interest,
        "total_penalties": total_penalties,
        "payment_count": len(payments),
        "disbursement_count": len(disbursements),
    })


@_require_manager
def disbursements_report(request):
    today     = date.today()
    date_from = request.GET.get("date_from", today.replace(day=1).isoformat())
    date_to   = request.GET.get("date_to",   today.isoformat())
    product_id = request.GET.get("product", "")

    products = LoanProduct.objects.filter(is_active=True)

    qs = Loan.objects.filter(
        disbursement_date__gte=date_from,
        disbursement_date__lte=date_to,
        status__in=["ACTIVE", "COMPLETED", "DEFAULTED", "WRITTEN_OFF", "RESTRUCTURED"],
    ).select_related("client", "product", "applied_by", "reviewed_by").order_by("-disbursement_date")

    if product_id:
        qs = qs.filter(product_id=product_id)

    total_disbursed    = qs.aggregate(t=Sum("principal_amount"))["t"] or Decimal("0")
    total_interest_exp = qs.aggregate(t=Sum("total_interest"))["t"] or Decimal("0")
    total_fees         = qs.aggregate(t=Sum("processing_fee"))["t"] or Decimal("0")

    return render(request, "reports/disbursements.html", {
        "loans":             qs,
        "total_disbursed":   total_disbursed,
        "total_interest_exp": total_interest_exp,
        "total_fees":        total_fees,
        "loan_count":        qs.count(),
        "products":          products,
        "product_id":        product_id,
        "date_from":         date_from,
        "date_to":           date_to,
    })


@_require_manager
def repayments_report(request):
    today     = date.today()
    date_from = request.GET.get("date_from", today.replace(day=1).isoformat())
    date_to   = request.GET.get("date_to",   today.isoformat())
    method    = request.GET.get("method", "")

    qs = Payment.objects.filter(
        payment_date__gte=date_from,
        payment_date__lte=date_to,
        status="ALLOCATED",
    ).select_related("loan__client", "loan__product", "recorded_by").order_by("-payment_date")

    if method:
        qs = qs.filter(payment_method=method)

    total_received  = qs.aggregate(t=Sum("amount_received"))["t"] or Decimal("0")
    total_principal = qs.aggregate(t=Sum("principal_paid"))["t"] or Decimal("0")
    total_interest  = qs.aggregate(t=Sum("interest_paid"))["t"] or Decimal("0")
    total_penalty   = qs.aggregate(t=Sum("penalty_paid"))["t"] or Decimal("0")

    from payments.models import Payment as P
    methods = P.PaymentMethod.choices

    return render(request, "reports/repayments.html", {
        "payments":       qs,
        "total_received": total_received,
        "total_principal": total_principal,
        "total_interest": total_interest,
        "total_penalty":  total_penalty,
        "payment_count":  qs.count(),
        "date_from":      date_from,
        "date_to":        date_to,
        "method_filter":  method,
        "methods":        methods,
    })


@_require_manager
def defaulted_loans_report(request):
    today = date.today()

    qs = Loan.objects.filter(
        status__in=["DEFAULTED", "WRITTEN_OFF"],
    ).select_related("client", "product", "reviewed_by").order_by("-updated_at")

    # Also include active loans with 90+ days overdue
    par90 = Loan.objects.filter(
        status="ACTIVE",
        par_category="PAR90",
    ).select_related("client", "product")

    total_defaulted   = qs.aggregate(t=Sum("principal_amount"))["t"] or Decimal("0")
    total_outstanding = qs.aggregate(t=Sum("outstanding_balance"))["t"] or Decimal("0")
    total_written_off = qs.filter(status="WRITTEN_OFF").aggregate(t=Sum("outstanding_balance"))["t"] or Decimal("0")

    return render(request, "reports/defaulted.html", {
        "loans":            qs,
        "par90_loans":      par90,
        "total_defaulted":  total_defaulted,
        "total_outstanding": total_outstanding,
        "total_written_off": total_written_off,
        "loan_count":       qs.count(),
        "par90_count":      par90.count(),
        "today":            today,
    })


@_require_manager
def closed_loans_report(request):
    today     = date.today()
    date_from = request.GET.get("date_from", "")
    date_to   = request.GET.get("date_to",   "")
    product_id = request.GET.get("product", "")

    products = LoanProduct.objects.filter(is_active=True)

    qs = Loan.objects.filter(
        status="COMPLETED",
    ).select_related("client", "product").order_by("-completion_date")

    if date_from:
        qs = qs.filter(completion_date__gte=date_from)
    if date_to:
        qs = qs.filter(completion_date__lte=date_to)
    if product_id:
        qs = qs.filter(product_id=product_id)

    total_principal = qs.aggregate(t=Sum("principal_amount"))["t"] or Decimal("0")
    total_interest  = qs.aggregate(t=Sum("total_interest"))["t"] or Decimal("0")
    total_collected = qs.aggregate(t=Sum("total_paid"))["t"] or Decimal("0")

    return render(request, "reports/closed_loans.html", {
        "loans":           qs,
        "total_principal": total_principal,
        "total_interest":  total_interest,
        "total_collected": total_collected,
        "loan_count":      qs.count(),
        "products":        products,
        "product_id":      product_id,
        "date_from":       date_from,
        "date_to":         date_to,
    })


@_require_manager
def par_report(request):
    """Portfolio at Risk report — loans with overdue schedule entries."""
    today = date.today()

    def _par_loans(days_min, days_max=None):
        qs = Loan.objects.filter(status__in=["ACTIVE", "RESTRUCTURED"])
        qs = qs.filter(
            schedule__due_date__lt=today,
            schedule__status__in=["PENDING", "OVERDUE", "PARTIAL"],
        ).distinct()
        result = []
        for loan in qs.select_related("client", "product"):
            oldest = loan.schedule.filter(
                due_date__lt=today,
                status__in=["PENDING", "OVERDUE", "PARTIAL"],
            ).order_by("due_date").first()
            if not oldest:
                continue
            days = (today - oldest.due_date).days
            if days >= days_min and (days_max is None or days < days_max):
                overdue_amt = loan.schedule.filter(
                    due_date__lt=today,
                    status__in=["PENDING", "OVERDUE", "PARTIAL"],
                ).aggregate(
                    t=Sum("total_payment")
                )["t"] or Decimal("0")
                result.append({
                    "loan": loan,
                    "days_overdue": days,
                    "overdue_amount": overdue_amt,
                })
        return result

    par1  = _par_loans(1,  31)
    par30 = _par_loans(31, 61)
    par60 = _par_loans(61, 91)
    par90 = _par_loans(91)

    active_portfolio = Loan.objects.filter(
        status__in=["ACTIVE", "RESTRUCTURED"]
    ).aggregate(t=Sum("outstanding_balance"))["t"] or Decimal("1")

    def _total(rows):
        return sum(r["overdue_amount"] for r in rows)

    def _pct(amt):
        return round(float(amt) / float(active_portfolio) * 100, 2) if active_portfolio else 0

    t1, t30, t60, t90 = _total(par1), _total(par30), _total(par60), _total(par90)
    return render(request, "reports/par.html", {
        "par1":  par1,  "par1_total":  t1,  "par1_pct":  _pct(t1),
        "par30": par30, "par30_total": t30, "par30_pct": _pct(t30),
        "par60": par60, "par60_total": t60, "par60_pct": _pct(t60),
        "par90": par90, "par90_total": t90, "par90_pct": _pct(t90),
        "par_data": [
            (par1,  par1,  "PAR1 — 1 to 30 Days Overdue",  "par1",  t1,  _pct(t1)),
            (par30, par30, "PAR30 — 31 to 60 Days Overdue", "par30", t30, _pct(t30)),
            (par60, par60, "PAR60 — 61 to 90 Days Overdue", "par60", t60, _pct(t60)),
            (par90, par90, "PAR90 — 90+ Days Overdue",      "par90", t90, _pct(t90)),
        ],
        "active_portfolio": active_portfolio,
        "today": today,
    })


@_require_manager
def client_statement(request):
    """Per-client loan & payment statement."""
    client_id = request.GET.get("client", "")
    client    = None
    loans     = []
    payments  = []

    all_clients = Client.objects.filter(is_active=True).order_by("last_name", "first_name")

    if client_id:
        from django.shortcuts import get_object_or_404
        client   = get_object_or_404(Client, pk=client_id)
        loans    = Loan.objects.filter(client=client).select_related("product").order_by("-application_date")
        payments = Payment.objects.filter(client=client).select_related("loan").order_by("-payment_date")

    return render(request, "reports/client_statement.html", {
        "all_clients": all_clients,
        "client":      client,
        "loans":       loans,
        "payments":    payments,
        "client_id":   client_id,
    })
