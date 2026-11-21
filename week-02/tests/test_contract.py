import copy
import unittest

from notices import is_compatible, load_schema


class TestContract(unittest.TestCase):
    def setUp(self):
        self.v1 = load_schema()

    def test_additive_change_accepted(self):
        v2 = copy.deepcopy(self.v1)
        v2["properties"]["registrar"] = {"type": ["string", "null"]}  # new optional field
        v2["properties"]["notice_type"]["enum"].append("billing")  # new enum value
        self.assertTrue(is_compatible(self.v1, v2))

    def test_breaking_changes_rejected(self):
        removed = copy.deepcopy(self.v1)
        del removed["properties"]["severity"]
        removed["required"].remove("severity")
        new_required = copy.deepcopy(self.v1)
        new_required["properties"]["registrar"] = {"type": "string"}
        new_required["required"].append("registrar")
        narrowed_enum = copy.deepcopy(self.v1)
        narrowed_enum["properties"]["notice_type"]["enum"].remove("dns")
        retyped = copy.deepcopy(self.v1)
        retyped["properties"]["due_date"]["type"] = "integer"
        for bad in (removed, new_required, narrowed_enum, retyped):
            self.assertFalse(is_compatible(self.v1, bad))


if __name__ == "__main__":
    unittest.main()
