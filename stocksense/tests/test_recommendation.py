import unittest
import frappe
from stocksense.recommendation import (
    precompute_matrices,
    get_cached_matrices,
    get_recommendations,
    item_link_query
)

class TestRecommendationSystem(unittest.TestCase):
    def setUp(self):
        # Ensure matrices are precomputed before tests
        precompute_matrices()

    def test_cached_matrices(self):
        pop, co_occ, user_aff = get_cached_matrices()
        
        # Ensure they are dicts
        self.assertIsInstance(pop, dict)
        self.assertIsInstance(co_occ, dict)
        self.assertIsInstance(user_aff, dict)
        
    def test_recommendation_filtering_and_progression(self):
        # 1. Base Customer Recs (No items selected)
        recs_base = get_recommendations(customer="Reliance Digital Ltd", selected_items=[])
        self.assertGreater(len(recs_base["recommendations"]), 0)
        
        # Ensure popularity is working (cold start)
        self.assertGreater(recs_base["recommendations"][0]["score"], 0)
        
        # 2. Recs after Row 1 item added
        first_item = recs_base["recommendations"][0]["item_code"]
        recs_row1 = get_recommendations(customer="Reliance Digital Ltd", selected_items=[first_item])
        
        # Ensure selected_items are filtered out from recommendations!
        rec_codes_row1 = [r["item_code"] for r in recs_row1["recommendations"]]
        self.assertNotIn(first_item, rec_codes_row1, "Selected item was not filtered out from recommendations!")
        
        # 3. Recs after Row 2 item added
        second_item = recs_row1["recommendations"][0]["item_code"]
        recs_row2 = get_recommendations(customer="Reliance Digital Ltd", selected_items=[first_item, second_item])
        
        rec_codes_row2 = [r["item_code"] for r in recs_row2["recommendations"]]
        self.assertNotIn(first_item, rec_codes_row2)
        self.assertNotIn(second_item, rec_codes_row2)

    def test_item_link_query_fallback(self):
        # Test standard search fallback
        results = item_link_query("Item", "Zebra", "name", 0, 20, {})
        # Should return a list or tuple
        self.assertTrue(isinstance(results, (list, tuple)))
        
        # Test recommendation generation (txt is empty)
        results = item_link_query("Item", "", "name", 0, 20, {"customer": "Reliance Digital Ltd"})
        self.assertTrue(isinstance(results, (list, tuple)))
        if len(results) > 0:
            self.assertEqual(len(results[0]), 2) # Should be a 2-tuple [item_code, item_name]

if __name__ == "__main__":
    unittest.main()
