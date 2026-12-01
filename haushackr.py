

# ---------------- change these to match your market ----------------
FHA_UPFRONT_MIP = 0.0175   # FHA upfront mortgage insurance: 1.75% of the loan, added to the loan
FHA_ANNUAL_MIP = 0.0055    # FHA annual mortgage insurance: 0.55% of the loan per year, paid monthly




# ----------------MORTGAGE MATH ----------------
def loan_amount(price, down_pct, fha=True):
    """Return the loan size. FHA loans roll the upfront MIP into the loan."""
    base_loan = price * (1 - down_pct / 100)
    if fha:
        return base_loan * (1 + FHA_UPFRONT_MIP)
    return base_loan


def monthly_principal_interest(loan, annual_rate, years):
    """mortgage payment formula: P * r / (1 - (1 + r)^-n)."""
    r = annual_rate / 100 / 12          # monthly interest rate
    n = years * 12                      # number of monthly payments
    if r == 0:
        return loan / n
    return loan * r / (1 - (1 + r) ** -n)


def monthly_housing_cost(price, down_pct, rate, years, tax_rate, insurance_yearly, fha=True):
    """breaks the full monthly payment into its parts."""
    loan = loan_amount(price, down_pct, fha)
    costs = {
        "Principal & Interest": monthly_principal_interest(loan, rate, years),
        "Property Tax": price * tax_rate / 100 / 12,
        "Insurance": insurance_yearly / 12,
        "FHA Mortgage Insurance": loan * FHA_ANNUAL_MIP / 12 if fha else 0,
    }
    costs["Total"] = sum(costs.values())
    return costs
