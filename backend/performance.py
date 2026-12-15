from decimal import Decimal

def compute_fund_returns(weights_rows, returns_rows):
    """
    weights_rows: liste de dicts (date, ticker, country, weight)
    returns_rows: liste de dicts (date, ticker, return)
    
    Règle : Le rendement du fonds au mois t est la somme des poids datés du mois t-1
    multipliés par les rendements des ETF au mois t.
    """
    weights_map = {}
    for row in weights_rows:
        weights_map[(row["date"].strip(), row["ticker"].strip())] = Decimal(row["weight"].strip())

    returns_by_date = {}
    for row in returns_rows:
        d = row["date"].strip()
        t = row["ticker"].strip()
        r = Decimal(row["return"].strip())
        if d not in returns_by_date:
            returns_by_date[d] = {}
        returns_by_date[d][t] = r

    sorted_dates = sorted(returns_by_date.keys())
    all_dates = sorted(list(set(row["date"].strip() for row in weights_rows) | set(sorted_dates)))

    fund_monthly_returns = []
    
    for i, date in enumerate(sorted_dates):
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

def compute_drifted_benchmark_weights(bm_weights_T, sorted_dates, country_returns_by_date, covered_countries):
    """
    Reconstitue par dérive les poids du benchmark pour chaque date t-1 (ou date de début de mois).
    b_{i, t-1} est proportionnel à b_{i, T} / product_{s=t}^{T} (1 + r_{i, s}), normalisé à 1.
    """
    all_countries = list(covered_countries) + ["Autres"]
    drifted_weights_per_date = {}
    
    n = len(sorted_dates)
    for i in range(n):
        current_date = sorted_dates[i]
        sub_dates = sorted_dates[i:]
        
        unnormalized = {}
        for c in all_countries:
            b_T = bm_weights_T.get(c, Decimal("0"))
            prod_ret = Decimal("1")
            for d in sub_dates:
                r_cs = country_returns_by_date.get((d, c), Decimal("0"))
                prod_ret *= (Decimal("1") + r_cs)
            
            if prod_ret <= 0:
                prod_ret = Decimal("0.0001")
            unnormalized[c] = b_T / prod_ret
            
        sum_unnorm = sum(unnormalized.values(), Decimal("0"))
        if sum_unnorm > 0:
            norm = {c: unnormalized[c] / sum_unnorm for c in all_countries}
        else:
            norm = {c: bm_weights_T.get(c, Decimal("0")) for c in all_countries}
            
        drifted_weights_per_date[current_date] = norm
        
    return drifted_weights_per_date

