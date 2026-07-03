"""
payments/views.py
=================
Payment recording and receipt generation for ABA Uganda.
"""

from decimal import Decimal
from datetime import date
import logging
import os
import traceback

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from loans.models import Loan, LoanSchedule
from aba_uganda.pdf_utils import render_pdf_response
from .models import Payment, Receipt

logger = logging.getLogger("payments")


@login_required
def payment_list(request):
    qs = Payment.objects.select_related("loan__client", "recorded_by").order_by("-payment_date")
    if request.user.is_cashier:
        qs = qs.filter(recorded_by=request.user)

    search = request.GET.get("q", "").strip()
    if search:
        qs = qs.filter(loan__loan_number__icontains=search) | \
             qs.filter(loan__client__last_name__icontains=search)

    return render(request, "payments/payment_list.html", {"payments": qs[:100], "search": search})


@login_required
def record_payment(request, loan_pk=None):
    """Record a repayment from a client."""
    loan = None
    if loan_pk:
        loan = get_object_or_404(Loan, pk=loan_pk, status=Loan.Status.ACTIVE)

    active_loans = Loan.objects.filter(status="ACTIVE").select_related("client").order_by("client__last_name")
    selected_loan = None

    if request.method == "POST":
        debug_path = {}
        try:
            loan_id     = request.POST.get("loan_id") or loan_pk
            
            # Validate loan selection
            if not loan_id:
                raise ValueError("Please select a loan.")

            selected_loan = get_object_or_404(Loan, pk=loan_id, status=Loan.Status.ACTIVE)
            
            amount_str  = request.POST.get("amount", "0").strip()
            method      = request.POST.get("payment_method", "CASH")
            reference   = request.POST.get("reference_number", "")
            pay_date_str= request.POST.get("payment_date", str(date.today()))
            
            # Validate and convert amount
            if not amount_str:
                raise ValueError("Payment amount is required.")
            
            try:
                amount = Decimal(amount_str)
            except Exception:
                raise ValueError(f"Invalid amount format: '{amount_str}'. Please enter a valid number.")
            
            if amount < 0:
                raise ValueError("Payment amount cannot be negative.")
            
            if amount == 0:
                raise ValueError("Payment amount must be greater than zero.")
            
            try:
                pay_date = date.fromisoformat(pay_date_str)
            except Exception:
                raise ValueError(f"Invalid date format: '{pay_date_str}'.")

            selected_loan = get_object_or_404(Loan, pk=loan_id, status=Loan.Status.ACTIVE)

            db_path = settings.DATABASES["default"]["NAME"]
            debug_path = {
                "db_path": db_path,
                "exists": os.path.exists(db_path),
                "writable": os.access(db_path, os.W_OK),
                "cwd": os.getcwd(),
            }

            # Snapshot balance before payment
            balance_before = selected_loan.outstanding_balance

            with transaction.atomic():
                # Create the payment record
                payment = Payment.objects.create(
                    loan             = selected_loan,
                    client           = selected_loan.client,
                    recorded_by      = request.user,
                    amount_received  = amount,
                    payment_method   = method,
                    reference_number = reference,
                    payment_date     = pay_date,
                    status           = Payment.Status.PENDING,
                )

                # Allocate payment to schedule entries
                remaining = amount
                interest_paid   = Decimal("0")
                principal_paid  = Decimal("0")
                penalty_paid    = Decimal("0")

                pending_entries = LoanSchedule.objects.filter(
                    loan=selected_loan,
                    status__in=["PENDING", "OVERDUE", "PARTIAL"],
                ).order_by("period_number")

                for entry in pending_entries:
                    if remaining <= 0:
                        break

                    amount_due = entry.total_payment + entry.penalty_due - entry.amount_paid

                    if remaining >= amount_due:
                        # Full payment of this entry
                        interest_paid  += entry.interest_due
                        principal_paid += entry.principal_due
                        penalty_paid   += entry.penalty_due
                        remaining      -= amount_due
                        entry.amount_paid = entry.total_payment + entry.penalty_due
                        entry.status   = LoanSchedule.Status.PAID
                        entry.paid_date = pay_date
                    else:
                        # Partial payment — allocate: penalty first, then interest, then principal
                        allocated = remaining
                        if remaining >= entry.penalty_due:
                            penalty_paid += entry.penalty_due
                            remaining    -= entry.penalty_due
                        else:
                            penalty_paid += remaining
                            remaining     = Decimal("0")
                        if remaining >= entry.interest_due:
                            interest_paid += entry.interest_due
                            remaining     -= entry.interest_due
                        else:
                            interest_paid += remaining
                            remaining      = Decimal("0")
                        principal_paid += remaining
                        remaining       = Decimal("0")
                        entry.amount_paid += allocated
                        entry.status = LoanSchedule.Status.PARTIAL

                    entry.save()

                # Handle overpayment
                overpayment = max(remaining, Decimal("0"))

                # Update payment allocation breakdown
                payment.principal_paid  = principal_paid
                payment.interest_paid   = interest_paid
                payment.penalty_paid    = penalty_paid
                payment.overpayment     = overpayment
                payment.status          = Payment.Status.ALLOCATED
                payment.save()

                # Update loan totals
                selected_loan.total_paid        += amount - overpayment
                selected_loan.outstanding_balance = max(
                    selected_loan.outstanding_balance - (amount - overpayment), Decimal("0")
                )
                if selected_loan.outstanding_balance == 0:
                    selected_loan.status          = Loan.Status.COMPLETED
                    selected_loan.completion_date = pay_date
                selected_loan.save()

                # Create receipt (snapshot allocation values so receipt remains accurate)
                receipt = Receipt.objects.create(
                    payment        = payment,
                    balance_before = balance_before,
                    balance_after  = selected_loan.outstanding_balance,
                    amount_received = payment.amount_received,
                    principal_paid  = payment.principal_paid,
                    interest_paid   = payment.interest_paid,
                    penalty_paid    = payment.penalty_paid,
                    overpayment     = payment.overpayment,
                )

            messages.success(request, f"Payment of UGX {amount:,.0f} recorded. Receipt: {receipt.receipt_number}")
            return redirect("payments:receipt", pk=receipt.pk)

        except ValueError as e:
            messages.error(request, f"Payment Error: {str(e)}")
        except TypeError as e:
            messages.error(request, f"Invalid input: {str(e)}")
        except Exception as e:
            logger.exception(
                "Payment recording failed for loan=%s user=%s amount=%s debug=%s",
                loan_id,
                request.user,
                request.POST.get("amount", ""),
                debug_path,
            )
            log_path = settings.BASE_DIR / "payment_error.log"
            with open(log_path, "a", encoding="utf-8") as f:
                f.write("\n--- PAYMENT ERROR ---\n")
                f.write(f"User: {request.user}\n")
                f.write(f"Loan: {loan_id}\n")
                f.write(f"Amount: {request.POST.get('amount','')}\n")
                f.write(f"DB Debug: {debug_path}\n")
                traceback.print_exc(file=f)
            messages.error(request, "Unexpected server error while recording payment. The issue has been logged.")

    return render(request, "payments/record_payment.html", {
        "loan":         selected_loan or loan,
        "active_loans": active_loans,
        "today":        date.today(),
    })


@login_required
def receipt_view(request, pk):
    receipt = get_object_or_404(
        Receipt.objects.select_related(
            "payment__loan__client",
            "payment__loan__product",
            "payment__recorded_by",
        ),
        pk=pk,
    )
    loan = receipt.payment.loan
    guarantees = loan.guarantees.select_related('guarantor').all()
    collateral_items = loan.collateral_items.all()
    context = {
        "receipt": receipt,
        "guarantees": guarantees,
        "collateral_items": collateral_items,
    }
    if request.GET.get("format") == "pdf":
        filename = f"Receipt-{receipt.receipt_number}.pdf"
        return render_pdf_response(request, "payments/receipt.html", context, filename=filename)
    return render(request, "payments/receipt.html", context)


@login_required
def payment_history(request, loan_pk):
    loan     = get_object_or_404(Loan, pk=loan_pk)
    payments = Payment.objects.filter(loan=loan).select_related("recorded_by").order_by("-payment_date")
    return render(request, "payments/payment_history.html", {"loan": loan, "payments": payments})
