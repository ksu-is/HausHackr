import csv

# ---------------- change these to match your market ----------------
FHA_UPFRONT_MIP = 0.0175   # FHA upfront mortgage insurance: 1.75% of the loan, added to the loan
FHA_ANNUAL_MIP = 0.0055    # FHA annual mortgage insurance: 0.55% of the loan per year, paid monthly
VACANCY_RATE = 0.05        # set aside 5% of rent for months the unit sits empty
REPAIRS_RATE = 0.05        # set aside 5% of rent for small repairs
CAPEX_RATE = 0.05          # set aside 5% of rent for big repairs and replacements (roof, HVAC, etc.)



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
#---------------------------------------------------------------

def get_number(prompt, minimum=0, maximum=None):
    """Keep asking until the user types a valid number in range."""
    while True:
        answer = input(prompt).replace("$", "").replace(",", "").replace("%", "").strip()
        try:
            value = float(answer)
        except ValueError:
            print("  Please enter a number (example: 325000).")
            continue
        if value < minimum or (maximum is not None and value > maximum):
            print(f"  Please enter a number between {minimum} and {maximum}.")
            continue
        return value


def get_yes_no(prompt):
    """Return True for yes, False for no."""
    while True:
        answer = input(prompt).strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("  Please type y or n.")


def get_loan_terms():
    """Ask for the loan settings shared by every property."""
    print("\n--- Loan Terms ---")
    fha = get_yes_no("Using an FHA loan? (y/n): ")
    down_pct = get_number("Down payment % (FHA minimum is 3.5): ", 0, 100)
    rate = get_number("Interest rate % (example: 6.5): ", 0, 25)
    years = int(get_number("Loan length in years (15 or 30): ", 1, 40))
    return {"fha": fha, "down_pct": down_pct, "rate": rate, "years": years}


def get_property():
    """Ask for the details of one duplex."""
    print("\n--- Property Details ---")
    return {
        "address": input("Address or nickname: ").strip() or "Unnamed property",
        "price": get_number("Purchase price: $", 1),
        "rent_a": get_number("Monthly rent for Unit A (the one you rent out): $"),
        "rent_b": get_number("Monthly rent for Unit B (the one you live in): $"),
        "tax_rate": get_number("Property tax rate % (example: 1.1): ", 0, 10),
        "insurance": get_number("Yearly insurance cost: $"),
    }

def reserves(rent):
    """Money to set aside each month for vacancy, repairs and big fixes."""
    return rent * (VACANCY_RATE + REPAIRS_RATE + CAPEX_RATE)


def house_hack_cash_flow(prop, terms):
    """Compare living there (renting one unit) vs. moving out (renting both)."""
    costs = monthly_housing_cost(prop["price"], terms["down_pct"], terms["rate"],
                                 terms["years"], prop["tax_rate"], prop["insurance"], terms["fha"])
    # living in unit b: your tenant's rent offsets your payment
    cost_to_live = costs["Total"] + reserves(prop["rent_a"]) - prop["rent_a"]
    # if you move out later/both units are rented
    total_rent = prop["rent_a"] + prop["rent_b"]
    rental_cash_flow = total_rent - costs["Total"] - reserves(total_rent)
    return costs, cost_to_live, rental_cash_flow

def investment_metrics(prop, terms, rental_cash_flow, closing_costs=0):
    """Cash-on-cash return, cap rate, and the 1% rule (all based on renting both units)."""
    total_rent = prop["rent_a"] + prop["rent_b"]
    cash_invested = prop["price"] * terms["down_pct"] / 100 + closing_costs

    yearly_expenses = (prop["price"] * prop["tax_rate"] / 100 + prop["insurance"]
                       + reserves(total_rent) * 12)
    noi = total_rent * 12 - yearly_expenses

    return {
        "Cash-on-Cash Return %": rental_cash_flow * 12 / cash_invested * 100 if cash_invested else 0,
        "Cap Rate %": noi / prop["price"] * 100,
        "Passes 1% Rule": total_rent >= prop["price"] * 0.01,
    }

#--------------amortization schedule ------------------
def amortization_schedule(prop, terms):
    """Month-by-month table showing how the loan balance drops and equity grows."""
    balance = loan_amount(prop["price"], terms["down_pct"], terms["fha"])
    payment = monthly_principal_interest(balance, terms["rate"], terms["years"])
    monthly_rate = terms["rate"] / 100 / 12
    schedule = []
    for month in range(1, terms["years"] * 12 + 1):
        interest = balance * monthly_rate
        principal = payment - interest
        balance = max(balance - principal, 0)
        schedule.append({
            "Month": month,
            "Payment": round(payment, 2),
            "Interest": round(interest, 2),
            "Principal": round(principal, 2),
            "Balance": round(balance, 2),
            "Equity": round(prop["price"] - balance, 2),   # assumes no appreciation
        })
    return schedule


