from copy import deepcopy
import unittest
from puzzle_library.cast_reference_plan_qa import plan


class Tests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(character_id=cid, fictional=True, revision="r1",
                 master_approved=True, master_sha256=h*64) for cid, h in
            [("naran", "a"), ("brother", "b"), ("parent", "c")]
        ]
        self.rows[0].update(angle_sha256="d"*64, angle_approved=True)
        self.pages = [
            dict(page_id="cover", character_ids=["naran"], use_approved_angle=True),
            dict(page_id="p01", character_ids=["naran", "brother"]),
            dict(page_id="p02", character_ids=["brother", "naran"]),
            dict(page_id="p03", character_ids=["naran", "parent"]),
        ]

    def test_repeat_two_and_introduce_third_with_two_slots(self):
        out = plan(self.rows, self.pages)
        self.assertEqual([p["graph_size"] for p in out], [2, 2, 2, 2])
        self.assertEqual(out[1]["slots"][0], out[2]["slots"][1])
        self.assertEqual(out[1]["slots"][1], out[2]["slots"][0])
        self.assertEqual(out[3]["slots"][1]["character_id"], "parent")
        self.assertEqual(out[0]["slots"][1]["kind"], "angle")
        self.assertEqual(out, plan(list(reversed(self.rows)), self.pages))
        self.assertTrue(all(r["scope"] == "qa_no_inference" for r in out))

    def test_three_people_not_silently_truncated(self):
        pages = deepcopy(self.pages)
        pages[-1]["character_ids"].append("brother")
        with self.assertRaisesRegex(ValueError, "overflow"):
            plan(self.rows, pages)

    def test_holds_unknown_unapproved_or_duplicate_reference(self):
        for kind in ("unknown", "unapproved", "duplicate", "unapproved_angle", "dual_angle"):
            r, p = deepcopy(self.rows), deepcopy(self.pages)
            if kind == "unknown":
                p[1]["character_ids"][0] = "not-enrolled"
            elif kind == "unapproved":
                r[1]["master_approved"] = False
            elif kind == "duplicate":
                r[1]["master_sha256"] = r[0]["master_sha256"]
            elif kind == "unapproved_angle":
                r[0]["angle_approved"] = False
            else:
                p[1]["use_approved_angle"] = True
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                plan(r, p)


if __name__ == "__main__":
    unittest.main()
