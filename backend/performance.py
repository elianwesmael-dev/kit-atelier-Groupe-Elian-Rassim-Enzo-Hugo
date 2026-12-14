from decimal import Decimal

def compute_fund_returns(weights_rows, returns_rows):
    """
    weights_rows: liste de dicts (date, ticker, country, weight)
    returns_rows: liste de dicts (date, ticker, return)
    
    Règle : Le rendement du fonds au mois t est la somme des poids datés du mois t-1
    multipliés par les rendements des ETF au mois t.
    """
    # Indexation des poids par (date, ticker)
    weights_map = {}
    for row in weights_rows:
        weights_map[(row["date"].strip(), row["ticker"].strip())] = Decimal(row["weight"].strip())

    # Grouper les rendements par date
    returns_by_date = {}
    for row in returns_rows:
        d = row["date"].strip()
        t = row["ticker"].strip()
        r = Decimal(row["return"].strip())
        if d not in returns_by_date:
            returns_by_date[d] = {}
        returns_by_date[d][t] = r

    # Trouver les dates triées de rendement (mois t)
    sorted_dates = sorted(returns_by_date.keys())
    
    # Pour trouver le mois t-1, on peut lister toutes les dates de poids ou trier les dates uniques
    all_dates = sorted(list(set(row["date"].strip() for row in weights_rows) | set(sorted_dates)))

    fund_monthly_returns = []
    
    for i, date in enumerate(sorted_dates):
        # Trouver la date précédente t-1
        # Si i > 0, la date précédente dans l'ordre chronologique global
        try:
            idx = all_dates.index(date)
            if idx > 0:
                prev_date = all_dates[idx - 1]
            else:
                prev_date = None
        except ValueError:
            prev_date = None

        if not prev_date:
            continue

        month_return = Decimal("0")
        etf_rets = returns_by_date[date]
        for ticker, ret in etf_rets.items():
            w = weights_map.get((prev_date, ticker))
            if w is not None:
                month_return += w * ret

        fund_monthly_returns.append({"date": date, "return": month_return})

    return fund_monthly_returns

def cumulative_performance(monthly_returns):
    cumul = Decimal("1")
    for item in monthly_returns:
        cumul *= (Decimal("1") + item["return"])
    return cumul - Decimal("1")

def annualized_performance(cumulative_perf, n_months):
    if n_months <= 0:
        return Decimal("0")
    # (1 + cumul)**(12 / n_months) - 1
    return (Decimal("1") + cumulative_perf) ** (Decimal("12") / Decimal(n_months)) - Decimal("1")

def trailing_12m_performance(monthly_returns):
    if not monthly_returns:
        return Decimal("0")
    last_12 = monthly_returns[-12:]
    cumul = Decimal("1")
    for item in last_12:
        cumul *= (Decimal("1") + item["return"])
    return cumul - Decimal("1")

def compute_active_weight(fund_weight, benchmark_weight):
    """
    Calcule le poids actif (poids du fonds moins poids benchmark).
    """
    return fund_weight - benchmark_weight
