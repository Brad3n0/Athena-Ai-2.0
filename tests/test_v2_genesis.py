import unittest

from athena.v2_genesis import select_lessons, snapshot


class GenesisTests(unittest.TestCase):
    def test_recovers_old_relevant_lesson_and_bounds_context(self):
        old = {"text": "Verify PowerPoint slide exports before reporting success"}
        items = [old] + [{"text": f"Unrelated guidance {i}"} for i in range(40)]
        result = select_lessons(items, "Fix the PowerPoint exports")
        self.assertEqual(len(result), 25)
        self.assertIs(result[0], old)
        self.assertIs(result[-1], items[-1])
        self.assertEqual(len(items), 41)

    def test_no_match_preserves_recent_behavior(self):
        items = [{"text": f"Lesson {i}"} for i in range(40)]
        self.assertEqual(select_lessons(items, "quantum physics"), items[-25:])
        self.assertEqual(select_lessons(items, ""), items[-25:])
        self.assertEqual(select_lessons(items, "lesson", 0), [])
        self.assertEqual(select_lessons(items, "lesson", 1), items[-1:])

    def test_reserve_bounded_and_no_duplicates(self):
        items = [{"text": f"Python test guidance {i}"} for i in range(60)]
        result = select_lessons(items, "Python test")
        self.assertEqual(len(result), 25)
        self.assertEqual(len({id(x) for x in result}), 25)
        self.assertEqual(sum(x in items[:-25] for x in result), 8)

    def test_snapshot_reports_actual_records_only(self):
        data = snapshot([{"text": "Check math", "source": "correction"},
                         {"text": "Use examples", "source": "👍"}],
                        [{"lessons": []}], 900, 6)
        self.assertEqual(data["correction_lessons"], 1)
        self.assertEqual(data["positive_feedback"], 1)
        self.assertEqual(data["negative_feedback"], 0)
        self.assertEqual(data["knowledge_entries"], 900)
        self.assertEqual(data["recent"][0]["text"], "Use examples")
        self.assertNotIn("intelligence_score", data)

    def test_disabled_and_empty(self):
        data = snapshot([], [], 0, 6, False)
        self.assertFalse(data["enabled"])
        self.assertEqual(data["saved_lessons"], 0)
        self.assertEqual(len(data["suggestions"]), 1)
        self.assertEqual(data["recent"], [])


if __name__ == "__main__":
    unittest.main()
