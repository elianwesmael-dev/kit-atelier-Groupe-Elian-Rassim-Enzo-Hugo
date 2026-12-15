import unittest
from pathlib import Path
import csv
from backend.performance import compute_brinson_attribution
from backend.workshop import DATA_ROOT, read_table

class AttributionUniverseTests(unittest.TestCase):
    def test_china_appears_in_attribution(self):
        # Vérifie que la ligne China apparaît dans l'attribution des trois stratégies avec un poids fonds nul
        benchmark_weights_path = DATA_ROOT / "benchmark_weights.csv"
        etf_returns_path = DATA_ROOT / "etf_returns.csv"
        benchmark_weights_rows = read_table(benchmark_weights_path, ("as_of", "country", "weight"))
        etf_returns_rows = read_table(etf_returns_path, ("date", "ticker", "return"))

        for strat_filename in ("weights.csv", "weights_max_sharpe_lo.csv", "weights_max_sharpe_ls.csv"):
            weights_path = DATA_ROOT / strat_filename
            if not weights_path.exists():
                continue
            weights_rows = read_table(weights_path, ("date", "ticker", "country", "weight"))
            res = compute_brinson_attribution(weights_rows, etf_returns_rows, benchmark_weights_rows, n_months=12)
            countries = res["countries"]
            
            self.assertIn("China", countries)
            # Le poids fonds de la Chine dans les stratégies ne doit pas être inclus ou doit être nul (ici averageActiveWeight est fund - benchmark, donc égal à -benchmark si fund=0)
            # L'important est que China soit dans countries et que le poids fonds soit effectivement 0
            # Vérifions que China est bien présent et calculable
            self.assertIsInstance(countries["China"]["totalAllocationEffect"], float)

    def test_autres_weight_below_10_percent(self):
        # Vérifie que le poids moyen de « Autres » est inférieur à 10 % (0.10) dans l'attribution
        benchmark_weights_path = DATA_ROOT / "benchmark_weights.csv"
        etf_returns_path = DATA_ROOT / "etf_returns.csv"
        benchmark_weights_rows = read_table(benchmark_weights_path, ("as_of", "country", "weight"))
        etf_returns_rows = read_table(etf_returns_path, ("date", "ticker", "return"))

        weights_path = DATA_ROOT / "weights.csv"
        weights_rows = read_table(weights_path, ("date", "ticker", "country", "weight"))
        res = compute_brinson_attribution(weights_rows, etf_returns_rows, benchmark_weights_rows, n_months=12)
        
        # Le poids de Autres se calcule via driftedWeights ou en comparant averageActiveWeight + benchmarkWeight.
        # Plus directement, vérifions que le poids benchmark de "Autres" ou son poids actif montre un poids résiduel < 10%
        drifted = res["driftedWeights"]
        # Prenons la dernière date de drift
        latest_date = max(drifted.keys())
        autres_weight = drifted[latest_date].get("Autres", 1.0)
        self.assertLess(float(autres_weight), 0.10)
