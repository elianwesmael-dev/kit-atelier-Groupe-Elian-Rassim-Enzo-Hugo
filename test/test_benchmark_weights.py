import unittest
import os
import csv
from scripts.build_benchmark_weights import build_benchmark_weights

class TestBenchmarkWeights(unittest.TestCase):
    def test_build_and_validate_benchmark_weights(self):
        # Exécuter la construction
        build_benchmark_weights()
        
        output_path = "data/benchmark_weights.csv"
        self.assertTrue(os.path.exists(output_path), "Le fichier benchmark_weights.csv doit être généré.")

        weights = []
        countries = set()
        with open(output_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                countries.add(row["country"])
                weights.append(float(row["weight"]))

        # 1. Vérifier que le nombre de pays est supérieur à 10 (tous les pays iShares equity)
        self.assertGreater(len(countries), 10, "Le benchmark doit contenir plus de 10 pays.")

        # 2. Vérifier que la somme des poids vaut 1.0 (à 1e-5 près)
        total_sum = sum(weights)
        self.assertAlmostEqual(total_sum, 1.0, places=5, msg=f"La somme des poids vaut {total_sum}, attendu 1.0.")

        # 3. Vérifier la présence des 10 pays de data/weights.csv
        expected_countries = {
            'Brazil', 'China', 'India', 'Indonesia', 'Mexico', 
            'Saudi Arabia', 'South Africa', 'South Korea', 'Taiwan', 'Thailand'
        }
        for ec in expected_countries:
            self.assertIn(ec, countries, f"Le pays {ec} issu de weights.csv doit figurer dans benchmark_weights.csv.")

if __name__ == "__main__":
    unittest.main()
