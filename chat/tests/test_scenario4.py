from django.test import TestCase


class TestScenario4(TestCase):
    """Senior engineer risk-ranking scenario, encoded as an explicit ordering."""

    RISK_RANKING = [
        'blocking_api_calls',
        'missing_db_indexes',
        'poor_exception_handling',
        'bad_query_optimization',
        'no_caching',
    ]

    def test_blocking_calls_rank_highest(self):
        self.assertEqual(self.RISK_RANKING[0], 'blocking_api_calls')

    def test_no_caching_ranks_lowest(self):
        self.assertEqual(self.RISK_RANKING[-1], 'no_caching')

    def test_all_five_risks_present_and_unique(self):
        self.assertEqual(len(self.RISK_RANKING), 5)
        self.assertEqual(len(set(self.RISK_RANKING)), 5)
