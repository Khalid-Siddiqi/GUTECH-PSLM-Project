"""Tests that need no survey data. Run from the hiespk folder:  python -m unittest discover -s tests -v"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hiespk.specs import (SOURCE_TYPES, crosswalk, list_rounds, load_benchmarks, load_concepts,  # noqa: E402
                          load_parameters, load_round, per_month, recall_rule, references, validate_round)


def part_of_notebook(code):
    """Copied unchanged from Khalid's Work/0_household_master/build_household_master.ipynb (the reference)."""
    group = code // 100
    if group in (112, 113, 114, 116, 117, 122) or 11801 <= code <= 11810 or 11901 <= code <= 11908:
        return "A"
    if group in (111, 115, 121, 561, 1211, 1212, 1213) or 11909 <= code <= 11912 or 110000 <= code < 111000:
        return "B"
    if code // 1000 in (22, 45) or group in (441, 442):
        return "C"
    if (code // 1000 == 51 or group in (522, 911) or 53103 <= code <= 53107 or 54104 <= code <= 54107
            or code in (55101, 55201, 71101, 82101, 123102, 123103)):
        return "E"
    return "D"


PER_MONTH_NOTEBOOK = {"A": 365 / 12 / 14, "B": 1, "C": 1, "D": 1 / 12, "E": 1 / 12}


class ConceptDictionary(unittest.TestCase):
    def test_loads_with_unique_ids_and_required_fields(self):
        concepts = load_concepts()
        self.assertGreater(len(concepts), 50)
        for cid, c in concepts.items():
            for key in ("label", "level", "type", "definition"):
                self.assertTrue(c.get(key), f"{cid} has no {key}")
            self.assertIn(c["level"], {"household", "person", "item"}, cid)

    def test_derived_formulas_use_known_concepts(self):
        concepts = load_concepts()
        for cid, c in concepts.items():
            for token in str(c.get("derived", "")).replace("+", " ").split():
                if "." in token:
                    self.assertIn(token, concepts, f"{cid} derives from unknown concept {token}")


class RoundSpecs(unittest.TestCase):
    def test_every_round_is_valid(self):
        for rid in list_rounds():
            with self.subTest(round=rid):
                self.assertEqual(validate_round(load_round(rid)), [])

    def test_round_id_matches_file_name(self):
        for rid in list_rounds():
            self.assertEqual(load_round(rid)["round"]["id"], rid)

    def test_validator_catches_mistakes(self):
        spec = load_round("hies_2024_25")
        spec["concepts"]["asset.spaceship"] = {"source": "column", "file": "x.dta", "var": "y"}
        spec["concepts"]["asset.car"] = {"source": "item_count", "file": "sec_7.dta"}
        problems = " | ".join(validate_round(spec))
        self.assertIn("asset.spaceship: not in the concept dictionary", problems)
        self.assertIn("asset.car: source 'item_count' needs", problems)

    def test_references_cover_all_source_types_used(self):
        spec = load_round("hies_2024_25")
        used = {s["source"] for s in spec["concepts"].values()}
        self.assertTrue(used <= set(SOURCE_TYPES))
        files = {r.file for r in references(spec)}
        self.assertIn("sec_6a_consum_exp.dta", files)
        self.assertIn("sec_05m1_housingchar.dta", files)


class ConsumptionRecall(unittest.TestCase):
    """The spec's recall rules must classify every item code exactly as the original notebook did."""

    def test_recall_parts_match_notebook_for_every_code(self):
        rules = load_round("hies_2024_25")["modules"]["consumption"]["recall"]
        diffs = [c for c in range(10_000, 200_000) if recall_rule(c, rules)["part"] != part_of_notebook(c)]
        self.assertEqual(diffs[:10], [], f"{len(diffs)} codes classified differently")

    def test_monthly_factors_match_notebook(self):
        rules = load_round("hies_2024_25")["modules"]["consumption"]["recall"]
        for r in rules:
            self.assertAlmostEqual(per_month(r), PER_MONTH_NOTEBOOK[r["part"]], places=12)


class ParametersAndBenchmarks(unittest.TestCase):
    def test_parameters_have_sources(self):
        p = load_parameters()
        self.assertFalse(p.source.isna().any())
        cpi = p[p.parameter == "cpi"].set_index("year").value
        ppp23 = p[(p.parameter == "ppp_private_consumption") & (p.year == 2023)].value.item()
        rs_per_usd = ppp23 * (cpi[2024] + cpi[2025]) / 2 / cpi[2023]
        self.assertAlmostEqual(rs_per_usd, 67.96, places=2)       # the rate used in every Khalid's Work report

    def test_benchmarks_refer_to_known_rounds_and_have_sources(self):
        b = load_benchmarks()
        self.assertTrue(set(b["round"]) <= set(list_rounds()))
        self.assertFalse(b.source.isna().any())


class Crosswalk(unittest.TestCase):
    def test_crosswalk_has_every_concept(self):
        t = crosswalk()
        self.assertEqual(len(t), len(load_concepts()))
        self.assertTrue((t["hies_2024_25"] != "not available").all())


if __name__ == "__main__":
    unittest.main()
