"""
loans/utils.py
==============
Amortization schedule calculator for ABA Uganda.

Two interest methods are supported:

  FLAT_RATE        – Interest = Principal × monthly_rate × term
                     This total interest is split equally across all periods.
                     Each period: same principal chunk + same interest chunk.
                     Common in Ugandan microfinance (simpler for clients to understand).

  REDUCING_BALANCE – Each period's interest = outstanding_balance × monthly_rate
                     Principal portion increases as balance drops.
                     True amortisation — total interest is lower than flat rate.

Usage
-----
    from loans.utils import generate_schedule

    schedule, totals = generate_schedule(
        principal=Decimal("2000000"),
        annual_rate=Decimal("60"),       # 60% per year = 5% per month
        term_months=6,
        start_date=date(2024, 1, 15),
        method="FLAT",
        frequency="MONTHLY",
    )
    # schedule  → list of dicts, one per period
    # totals    → dict with total_repayable, total_interest, effective_apr
"""

from decimal import Decimal, ROUND_HALF_UP
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta


# ------------------------------------------------------------------ #
# Helpers                                                              #
# ------------------------------------------------------------------ #

def _round(amount: Decimal) -> Decimal:
    """Round to 2 decimal places using ROUND_HALF_UP (standard financial rounding)."""
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _next_due_date(current: date, frequency: str, period: int) -> date:
    """
    Calculate the due date for a given period.
    Period 1 = first payment after start_date.
    """
    if frequency == "DAILY":
        return current + timedelta(days=period)
    elif frequency == "WEEKLY":
        return current + timedelta(weeks=period)
    elif frequency == "BIWEEKLY":
        return current + timedelta(weeks=period * 2)
    else:  # MONTHLY
        return current + relativedelta(months=period)


def _periods_for_term(term_months: int, frequency: str) -> int:
    """Convert a term in months to number of repayment periods."""
    if frequency == "DAILY":
        return term_months * 30         # approx 30 days per month
    elif frequency == "WEEKLY":
        return term_months * 4          # approx 4 weeks per month
    elif frequency == "BIWEEKLY":
        return term_months * 2
    else:
        return term_months


# ------------------------------------------------------------------ #
# Main calculator                                                      #
# ------------------------------------------------------------------ #

def resolve_processing_fee_rate(product=None, company_settings=None) -> Decimal:
    """Return the processing fee percentage for a loan product or company default."""
    if product and getattr(product, "processing_fee_percent", None) not in (None, Decimal("0")):
        return product.processing_fee_percent

    if company_settings is None:
        try:
            from accounts.models import CompanySettings as SettingsModel

            company_settings = SettingsModel.get()
        except Exception:
            return Decimal("0")

    return getattr(company_settings, "default_processing_fee_percent", Decimal("0")) or Decimal("0")


def get_office_charge(principal: Decimal) -> Decimal:
    """
    Calculate the office charge based on tiered rates.
    Returns the flat charge for the loan amount tier.
    """
    try:
        from accounts.models import OfficeChargeTier

        principal = Decimal(str(principal))

        # Get active tier that matches this principal
        tiers = OfficeChargeTier.objects.filter(is_active=True).order_by("min_amount")

        for tier in tiers:
            if tier.max_amount is None:
                # 'Above' tier — if we reach here and match min, this is it
                if principal >= tier.min_amount:
                    return tier.office_charge
            else:
                # Range tier
                if tier.min_amount <= principal <= tier.max_amount:
                    return tier.office_charge

        # No tier found, return 0
        return Decimal("0")
    except Exception:
        return Decimal("0")


def generate_schedule(
    principal: Decimal,
    annual_rate: Decimal,
    term_months: int,
    start_date: date,
    method: str = "FLAT",
    frequency: str = "MONTHLY",
) -> tuple[list[dict], dict]:
    """
    Generate a full amortization schedule.

    Parameters
    ----------
    principal    : loan principal in UGX
    annual_rate  : annual interest rate as a percentage (e.g. 60 for 60%/year)
    term_months  : loan term in months
    start_date   : disbursement date (first due date is calculated from this)
    method       : "FLAT" or "REDUCING"
    frequency    : "WEEKLY", "BIWEEKLY", or "MONTHLY"

    Returns
    -------
    (schedule, totals)

    schedule : list of dicts with keys:
        period_number, due_date, opening_balance,
        principal_due, interest_due, total_payment, closing_balance

    totals : dict with keys:
        total_repayable, total_interest, effective_apr
    """
    # Convert annual rate to monthly rate (decimal, not percentage)
    monthly_rate = (annual_rate / Decimal("100")) / Decimal("12")

    num_periods = _periods_for_term(term_months, frequency)

    if method == "FLAT":
        schedule, totals = _flat_rate_schedule(
            principal, monthly_rate, term_months, num_periods, start_date, frequency
        )
    else:  # REDUCING
        schedule, totals = _reducing_balance_schedule(
            principal, monthly_rate, term_months, num_periods, start_date, frequency
        )

    return schedule, totals


