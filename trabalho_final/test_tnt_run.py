import random
import unittest

from tnt_run import (
    area_heuristic,
    play_match,
    random_connected_game,
    search,
    toy_game,
)


class TntRunTests(unittest.TestCase):
    def setUp(self):
        self.game, self.initial = toy_game()

    def test_toy_initial_position(self):
        self.assertEqual(self.initial.remaining, frozenset({"c", "x"}))
        self.assertEqual(self.game.legal_moves(self.initial), ("c", "x"))

    def test_winning_move_eliminates_b(self):
        child = self.game.apply_move(self.initial, "c")
        self.assertTrue(self.game.is_terminal(child))
        self.assertEqual(self.game.winner(child), 0)

    def test_wrong_move_loses_after_b_answers(self):
        after_a = self.game.apply_move(self.initial, "x")
        after_b = self.game.apply_move(after_a, "c")
        self.assertTrue(self.game.is_terminal(after_b))
        self.assertEqual(self.game.winner(after_b), 1)

    def test_exact_search_finds_winning_strategy(self):
        plain = search(self.game, self.initial, prune=False)
        pruned = search(self.game, self.initial, prune=True)
        self.assertEqual(plain.value, 1)
        self.assertEqual(pruned.value, 1)

    def test_area_heuristic_on_toy(self):
        self.assertAlmostEqual(area_heuristic(self.game, self.initial), 1 / 3)

    def test_search_agents_finish_match(self):
        winner = play_match(
            self.game, self.initial, "search", "greedy", depth=4, show=False
        )
        self.assertEqual(winner, 0)

    def test_exact_algorithms_agree_on_small_random_graphs(self):
        rng = random.Random(42)
        for n in range(4, 8):
            game = random_connected_game(rng, n, density=0.3)
            state = game.initial_state("v0", f"v{n - 1}")
            plain = search(game, state, prune=False, order_moves=True)
            pruned = search(game, state, prune=True, order_moves=True)
            self.assertEqual(plain.value, pruned.value)
            self.assertLessEqual(pruned.stats.nodes, plain.stats.nodes)

    def test_illegal_move_is_rejected(self):
        with self.assertRaises(ValueError):
            self.game.apply_move(self.initial, "b")


if __name__ == "__main__":
    unittest.main()
