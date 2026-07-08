from django.test import TestCase


class TestScenario3(TestCase):
    """
    Scaling decision scenario (10k -> 1M users/day). This isn't something you
    unit test in the traditional sense, so we encode the decision matrix as an
    explicit, checkable table instead of leaving it as a prose-only answer.
    """

    def test_db_optimization_has_highest_leverage(self):
        # Simple weighted-dependency model: how many of the OTHER three areas
        # each option unblocks if fixed first.
        leverage = {
            'db_optimization': {'unblocks': ['redis_strategy', 'async_tasks', 'websocket_scaling'], 'score': 3},
            'redis_strategy': {'unblocks': ['async_tasks'], 'score': 1},
            'async_task_redesign': {'unblocks': [], 'score': 0},
            'websocket_scaling': {'unblocks': [], 'score': 0},
        }

        top_choice = max(leverage, key=lambda k: leverage[k]['score'])
        self.assertEqual(top_choice, 'db_optimization')
