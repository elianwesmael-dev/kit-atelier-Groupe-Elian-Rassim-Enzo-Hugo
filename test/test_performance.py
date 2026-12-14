import unittest
from decimal import Decimal
from backend.performance import compute_fund_returns, cumulative_performance

class PerformanceTests(unittest.TestCase):
    def test_fund_return_and_cumulative_example(self):
        # Exemple chiffré de l'énoncé :
        # 2 ETF (A et B), 2 mois (t1 au 28/02/2018, t2 au 29/03/2018)
        # Poids au 31/01/2018 (t0) : A = 0.60, B = 0.40
        # Rendements au 28/02/2018 (t1) : A = 0.10, B = -0.05
        # Rendement fonds t1 = (0.60 * 0.10) + (0.40 * -0.05) = 0.06 - 0.02 = 0.04 (4%)
        # Poids au 28/02/2018 (t1) : A = 0.50, B = 0.50
        # Rendements au 29/03/2018 (t2) : A = 0.20, B = 0.10
        # Rendement fonds t2 = (0.50 * 0.20) + (0.50 * 0.10) = 0.10 + 0.05 = 0.15 (15%)
        # Performance cumulée = (1 + 0.04) * (1 + 0.15) - 1 = 1.04 * 1.15 - 1 = 0.196 (19.6%)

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

if __name__ == "__main__":
    unittest.main()
