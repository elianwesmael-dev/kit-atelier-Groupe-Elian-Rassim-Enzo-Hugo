import unittest
from backend.quant import read_em_etfs, compute_quantitative_scores

class QuantTests(unittest.TestCase):
    def test_read_em_etfs(self):
        data = read_em_etfs()
        self.assertIsInstance(data, dict)
        self.assertIn("ES", data)
        self.assertIn("EM", data)

    def test_compute_quantitative_scores(self):
        etf_row = {
            "country_code": "ES",
            "country_name": "Espagne",
            "etf_ticker": "EWP",
            "price_local": 32.50,
            "return_1m": 4.2,
            "return_3m": 7.5,
            "return_6m": 12.1,
            "return_12m": 18.5,
            "return_12m_1m": 14.2,
            "dist_mm50": 3.8,
            "dist_mm200": 7.5,
            "annual_volatility": 14.5,
            "max_drawdown": -8.2,
            "gdp_growth": 2.8,
            "inflation_yoy": 2.2,
            "policy_rate": 3.0,
            "real_rate": 0.8,
            "fx_change_1m": 1.2
        }
        gdelt_data = {
            "tone": 1.45,
            "articlesCount": 1240,
            "zScore": 1.2,
            "intensityRatio": 1.3,
            "themeScores": {"politics": 1.8, "centralBank": 1.1, "growth": 1.5},
            "compositeScore": 72.5,
            "signal": "Long",
            "riskLevel": "Faible"
        }
        res = compute_quantitative_scores(etf_row, gdelt_data)
        self.assertIn("momentumScore", res)
        self.assertIn("macroScore", res)
        self.assertIn("geopoScore", res)
        self.assertIn("riskScore", res)
        self.assertIn("compositeScore", res)
        self.assertIn("signal", res)
        self.assertIn("riskLevel", res)
        self.assertEqual(res["signal"], "Long")
        self.assertGreater(res["compositeScore"], 0)