def compute_brinson_attribution(weights_rows, returns_rows, benchmark_weights_rows, n_months=12):
    """
    Calcule l'attribution de performance de Brinson avec poids benchmark rétrospectifs par dérive
    et rendement de 'Autres' calculé dynamiquement avec les poids et rendements du mois t.
    """
    bm_weights_all = {row["country"].strip(): Decimal(row["weight"].strip()) for row in benchmark_weights_rows}
    
    ticker_to_country = {}
    country_to_ticker = {}
    for row in weights_rows:
        t = row["ticker"].strip()
        c = row["country"].strip()
        ticker_to_country[t] = c
        country_to_ticker[c] = t

    covered_countries = set(country_to_ticker.keys())

    returns_by_date = {}
    for row in returns_rows:
        d = row["date"].strip()
        t = row["ticker"].strip()
        r = Decimal(row["return"].strip())
        if d not in returns_by_date:
            returns_by_date[d] = {}
        returns_by_date[d][t] = r

    sorted_dates = sorted(returns_by_date.keys())
    if n_months is not None and len(sorted_dates) > n_months:
        sorted_dates = sorted_dates[-n_months:]

    sum_covered_bm = sum(bm_weights_all.get(c, Decimal("0")) for c in covered_countries)
    b_autres_T = Decimal("1") - sum_covered_bm
    bm_weights_T = {c: bm_weights_all.get(c, Decimal("0")) for c in covered_countries}
    bm_weights_T["Autres"] = b_autres_T

    # Étape 1 : Rendements bruts des pays couverts par date
    country_returns_by_date = {}
    for d in sorted_dates:
        etf_map = returns_by_date[d]
        for c in covered_countries:
            t = country_to_ticker.get(c)
            country_returns_by_date[(d, c)] = etf_map.get(t, Decimal("0"))

    # Étape 2 : Poids benchmark dérivés par date t
    drifted_weights = compute_drifted_benchmark_weights(bm_weights_T, sorted_dates, country_returns_by_date, covered_countries)

    # Étape 3 : Calcul du rendement de Autres pour chaque mois t en utilisant les poids dérivés du mois t
    all_countries = list(covered_countries) + ["Autres"]
    for d in sorted_dates:
        etf_map = returns_by_date[d]
        eem_ret = etf_map.get("EEM", Decimal("0"))
        bm_d = drifted_weights.get(d, bm_weights_T)
        b_autres_d = bm_d.get("Autres", Decimal("0"))

        sum_weighted_covered = Decimal("0")
        for c in covered_countries:
            r_c = country_returns_by_date.get((d, c), Decimal("0"))
            b_c = bm_d.get(c, Decimal("0"))
            sum_weighted_covered += b_c * r_c

        if b_autres_d > 0:
            r_autres = (eem_ret - sum_weighted_covered) / b_autres_d
        else:
            r_autres = Decimal("0")
        
        country_returns_by_date[(d, "Autres")] = r_autres

    # Étape 4 : Calcul de l'attribution de Brinson
    weights_map = {}
    for row in weights_rows:
        d = row["date"].strip()
        c = row["country"].strip()
        w = Decimal(row["weight"].strip())
        weights_map[(d, c)] = weights_map.get((d, c), Decimal("0")) + w

    all_dates = sorted(list(set(row["date"].strip() for row in weights_rows) | set(sorted_dates)))

    country_allocation_effects = {c: Decimal("0") for c in all_countries}
    all_active_weights = {c: [] for c in all_countries}
    country_monthly_returns = {c: [] for c in all_countries}

    for d in sorted_dates:
        etf_map = returns_by_date[d]
        eem_ret = etf_map.get("EEM", Decimal("0"))
        
        c_rets = {}
        for c in covered_countries:
            c_rets[c] = country_returns_by_date.get((d, c), Decimal("0"))
        c_rets["Autres"] = country_returns_by_date[(d, "Autres")]

        try:
            idx = all_dates.index(d)
            prev_date = all_dates[idx - 1] if idx > 0 else None
        except ValueError:
            prev_date = None

        if not prev_date:
            continue

        bm_d = drifted_weights.get(d, bm_weights_T)

        for c in all_countries:
            w_prev = weights_map.get((prev_date, c), Decimal("0"))
            b_val = bm_d.get(c, Decimal("0"))
            active_w = w_prev - b_val
            all_active_weights[c].append(active_w)

            r_c = c_rets.get(c, Decimal("0"))
            country_monthly_returns[c].append({"date": d, "return": r_c})

            alloc_effect = active_w * (r_c - eem_ret)
            country_allocation_effects[c] += alloc_effect

    results_by_country = {}
    for c in all_countries:
        active_weights_list = all_active_weights[c]
        avg_active_w = sum(active_weights_list, Decimal("0")) / Decimal(len(active_weights_list)) if active_weights_list else Decimal("0")
        
        monthly_rets = country_monthly_returns[c]
        cumul_c = cumulative_performance(monthly_rets) if monthly_rets else Decimal("0")

        results_by_country[c] = {
            "country": c,
            "averageActiveWeight": float(avg_active_w),
            "cumulativeReturn": float(cumul_c),
            "totalAllocationEffect": float(country_allocation_effects[c]),
        }

    sum_effects = sum(item["totalAllocationEffect"] for item in results_by_country.values())

    fund_monthly_all = compute_fund_returns(weights_rows, returns_rows)
    eem_monthly_map = {r["date"].strip(): Decimal(r["return"].strip()) for r in returns_rows if r["ticker"].strip() == "EEM"}
    fund_monthly_map = {item["date"]: item["return"] for item in fund_monthly_all}
    
    sum_monthly_excess = Decimal("0")
    for d in sorted_dates:
        r_f = fund_monthly_map.get(d, Decimal("0"))
        r_eem = eem_monthly_map.get(d, Decimal("0"))
        sum_monthly_excess += (r_f - r_eem)

    return {
        "countries": results_by_country,
        "sumEffects": float(sum_effects),
        "sumMonthlyExcess": float(sum_monthly_excess),
        "nMonths": len(sorted_dates),
        "driftedWeights": drifted_weights,
        "countryReturnsByDate": country_returns_by_date,
    }
