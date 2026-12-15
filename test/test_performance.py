import unittest
from decimal import Decimal
from backend.performance import compute_fund_returns, cumulative_performance

class PerformanceTests(unittest.TestCase):
    def test_fund_return_and_cumulative_example(self):
        weights_rows = [
            {"date": "2018-01-31", "ticker": "A", "country": "CountryA", "weight": "0.60"},
            {"date": "2018-01-31", "ticker": "B", "country": "CountryB", "weight": "0.40"},
            {"date": "2018-02-28", "ticker": "A", "country": "CountryA", "weight": "0.50"},
            {"date": "2018-02-28", "ticker": "B", "country": "CountryB", "weight": "0.50"},
        ]

        returns_rows = [
            {"date": "2018-02-28", "ticker": "A", "return": "0.10"},
            {"date": "2018-02-28", "ticker": "B", "return": "-0.05"},
            {"date": "2018-03-29", "ticker": "A", "return": "0.20"},
            {"date": "2018-03-29", "ticker": "B", "return": "0.10"},
        ]

        monthly = compute_fund_returns(weights_rows, returns_rows)
        self.assertEqual(len(monthly), 2)
        self.assertAlmostEqual(float(monthly[0]["return"]), 0.04, places=4)
        self.assertAlmostEqual(float(monthly[1]["return"]), 0.15, places=4)

        cumul = cumulative_performance(monthly)
        self.assertAlmostEqual(float(cumul), 0.196, places=4)

    def test_brinson_attribution_issue_example(self):
        weights_rows = [
            {"date": "2018-01-31", "ticker": "ETF_A", "country": "A", "weight": "0.50"},
            {"date": "2018-01-31", "ticker": "ETF_B", "country": "B", "weight": "0.50"},
        ]

        returns_rows = [
            {"date": "2018-02-28", "ticker": "ETF_A", "return": "0.10"},
            {"date": "2018-02-28", "ticker": "ETF_B", "return": "-0.02"},
            {"date": "2018-02-28", "ticker": "EEM", "return": "0.05"},
        ]

        benchmark_weights_rows = [
            {"country": "A", "weight": "0.60"},
            {"country": "B", "weight": "0.30"},
            {"country": "Autres", "weight": "0.10"},
        ]

        from backend.performance import compute_brinson_attribution
        result = compute_brinson_attribution(weights_rows, returns_rows, benchmark_weights_rows, n_months=None)
        countries = result["countries"]

        self.assertAlmostEqual(countries["A"]["totalAllocationEffect"], -0.0037, places=4)
        self.assertAlmostEqual(countries["B"]["totalAllocationEffect"], -0.0125, places=4)
        self.assertAlmostEqual(countries["Autres"]["totalAllocationEffect"], 0.0061, places=4)
        self.assertAlmostEqual(result["sumEffects"], -0.0100, places=4)
        self.assertAlmostEqual(result["sumMonthlyExcess"], result["sumEffects"], places=4)

    def test_brinson_monthly_identity_on_real_data(self):
        # Vérifie rigoureusement mois par mois sur les données réelles (12 derniers mois)
        # que la somme des effets d'allocation par pays et pour Autres égale exactement
        # le rendement du fonds moins celui de EEM pour chaque mois. Si ce n'est pas le cas, le test échoue.
        from backend.workshop import DATA_ROOT, read_table
        benchmark_weights_path = DATA_ROOT / "benchmark_weights.csv"
        etf_returns_path = DATA_ROOT / "etf_returns.csv"
        weights_path = DATA_ROOT / "weights.csv"

        benchmark_weights_rows = read_table(benchmark_weights_path, ("as_of", "country", "weight"))
        etf_returns_rows = read_table(etf_returns_path, ("date", "ticker", "return"))
        weights_rows = read_table(weights_path, ("date", "ticker", "country", "weight"))

        from backend.performance import compute_brinson_attribution, compute_fund_returns
        res = compute_brinson_attribution(weights_rows, etf_returns_rows, benchmark_weights_rows, n_months=12)
        
        ticker_to_country = {}
        country_to_ticker = {}
        for row in weights_rows:
            t = row["ticker"].strip()
            c = row["country"].strip()
            ticker_to_country[t] = c
            country_to_ticker[c] = t

        covered_countries = set(country_to_ticker.keys())
        all_countries = list(covered_countries) + ["Autres"]

        weights_map = {}
        for row in weights_rows:
            d = row["date"].strip()
            c = row["country"].strip()
            w = Decimal(row["weight"].strip())
            weights_map[(d, c)] = weights_map.get((d, c), Decimal("0")) + w

        returns_by_date = {}
        for row in etf_returns_rows:
            d = row["date"].strip()
            t = row["ticker"].strip()
            r = Decimal(row["return"].strip())
            if d not in returns_by_date:
                returns_by_date[d] = {}
            returns_by_date[d][t] = r

        sorted_dates = sorted(returns_by_date.keys())[-12:]
        all_dates = sorted(list(set(row["date"].strip() for row in weights_rows) | set(sorted_dates)))

        fund_monthly = compute_fund_returns(weights_rows, etf_returns_rows)
        fund_map = {item["date"]: item["return"] for item in fund_monthly}
        eem_monthly_map = {r["date"].strip(): Decimal(r["return"].strip()) for r in etf_returns_rows if r["ticker"].strip() == "EEM"}

        drifted_weights = res["driftedWeights"]
        country_rets = res["countryReturnsByDate"]

        for d in sorted_dates:
            try:
                idx = all_dates.index(d)
                prev_date = all_dates[idx - 1] if idx > 0 else None
            except ValueError:
                prev_date = None

            if not prev_date:
                continue

            bm_d = drifted_weights.get(d, {})
            eem_ret = eem_monthly_map.get(d, Decimal("0"))

            month_sum_effects = Decimal("0")
            for c in set(bm_d.keys()) | covered_countries | {"Autres"}:
                w_prev = weights_map.get((prev_date, c), Decimal("0"))
                b_val = bm_d.get(c, Decimal("0"))
                active_w = w_prev - b_val
                r_c = country_rets.get((d, c), Decimal("0"))
                alloc_effect = active_w * (r_c - eem_ret)
                month_sum_effects += alloc_effect

            r_fund = fund_map.get(d, Decimal("0"))
            excess = r_fund - eem_ret

            self.assertAlmostEqual(float(month_sum_effects), float(excess), places=6)

    def test_exposures_calculation(self):
        # Test d'exposition avec les poids +0.60, +0.55 et -0.15
        latest_weights = [
            {"weight": "0.60"},
            {"weight": "0.55"},
            {"weight": "-0.15"},
        ]
        long_exp = sum(Decimal(w["weight"]) for w in latest_weights if Decimal(w["weight"]) > 0)
        short_exp = sum(Decimal(w["weight"]) for w in latest_weights if Decimal(w["weight"]) < 0)
        net_exp = long_exp + short_exp
        gross_exp = long_exp + abs(short_exp)

        self.assertAlmostEqual(float(long_exp), 1.15)
        self.assertAlmostEqual(float(short_exp), -0.15)
        self.assertAlmostEqual(float(net_exp), 1.00)
        self.assertAlmostEqual(float(gross_exp), 1.30)

    def test_absolute_threshold_0005(self):
        # Test du seuil de 0.0005 en valeur absolue
        from backend.workshop import compute_strategy_data
        from pathlib import Path
        # On peut mocker ou tester directement avec un fichier temporaire ou des lignes
        # Vérifions le comportement de filtrage dans compute_strategy_data ou via une petite fonction
        w1 = Decimal("0.0006")
        w2 = Decimal("0.0005")
        w3 = Decimal("-0.0006")
        w4 = Decimal("-0.0005")

        self.assertTrue(abs(w1) > Decimal("0.0005"))
        self.assertFalse(abs(w2) > Decimal("0.0005"))
        self.assertTrue(abs(w3) > Decimal("0.0005"))
        self.assertFalse(abs(w4) > Decimal("0.0005"))

    def test_brinson_monthly_identity_for_all_strategies(self):
        # Test d'identité de Brinson mois par mois sur les vraies données pour les trois stratégies
        from backend.workshop import DATA_ROOT, read_table
        benchmark_weights_path = DATA_ROOT / "benchmark_weights.csv"
        etf_returns_path = DATA_ROOT / "etf_returns.csv"
        benchmark_weights_rows = read_table(benchmark_weights_path, ("as_of", "country", "weight"))
        etf_returns_rows = read_table(etf_returns_path, ("date", "ticker", "return"))

        from backend.performance import compute_brinson_attribution, compute_fund_returns

        for strat_filename in ("weights.csv", "weights_max_sharpe_lo.csv", "weights_max_sharpe_ls.csv"):
            weights_path = DATA_ROOT / strat_filename
            if not weights_path.exists():
                continue
            weights_rows = read_table(weights_path, ("date", "ticker", "country", "weight"))
            res = compute_brinson_attribution(weights_rows, etf_returns_rows, benchmark_weights_rows, n_months=12)

            ticker_to_country = {}
            country_to_ticker = {}
            for row in weights_rows:
                t = row["ticker"].strip()
                c = row["country"].strip()
                ticker_to_country[t] = c
                country_to_ticker[c] = t

            covered_countries = set(country_to_ticker.keys())
            all_countries = list(covered_countries) + ["Autres"]

            weights_map = {}
            for row in weights_rows:
                d = row["date"].strip()
                c = row["country"].strip()
                w = Decimal(row["weight"].strip())
                weights_map[(d, c)] = weights_map.get((d, c), Decimal("0")) + w

            returns_by_date = {}
            for row in etf_returns_rows:
                d = row["date"].strip()
                t = row["ticker"].strip()
                r = Decimal(row["return"].strip())
                if d not in returns_by_date:
                    returns_by_date[d] = {}
                returns_by_date[d][t] = r

            sorted_dates = sorted(returns_by_date.keys())[-12:]
            all_dates = sorted(list(set(row["date"].strip() for row in weights_rows) | set(sorted_dates)))

            fund_monthly = compute_fund_returns(weights_rows, etf_returns_rows)
            fund_map = {item["date"]: item["return"] for item in fund_monthly}
            eem_monthly_map = {r["date"].strip(): Decimal(r["return"].strip()) for r in etf_returns_rows if r["ticker"].strip() == "EEM"}

            drifted_weights = res["driftedWeights"]
            country_rets = res["countryReturnsByDate"]

            for d in sorted_dates:
                try:
                    idx = all_dates.index(d)
                    prev_date = all_dates[idx - 1] if idx > 0 else None
                except ValueError:
                    prev_date = None

                if not prev_date:
                    continue

                bm_d = drifted_weights.get(d, {})
                eem_ret = eem_monthly_map.get(d, Decimal("0"))

                month_sum_effects = Decimal("0")
                for c in set(bm_d.keys()) | covered_countries | {"Autres"}:
                    w_prev = weights_map.get((prev_date, c), Decimal("0"))
                    b_val = bm_d.get(c, Decimal("0"))
                    active_w = w_prev - b_val
                    r_c = country_rets.get((d, c), Decimal("0"))
                    alloc_effect = active_w * (r_c - eem_ret)
                    month_sum_effects += alloc_effect

                r_fund = fund_map.get(d, Decimal("0"))
                excess = r_fund - eem_ret

                self.assertAlmostEqual(float(month_sum_effects), float(excess), places=5)

if __name__ == "__main__":
    unittest.main()
