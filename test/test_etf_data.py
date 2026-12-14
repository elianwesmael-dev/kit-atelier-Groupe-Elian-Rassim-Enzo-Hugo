#!/usr/bin/env python3
"""
Tests unitaires pour vérifier les fichiers CSV d'ETF générés,
en utilisant uniquement la bibliothèque standard de Python (module csv).
"""

import csv
from pathlib import Path
import unittest
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RETURNS_PATH = DATA_DIR / "etf_returns.csv"
WEIGHTS_PATH = DATA_DIR / "weights.csv"


class ETFDataTests(unittest.TestCase):
    def test_etf_returns_file_exists_and_valid(self):
        self.assertTrue(RETURNS_PATH.exists(), "etf_returns.csv doit exister")
        with RETURNS_PATH.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames
            self.assertEqual(headers, ["date", "ticker", "return"])
            
            rows = list(reader)
            self.assertGreater(len(rows), 0, "etf_returns.csv ne doit pas être vide")
            for row in rows:
                self.assertIn("date", row)
                self.assertIn("ticker", row)
                self.assertIn("return", row)
                self.assertTrue(row["date"].strip(), "Date manquante")
                self.assertTrue(row["ticker"].strip(), "Ticker manquant")
                self.assertTrue(row["return"].strip(), "Return manquant")
                float(row["return"])

    def test_weights_file_exists_valid_and_sum_to_one(self):
        self.assertTrue(WEIGHTS_PATH.exists(), "weights.csv doit exister")
        with WEIGHTS_PATH.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames
            self.assertEqual(headers, ["date", "ticker", "country", "weight"])
            
            rows = list(reader)
            self.assertGreater(len(rows), 0, "weights.csv ne doit pas être vide")
            
            weights_by_date = defaultdict(float)
            for row in rows:
                self.assertIn("date", row)
                self.assertIn("ticker", row)
                self.assertIn("country", row)
                self.assertIn("weight", row)
                self.assertTrue(row["date"].strip(), "Date manquante")
                self.assertTrue(row["ticker"].strip(), "Ticker manquant")
                self.assertTrue(row["country"].strip(), "Country manquant")
                self.assertTrue(row["weight"].strip(), "Weight manquant")
                
                w = float(row["weight"])
                # Les poids doivent être en décimal (ex: 0.10 et non 10.00)
                self.assertTrue(0.0 <= w <= 1.0, f"Poids hors bornes décimales : {w}")
                weights_by_date[row["date"]] += w

            # Vérification que la somme des poids à chaque date vaut 1
            for date_str, total_w in weights_by_date.items():
                self.assertAlmostEqual(total_w, 1.0, places=4, msg=f"La somme des poids à la date {date_str} vaut {total_w} au lieu de 1")


if __name__ == "__main__":
    unittest.main()
