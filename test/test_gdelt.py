import unittest
from backend.gdelt import fetch_gdelt_sentiment, load_fallback

class GdeltTests(unittest.TestCase):
    def test_load_fallback(self):
        fallback = load_fallback()
        self.assertIsInstance(fallback, dict)
        self.assertIn("ES", fallback)
        self.assertIn("EM", fallback)

    def test_fetch_gdelt_sentiment_fallback(self):
        # When offline or fallback used
        data = fetch_gdelt_sentiment("ES")
        self.assertIn("tone", data)
        self.assertIn("articlesCount", data)
        self.assertIn("recentArticles", data)
        self.assertIsInstance(data["articlesCount"], int)
