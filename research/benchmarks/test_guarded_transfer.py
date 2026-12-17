"""Tests for the offline validation rule, not production activation."""
import unittest

from guarded_transfer import validation_decision


class TestValidationRule(unittest.TestCase):
    def test_equal_models_do_not_pass(self):
        accepted, wins, losses, p, delta = validation_decision([True] * 10, [True] * 10)
        self.assertEqual((accepted, wins, losses, p, delta), (False, 0, 0, 1, 0))

    def test_five_wins_no_losses_accept(self):
        accepted, wins, losses, p, delta = validation_decision([False] * 5 + [True] * 5, [True] * 10)
        self.assertTrue(accepted)
        self.assertEqual((wins, losses, p, delta), (5, 0, 0.03125, 0.5))

    def test_four_wins_do_not_pass(self):
        self.assertFalse(validation_decision([False] * 4 + [True] * 6, [True] * 10)[0])

    def test_any_validation_loss_rejects(self):
        self.assertFalse(validation_decision([False] * 9 + [True], [True] * 9 + [False])[0])

    def test_small_effect_rejects(self):
        self.assertFalse(validation_decision([False] * 5 + [True] * 95, [True] * 100)[0])

    def test_empty_or_misaligned_rejects(self):
        for a, b in (([], []), ([True], [True, False])):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                validation_decision(a, b)
