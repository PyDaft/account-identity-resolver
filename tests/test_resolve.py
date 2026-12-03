import csv
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, "..", "sample")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

import resolve_accounts as r  # noqa: E402

COLS = {"account_id": "account_id", "name": "name", "domain": "domain", "website": "website",
        "country": "country", "created_at": "created_at"}


def rows(*items):
    return [{"account_id": i, "name": n, "website": w, "country": c, "created_at": d}
            for i, n, w, c, d in items]


class Normalise(unittest.TestCase):
    def test_domains(self):
        self.assertEqual(r.norm_domain("https://www.Acme.co.in/about?x=1"), "acme.co.in")
        self.assertEqual(r.norm_domain("sales@acme.com"), "acme.com")
        self.assertEqual(r.norm_domain("shop.acme.com:8080"), "acme.com")
        self.assertEqual(r.norm_domain("someone@gmail.com"), "")
        self.assertEqual(r.norm_domain("acme.myshopify.com"), "")
        self.assertEqual(r.norm_domain("not a domain"), "")

    def test_names(self):
        self.assertEqual(r.norm_name("Acme Technologies Pvt. Ltd."), "acme technologies")
        self.assertEqual(r.norm_name("ACME TECHNOLOGIES PRIVATE LIMITED"), "acme technologies")
        self.assertEqual(r.norm_name("Acme Tech"), "acme technologies")
        self.assertEqual(r.norm_name("Sharma & Sons"), r.norm_name("Sharma and Sons Pvt Ltd"))
        self.assertEqual(r.norm_name("Müller Präzision GmbH"), "muller prazision")
        self.assertEqual(r.norm_name("Limited"), "limited")  # a name made only of a legal word survives


class Rules(unittest.TestCase):
    def resolve(self, data):
        return r.resolve(rows(*data), COLS, 0.9, 0.75, 400)

    def test_domain_match_merges(self):
        out = self.resolve([("1", "Kairos Data", "kairosdata.io", "US", "2025-01-01"),
                            ("2", "Kairos Data Systems LLC", "https://kairosdata.io/x", "US", "2026-01-01")])
        self.assertEqual(len(out["clusters"]), 1)
        self.assertEqual(out["clusters"][0]["survivor"], "1")  # oldest wins

    def test_parent_subsidiary_goes_to_review(self):
        out = self.resolve([("1", "Nimbus Cloud India Pvt Ltd", "nimbuscloud.in", "IN", ""),
                            ("2", "Nimbus Cloud Inc", "nimbuscloud.com", "US", "")])
        self.assertEqual(out["clusters"], [])
        self.assertEqual(out["review"][0]["kind"], "parent_subsidiary")

    def test_shared_domain_different_units_go_to_review(self):
        out = self.resolve([("1", "Vertex Retail", "vertexgroup.com", "IN", ""),
                            ("2", "Vertex Pharma", "vertexgroup.com", "IN", "")])
        self.assertEqual(out["clusters"], [])
        self.assertEqual(out["review"][0]["kind"], "shared_domain")

    def test_free_mail_is_not_evidence(self):
        out = self.resolve([("1", "Lotus Interiors", "a@gmail.com", "IN", ""),
                            ("2", "Banyan Caterers", "b@gmail.com", "IN", "")])
        self.assertEqual(out["clusters"], [])
        self.assertEqual(out["review"], [])

    def test_similar_names_different_domains_not_merged(self):
        out = self.resolve([("1", "Orbit Logistics", "orbitlogistics.com", "IN", ""),
                            ("2", "Orbit Labs", "orbitlabs.ai", "US", "")])
        self.assertEqual(out["clusters"], [])

    def test_containment_without_domain_is_review_only(self):
        out = self.resolve([("1", "Acme", "", "IN", ""), ("2", "Acme Logistics", "", "IN", "")])
        self.assertEqual(out["clusters"], [])
        self.assertEqual(len(out["review"]), 1)

    def test_chained_cluster_across_domains_is_blocked(self):
        out = self.resolve([("1", "Helix Foods", "helixfoods.com", "IN", ""),
                            ("2", "Helix Foods", "", "IN", ""),
                            ("3", "Helix Foods", "helix-foods.in", "IN", "")])
        self.assertEqual(out["clusters"], [])
        self.assertTrue(any(p["kind"] == "cluster_conflict" for p in out["review"]))


class Sample(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as out:
            rc = r.main([os.path.join(SAMPLE, "accounts.csv"), "--out", out, "--quiet"])
            self.assertEqual(rc, 0)
            summary = json.load(open(os.path.join(out, "summary.json")))
            plan = list(csv.DictReader(open(os.path.join(out, "merge_plan.csv"))))
        names = {row["name"] for row in plan}
        for expected in ("Acme Tech", "Sharma & Sons", "Muller Prazision", "Kairos Data"):
            self.assertIn(expected, names)
        for trap in ("Vertex Pharma", "Nimbus Cloud Inc", "Orbit Labs", "Lotus Interiors", "Desi Threads"):
            self.assertNotIn(trap, names)
        kinds = {p["kind"] for p in summary["review"]}
        self.assertEqual(kinds, {"parent_subsidiary", "shared_domain", "domain_conflict"})
        self.assertEqual(summary["summary"]["duplicate_records"], 20)


if __name__ == "__main__":
    unittest.main()