def save_schedule(schedule, filename="amortization.csv"):
    """Write the schedule to a CSV file you can open in Excel."""
    with open(filename, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=schedule[0].keys())
        writer.writeheader()
        writer.writerows(schedule)
    print(f"\nFull schedule saved to {filename}")


def print_yearly_summary(schedule, every=5):
    """Show balance and equity every few years instead of all 360 months."""
    print(f"\n{'Year':>4} {'Loan Balance':>14} {'Equity':>12}")
    for row in schedule:
        if row["Month"] % (12 * every) == 0:
            print(f"{row['Month'] // 12:>4} ${row['Balance']:>13,.0f} ${row['Equity']:>11,.0f}")
# --------------------------------
    
def analyze_one():
    terms = get_loan_terms()
    prop = get_property()
    costs, cost_to_live, rental_cf = house_hack_cash_flow(prop, terms)
    metrics = investment_metrics(prop, terms, rental_cf)
    print(f"\n===== HausHackr Report: {prop['address']} =====")
    print("Monthly payment breakdown:")
    for item, amount in costs.items():
        print(f"  {item:<24} ${amount:>10,.2f}")

    print(f"\nWhile you live there, your cost each month: ${cost_to_live:,.2f}")
    if cost_to_live <= 0:
        print("  Your tenant covers the whole payment. You live for free!")
    print(f"If you move out and rent both units:        ${rental_cf:,.2f} per month")
    print("\nInvestment numbers (renting both units):")
    print(f"  Cash-on-cash return: {metrics['Cash-on-Cash Return %']:.1f}%")
    print(f"  Cap rate:            {metrics['Cap Rate %']:.1f}%")
    print(f"  1% rule:             {'PASS' if metrics['Passes 1% Rule'] else 'FAIL'}")

    schedule = amortization_schedule(prop, terms)
    print_yearly_summary(schedule, every=5)
    save_schedule(schedule)


def load_listings(filename):
    listings = []
    with open(filename, newline="") as file:
        for row in csv.DictReader(file):
            listings.append({
                "address": row["address"],
                "price": float(row["price"]),
                "rent_a": float(row["rent_unit_a"]),
                "rent_b": float(row["rent_unit_b"]),
                "tax_rate": float(row["tax_rate"]),
                "insurance": float(row["insurance_yearly"]),
            })
    return listings


def compare_listings():
    filename = input("Listings file name (press Enter for listings.csv): ").strip() or "listings.csv"
    try:
        listings = load_listings(filename)
    except FileNotFoundError:
        print(f"Could not find {filename}. Make sure it is in the same folder as this program.")
        return
    except (KeyError, ValueError):
        print("That file is missing a column or has a bad number. Check the headers and values.")
        return

    terms = get_loan_terms()
    results = []
    for prop in listings:
        costs, cost_to_live, rental_cf = house_hack_cash_flow(prop, terms)
        metrics = investment_metrics(prop, terms, rental_cf)
        results.append({
            "Address": prop["address"],
            "Price": prop["price"],
            "Cost to Live": round(cost_to_live, 2),
            "Rental Cash Flow": round(rental_cf, 2),
            "Cash-on-Cash %": round(metrics["Cash-on-Cash Return %"], 1),
            "1% Rule": "PASS" if metrics["Passes 1% Rule"] else "FAIL",
        })

    results.sort(key=lambda r: r["Cost to Live"])   # cheapest to live in comes first
    print(f"\n{'Rank':<5}{'Address':<24}{'Price':>11}{'Cost to Live':>14}{'Rental CF':>12}{'CoC %':>8}{'1%':>6}")
    for rank, r in enumerate(results, start=1):
        print(f"{rank:<5}{r['Address'][:23]:<24} ${r['Price']:>10,.0f} ${r['Cost to Live']:>12,.0f}"
              f" ${r['Rental Cash Flow']:>10,.0f}{r['Cash-on-Cash %']:>8}{r['1% Rule']:>6}")

    with open("comparison_report.csv", "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    print("\nRanking saved to comparison_report.csv")


# ---------------- MAIN MENU ----------------
def main():
    print("Welcome to HausHackr! This tool will help you calculate the monthly housing costs for a duplex.")
    while True:
        print("\n1. Analyze one duplex")
        print("2. Compare listings from a CSV file")
        print("3. Quit")
        choice = input("Choose 1, 2, or 3: ").strip()
        if choice == "1":
            analyze_one()
        elif choice == "2":
            compare_listings()
        elif choice == "3":
            print("Good luck house hacking!")
            break
        else:
            print("Please choose 1, 2, or 3.")

if __name__ == "__main__":
    main()