from decimal import Decimal

def compute_risk_contributions(weights_rows, etf_returns_rows, n_months=36):
    """
    Calcule la contribution au risque par ETF du fonds sur les n_months derniers mois.
    Seuls les ETF du fonds (rôle fund dans etf_universe.csv) sont pris en compte.
    Filtre par le seuil de 0.0005 en valeur absolue.
    """
    # 1. Identifier les ETF du fonds (rôle fund)
    from pathlib import Path
    import csv
    universe_path = Path(__file__).resolve().parents[1] / "data" / "etf_universe.csv"
    fund_tickers = set()
    ticker_to_country = {}
    if universe_path.exists():
        with universe_path.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                t = row.get("ticker", "").strip()
                c = row.get("country", "").strip()
                role = row.get("role", "").strip()
                if role == "fund":
                    fund_tickers.add(t)
                    ticker_to_country[t] = c

    # 2. Extraire les derniers poids de la stratégie
    latest_weights_date = max((row["date"].strip() for row in weights_rows), default=None)
    latest_weights = {}
    for row in weights_rows:
        if row["date"].strip() == latest_weights_date:
            t = row["ticker"].strip()
            w = Decimal(row["weight"].strip())
            if abs(w) > Decimal("0.0005") and (not fund_tickers or t in fund_tickers):
                latest_weights[t] = w

    if not latest_weights:
        return {"fundVolatility": 0.0, "riskContributions": []}

    # Trier les tickers pour avoir un ordre stable
    tickers = sorted(list(latest_weights.keys()))
    
    # 3. Charger les rendements mensuels des ETF du fonds sur les 36 derniers mois
    returns_by_date = {}
    for row in etf_returns_rows:
        d = row["date"].strip()
        t = row["ticker"].strip()
        if t in tickers:
            r = Decimal(row["return"].strip())
            if d not in returns_by_date:
                returns_by_date[d] = {}
            returns_by_date[d][t] = r

    sorted_dates = sorted(returns_by_date.keys())
    if n_months is not None and len(sorted_dates) > n_months:
        sorted_dates = sorted_dates[-n_months:]

    n = len(sorted_dates)
    if n < 2:
        # Pas assez de mois pour une covariance d'échantillon
        w_vec = [latest_weights[t] for t in tickers]
        # Volatilité nulle ou approchée
        return {"fundVolatility": 0.0, "riskContributions": [{"ticker": t, "country": ticker_to_country.get(t, ""), "weight": float(w), "riskContribution": 0.0, "riskShare": 0.0} for t, w in zip(tickers, w_vec)]}

    # Matrice de rendements par ETF
    returns_matrix = {t: [returns_by_date[d].get(t, Decimal("0")) for d in sorted_dates] for t in tickers}

    # Moyennes par ETF
    means = {}
    for t in tickers:
        vals = returns_matrix[t]
        means[t] = sum(vals, Decimal("0")) / Decimal(n)

    # 4. Covariance d'échantillon mensuelle et annualisée (* 12)
    cov_matrix = {}
    for i, t1 in enumerate(tickers):
        for j, t2 in enumerate(tickers):
            sum_prod = Decimal("0")
            v1 = returns_matrix[t1]
            v2 = returns_matrix[t2]
            m1 = means[t1]
            m2 = means[t2]
            for k in range(n):
                sum_prod += (v1[k] - m1) * (v2[k] - m2)
            cov_val = sum_prod / Decimal(n - 1)
            cov_matrix[(t1, t2)] = cov_val * Decimal("12")  # annualisée

    # 5. Calcul de sigma_p = sqrt(w^T * Sigma * w)
    w_vec = [latest_weights[t] for t in tickers]
    
    # Sigma * w
    sigma_w = {}
    for i, t1 in enumerate(tickers):
        s = Decimal("0")
        for j, t2 in enumerate(tickers):
            s += cov_matrix[(t1, t2)] * latest_weights[t2]
        sigma_w[t1] = s

    # w^T * Sigma * w
    var_p = Decimal("0")
    for i, t1 in enumerate(tickers):
        var_p += latest_weights[t1] * sigma_w[t1]

    if var_p <= 0:
        fund_vol = Decimal("0")
        sigma_p = Decimal("0")
    else:
        # Racine carrée avec la bibliothèque standard (Newton-Raphson ou ** Decimal("0.5"))
        sigma_p = var_p ** Decimal("0.5")
        fund_vol = sigma_p

    # 6. Contribution au risque RC_i = w_i * (Sigma * w)_i / sigma_p
    # Part du risque = RC_i / sigma_p
    risk_contributions = []
    for t in tickers:
        wi = latest_weights[t]
        sw_i = sigma_w[t]
        if sigma_p > 0:
            rc_i = wi * sw_i / sigma_p
            risk_share = rc_i / sigma_p
        else:
            rc_i = Decimal("0")
            risk_share = Decimal("0")

        risk_contributions.append({
            "ticker": t,
            "country": ticker_to_country.get(t, ""),
            "weight": float(wi),
            "riskContribution": float(rc_i),
            "riskShare": float(risk_share),
        })

    return {
        "fundVolatility": float(fund_vol),
        "riskContributions": risk_contributions,
    }
