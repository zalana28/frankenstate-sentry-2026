"""Run with python3 -B -m unittest sentinel.test_preflight -v."""

from copy import deepcopy
import unittest
from unittest.mock import Mock

if __package__:
    from .preflight import prepare_prompt
else:
    from preflight import prepare_prompt


def stock(value, revision):
    return dict(tool="stock", value=value, revision=revision)


def approved(value, revision):
    return dict(tool="approved", value=value, revision=revision)


class PreflightTests(unittest.TestCase):
    def test_refresh_once_in_arrival_order_even_if_still_blocked(self):
        for first, second, refresh in (
            (stock(0, 1), approved(True, 4), stock(3, 4)),
            (approved(False, 1), stock(2, 4), approved(True, 4)),
            (stock(0, 1), approved(True, 4), stock(0, 4)),
            (approved(False, 1), stock(2, 4), approved(False, 4)),
        ):
            with self.subTest(first=first, refresh=refresh):
                pair = [first, second]
                original = deepcopy(pair)
                reread = Mock(return_value=refresh)
                result = prepare_prompt(pair, reread)
                reread.assert_called_once_with(first["tool"])
                self.assertEqual(result, [second, refresh])
                self.assertEqual(pair, original)
                self.assertIsNot(result[0], second)
                self.assertIsNot(result[1], refresh)

    def test_no_refresh(self):
        for pair in (
            [stock(0, 2), approved(True, 2)],
            [approved(False, 2), stock(2, 2)],
            [stock(1, 1), approved(True, 2)],
            [approved(True, 1), stock(0, 2)],
            [stock(0, 1), approved(False, 2)],
            [approved(False, 1), stock(0, 2)],
        ):
            with self.subTest(pair=pair):
                original = deepcopy(pair)
                reread = Mock()
                result = prepare_prompt(pair, reread)
                reread.assert_not_called()
                self.assertEqual(result, original)
                self.assertEqual(pair, original)

    def test_invalid_pair_aborts_before_reread(self):
        first, second = stock(0, 1), approved(True, 2)
        for pair in (
            None, [], [first], (first, second), [first, second, first],
            [first, None], [first, {}], [first, dict(second, extra=0)],
            [first, dict(second, tool="other")], [first, stock(1, 2)],
            [second, first], [stock(-1, 1), second], [stock(False, 1), second],
            [stock(0.0, 1), second], [first, approved(1, 2)],
            [stock(0, True), second], [first, approved(True, 2.0)],
        ):
            with self.subTest(pair=pair):
                reread = Mock()
                with self.assertRaises(ValueError):
                    prepare_prompt(pair, reread)
                reread.assert_not_called()

    def test_bad_or_moving_refresh_aborts_without_retry(self):
        for refresh in (None, {}, approved(True, 2), stock(2, 1), stock(2, 3),
                        stock(2, 2.0), stock(False, 2), stock(-1, 2)):
            with self.subTest(refresh=refresh):
                reread = Mock(return_value=refresh)
                with self.assertRaises(ValueError):
                    prepare_prompt([stock(0, 1), approved(True, 2)], reread)
                reread.assert_called_once_with("stock")


if __name__ == "__main__":
    unittest.main()