def _flat_rate_schedule(
    principal, monthly_rate, term_months, num_periods, start_date, frequency
):
    """
    Flat rate: total interest is fixed, split equally across all periods.
    Equal total payment every period (simple and predictable for clients).
    """
    total_interest   = _round(principal * monthly_rate * Decimal(str(term_months)))
    total_repayable  = _round(principal + total_interest)
    period_principal = _round(principal / Decimal(str(num_periods)))
    period_interest  = _round(total_interest / Decimal(str(num_periods)))
    period_payment   = _round(period_principal + period_interest)

    schedule        = []
    balance         = principal
    running_total_p = Decimal("0")
    running_total_i = Decimal("0")

    for i in range(1, num_periods + 1):
        due_date        = _next_due_date(start_date, frequency, i)
        opening_balance = balance

        # Last period: absorb any rounding remainders
        if i == num_periods:
            p = principal - running_total_p
            interest = total_interest - running_total_i
        else:
            p        = period_principal
            interest = period_interest

        p        = _round(p)
        interest = _round(interest)
        payment  = _round(p + interest)
        closing  = _round(opening_balance - p)

        schedule.append({
            "period_number":   i,
            "due_date":        due_date,
            "opening_balance": opening_balance,
            "principal_due":   p,
            "interest_due":    interest,
            "total_payment":   payment,
            "closing_balance": closing,
        })

        balance          = closing
        running_total_p += p
        running_total_i += interest

    totals = {
        "total_repayable": total_repayable,
        "total_interest":  total_interest,
        "effective_apr":   _round(monthly_rate * Decimal("12") * Decimal("100")),
    }
    return schedule, totals


def _reducing_balance_schedule(
    principal, monthly_rate, term_months, num_periods, start_date, frequency
):
    """
    Reducing balance: interest calculated on outstanding balance each period.
    Higher early interest, lower later. Total interest < flat rate equivalent.
    """
    # Calculate fixed period payment using annuity formula:
    # PMT = P × r / (1 - (1 + r)^-n)
    # where r = period rate, n = number of periods
    if monthly_rate == 0:
        period_payment = _round(principal / Decimal(str(num_periods)))
    else:
        r   = monthly_rate
        n   = Decimal(str(num_periods))
        pmt = principal * r / (1 - (1 + r) ** (-n))
        period_payment = _round(pmt)

    schedule        = []
    balance         = principal
    total_interest  = Decimal("0")

    for i in range(1, num_periods + 1):
        due_date        = _next_due_date(start_date, frequency, i)
        opening_balance = balance
        interest        = _round(balance * monthly_rate)

        if i == num_periods:
            # Last period: clear the remaining balance exactly
            p       = balance
            payment = _round(p + interest)
        else:
            payment = period_payment
            p       = _round(payment - interest)

        p       = _round(p)
        closing = _round(opening_balance - p)

        schedule.append({
            "period_number":   i,
            "due_date":        due_date,
            "opening_balance": opening_balance,
            "principal_due":   p,
            "interest_due":    interest,
            "total_payment":   payment,
            "closing_balance": max(closing, Decimal("0")),
        })

        balance        = max(closing, Decimal("0"))
        total_interest += interest

    # Override total interest to be principal × monthly_rate × term_months
    total_interest_calc = _round(principal * monthly_rate * Decimal(str(term_months)))
    total_repayable = _round(principal + total_interest_calc)

    totals = {
        "total_repayable": total_repayable,
        "total_interest":  total_interest_calc,
        "effective_apr":   _round(monthly_rate * Decimal("12") * Decimal("100")),
    }
    return schedule, totals


# ------------------------------------------------------------------ #
# Eligibility calculator                                               #
# ------------------------------------------------------------------ #

def calculate_eligibility(client, product) -> dict:
    """
    Assess how much a client can borrow based on income and collateral.

    Rules
    -----
    * Income cap  : max loan = monthly_income × 3  (conservative microfinance ratio)
    * Product cap : capped further by product.max_amount
    * Minimum     : product.min_amount  OR  total declared collateral value (whichever is higher)
    * Risk flags  : active loans reduce the income cap by the outstanding balance

    Returns a dict with:
        income_based_max   – raw income × 3
        active_debt        – sum of outstanding balances on active loans
        net_eligible_max   – income_based_max − active_debt, capped by product
        product_min        – product.min_amount
        eligible           – True if net_eligible_max >= product.min_amount
        flags              – list of warning strings
    """
    from decimal import Decimal

    income = Decimal(str(client.monthly_income or 0))
    income_based_max = income * Decimal("3")

    # Sum outstanding balances on active loans
    active_loans = client.loans.filter(status__in=["ACTIVE", "APPROVED"])
    active_debt  = sum((l.outstanding_balance for l in active_loans), Decimal("0"))

    net_max = max(income_based_max - active_debt, Decimal("0"))
    net_max = min(net_max, product.max_amount)   # never exceed product ceiling

    flags = []
    if income == 0:
        flags.append("No income recorded — eligibility cannot be confirmed.")
    if active_debt > 0:
        flags.append(f"Client has UGX {active_debt:,.0f} outstanding on active loan(s).")
    if net_max < product.min_amount:
        flags.append(
            f"Net eligible amount (UGX {net_max:,.0f}) is below the product minimum "
            f"(UGX {product.min_amount:,.0f})."
        )

    return {
        "income_based_max": income_based_max,
        "active_debt":      active_debt,
        "net_eligible_max": net_max,
        "product_min":      product.min_amount,
        "eligible":         net_max >= product.min_amount,
        "flags":            flags,
    }


def collateral_minimum(collateral_items: list[dict]) -> Decimal:
    """
    Given a list of {description, estimated_value} dicts,
    return the total estimated collateral value.
    This is used as the floor for the minimum loan amount:
        min_borrow = max(product.min_amount, total_collateral_value × 0.5)
    The 50% haircut is standard microfinance practice.
    """
    total = sum(
        Decimal(str(item.get("estimated_value") or 0))
        for item in collateral_items
    )
    return _round(total * Decimal("0.5"))


def calculate_penalty(overdue_amount: Decimal, monthly_penalty_rate: Decimal, months_overdue: int) -> Decimal:
    """
    Calculate late payment penalty.
    penalty = overdue_amount × (monthly_penalty_rate / 100) × months_overdue
    """
    rate    = monthly_penalty_rate / Decimal("100")
    penalty = overdue_amount * rate * Decimal(str(max(months_overdue, 1)))
    return _round(penalty)
