"""Local tests for the development export only."""
import json
import unittest
from unittest.mock import patch
import prepare_transcript as t


class RedactionTests(unittest.TestCase):
    def test_path_keys_and_collisions(self):
        row = {"world_state": {r"C:\Users\example\a": 1, r"C:\Users\other\a": 2,
                               r"[home redacted]\a": 3}}
        data = t.checked_export([row], [0])
        self.assertNotIn(b"Users", data)
        self.assertEqual(list(json.loads(data)["world_state"].values()), [1, 2, 3])

    def test_nested_keys_and_values(self):
        value = "api_key=" + "x" * 20
        data = t.checked_export([{"rows": [{value: value}]}], [0])
        self.assertNotIn(value.encode(), data)
        self.assertEqual(json.loads(data)["rows"], [{"[secret redacted]": "[secret redacted]"}])

    def test_residual_match_stops_without_disclosing(self):
        with patch.object(t, "clean", lambda obj, stats: obj):
            with self.assertRaises(ValueError) as error:
                t.checked_export([{}, {r"C:\Users\privateuser": 1}], [0])
        self.assertIn("record 2", str(error.exception))
        self.assertNotIn("privateuser", str(error.exception))


if __name__ == "__main__":
    unittest.main()
