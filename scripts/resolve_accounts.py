#!/usr/bin/env python3
"""account-identity-resolver

Find duplicate company accounts in a CRM export with transparent rules:
normalise domains and names, compare only plausible pairs, score each pair
with stated reasons, refuse to merge when evidence conflicts, and cluster
the confident matches. Standard library only.

Usage:
    python3 resolve_accounts.py accounts.csv --out out/

Writes merge_plan.csv, review_pairs.csv, report.md and summary.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import datetime
from difflib import SequenceMatcher
from itertools import combinations

__version__ = "0.1.0"

FREE_MAIL = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.in", "hotmail.com", "outlook.com", "live.com",
    "icloud.com", "me.com", "aol.com", "proton.me", "protonmail.com", "rediffmail.com", "zoho.com",
    "yandex.com", "mail.com", "gmx.com",
}
HOSTED = {  # shared platforms: the domain says nothing about the company
    "myshopify.com", "wixsite.com", "wordpress.com", "blogspot.com", "squarespace.com", "webflow.io",
    "linkedin.com", "facebook.com", "instagram.com", "github.io", "notion.site", "carrd.co", "sites.google.com",
}
TWO_LEVEL_SUFFIXES = {
    "co.in", "net.in", "org.in", "firm.in", "gen.in", "ind.in", "co.uk", "org.uk", "ac.uk", "com.au", "net.au",
    "co.jp", "com.sg", "com.my", "co.nz", "com.br", "co.za", "com.mx", "com.cn", "co.id", "com.hk", "co.kr",
}
LEGAL_PHRASES = [
    "private limited", "pvt ltd", "pvt limited", "pte ltd", "co ltd", "sdn bhd", "public limited company",
    "limited liability company", "one person company",
]
LEGAL_TOKENS = {
    "inc", "incorporated", "llc", "ltd", "limited", "pvt", "private", "llp", "opc", "gmbh", "plc", "corp",
    "corporation", "co", "company", "bv", "sa", "ag", "pte", "sdn", "bhd", "srl", "oy", "ab", "nv", "kk", "pty",
}
ABBREVIATIONS = {
    "tech": "technologies", "technology": "technologies", "intl": "international", "svcs": "services",
    "sys": "systems", "mfg": "manufacturing", "solns": "solutions", "soln": "solutions", "mgmt": "management",
    "grp": "group", "ind": "industries", "assoc": "associates", "bros": "brothers",
}
STOP_FIRST = {
    "the", "global", "india", "indian", "group", "technologies", "solutions", "systems", "services",
    "digital", "labs", "ai", "international", "new", "first", "united", "national", "smart",
}


# --------------------------------------------------------------------------- #
# Normalisation
# --------------------------------------------------------------------------- #
def norm_domain(raw: str | None) -> str:
    if not raw:
        return ""
    s = raw.strip().lower()
    if "@" in s:
        s = s.split("@", 1)[1]
    s = re.sub(r"^[a-z]+://", "", s)
    s = s.split("/", 1)[0].split("?", 1)[0].split(":", 1)[0].strip(".")
    if s.startswith("www."):
        s = s[4:]
    if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", s):
        return ""
    reg = registrable(s)
    if reg in FREE_MAIL or reg in HOSTED or s in HOSTED:
        return ""
    return reg


def registrable(host: str) -> str:
    parts = host.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in TWO_LEVEL_SUFFIXES:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def domain_root(reg: str) -> str:
    """'acme' for acme.com, acme.co.in, acme.io."""
    return reg.split(".", 1)[0] if reg else ""


def norm_name(raw: str | None) -> str:
    if not raw:
        return ""
    s = unicodedata.normalize("NFKD", raw)
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    s = s.replace("&", " and ").replace("+", " and ")
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    # drop legal phrases and trailing legal tokens
    for phrase in LEGAL_PHRASES:
        s = re.sub(rf"\b{phrase}\b", " ", s)
    tokens = [ABBREVIATIONS.get(t, t) for t in s.split()]
    while len(tokens) > 1 and tokens[-1] in LEGAL_TOKENS:
        tokens.pop()
    tokens = [t for t in tokens if t not in LEGAL_TOKENS or len(tokens) <= 1]
    return " ".join(tokens)


def name_key(name: str) -> str:
    tokens = name.split()
    for t in tokens:
        if t not in STOP_FIRST and t != "and":
            return t
    return tokens[0] if tokens else ""


def name_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    seq = SequenceMatcher(None, a, b).ratio()
    ta, tb = set(a.split()), set(b.split())
    jacc = len(ta & tb) / len(ta | tb)
    sorted_seq = SequenceMatcher(None, " ".join(sorted(ta)), " ".join(sorted(tb))).ratio()
    # a short name fully contained in a longer one ("acme" in "acme technologies")
    shared_core = (ta & tb) - STOP_FIRST - {"and"}
    contain = 0.88 if (ta < tb or tb < ta) and shared_core else 0.0
    return round(max(seq, jacc, sorted_seq, contain), 3)


# --------------------------------------------------------------------------- #
# Records, pairs and clusters
# --------------------------------------------------------------------------- #
class Account:
    __slots__ = ("id", "raw_name", "name", "domain", "root", "country", "created", "fields_filled", "key")

    def __init__(self, row: dict, cols: dict):
        self.id = (row.get(cols["account_id"]) or "").strip()
        self.raw_name = (row.get(cols["name"]) or "").strip()
        self.name = norm_name(self.raw_name)
        raw_domain = row.get(cols["domain"]) or row.get(cols["website"]) or ""
        self.domain = norm_domain(raw_domain)
        self.root = domain_root(self.domain)
        self.country = (row.get(cols["country"]) or "").strip().upper()[:2]
        self.created = parse_date(row.get(cols["created_at"]))
        self.fields_filled = sum(1 for v in row.values() if v and str(v).strip())
        self.key = name_key(self.name)


def parse_date(v):
    if not v:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(v.strip()[:19], fmt)
        except ValueError:
            continue
    return None


def score_pair(a: Account, b: Account) -> tuple[float, list[str], str]:
    """Return (confidence 0..1, reasons, kind)."""
    sim = name_similarity(a.name, b.name)
    reasons = [f"name similarity {sim:.2f}"]
    if a.name == b.name and a.name:
        reasons[0] = "same normalised name"
    country_conflict = bool(a.country and b.country and a.country != b.country)

    if a.domain and b.domain:
        if a.domain == b.domain:
            reasons.insert(0, f"same domain {a.domain}")
            ta, tb = set(a.name.split()), set(b.name.split())
            only_a, only_b = ta - tb - STOP_FIRST, tb - ta - STOP_FIRST
            if sim < 0.35 or (only_a and only_b):
                reasons.append("names differ: possibly separate business units sharing one domain")
                return 0.8, reasons, "shared_domain"
            conf = 0.9 + 0.1 * sim
            if country_conflict:
                reasons.append(f"countries differ ({a.country}/{b.country})")
                conf = min(conf, 0.85)
            return round(conf, 3), reasons, "domain_match"
        if a.root == b.root:
            reasons.insert(0, f"same brand, different domains ({a.domain} / {b.domain})")
            reasons.append("guard: possible parent and subsidiary, never auto-merged")
            return round(min(0.85, 0.6 + 0.25 * sim), 3), reasons, "parent_subsidiary"
        reasons.insert(0, f"different domains ({a.domain} / {b.domain})")
        if sim >= 0.95:
            reasons.append("guard: identical names on different domains need a human")
            return 0.78, reasons, "domain_conflict"
        return round(min(sim, 0.5), 3), reasons, "domain_conflict"

    one = a.domain or b.domain
    reasons.insert(0, "one record has no usable domain" if one else "neither record has a usable domain")
    conf = sim
    if country_conflict:
        reasons.append(f"countries differ ({a.country}/{b.country})")
        conf *= 0.8
    elif a.country and a.country == b.country:
        reasons.append(f"same country {a.country}")
    return round(conf, 3), reasons, "name_only"


class UnionFind:
    def __init__(self):
        self.parent = {}

    def find(self, x):
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def pick_survivor(members: list[Account]) -> Account:
    def key(acc):
        return (acc.created is None, acc.created or datetime.max, -acc.fields_filled, acc.id)
    return sorted(members, key=key)[0]


def resolve(rows: list[dict], cols: dict, merge_at: float, review_at: float, block_cap: int) -> dict:
    accounts = [Account(r, cols) for r in rows]
    accounts = [a for a in accounts if a.id and (a.name or a.domain)]
    by_id = {a.id: a for a in accounts}

    blocks = defaultdict(set)
    for a in accounts:
        if a.domain:
            blocks["d:" + a.domain].add(a.id)
            blocks["r:" + a.root].add(a.id)
        if a.key:
            blocks["n:" + a.key].add(a.id)
    warnings = []
    pairs = set()
    for bkey, ids in blocks.items():
        if len(ids) > block_cap:
            warnings.append(f"block '{bkey}' has {len(ids)} records; only the first {block_cap} compared")
            ids = set(sorted(ids)[:block_cap])
        pairs.update(tuple(sorted(p)) for p in combinations(ids, 2))

    scored = []
    for x, y in sorted(pairs):
        conf, reasons, kind = score_pair(by_id[x], by_id[y])
        if conf >= review_at:
            scored.append({"a": x, "b": y, "confidence": conf, "reasons": reasons, "kind": kind})

    auto = [p for p in scored if p["confidence"] >= merge_at and p["kind"] in ("domain_match", "name_only")]
    review = [p for p in scored if p not in auto]

    uf = UnionFind()
    for p in auto:
        uf.union(p["a"], p["b"])
    groups = defaultdict(list)
    for p in auto:
        for x in (p["a"], p["b"]):
            if by_id[x] not in groups[uf.find(x)]:
                groups[uf.find(x)].append(by_id[x])

    clusters, conflict_clusters = [], []
    pair_index = {(p["a"], p["b"]): p for p in auto}
    for n, (root, members) in enumerate(sorted(groups.items(), key=lambda kv: kv[0]), start=1):
        domains = {m.domain for m in members if m.domain}
        if len(domains) > 1:  # chained name matches joined different companies: send to review
            conflict_clusters.append([m.id for m in members])
            for (x, y), p in pair_index.items():
                if uf.find(x) == root:
                    review.append({**p, "reasons": p["reasons"] + ["guard: cluster spans several domains"],
                                   "kind": "cluster_conflict"})
            continue
        survivor = pick_survivor(members)
        best = {m.id: 0.0 for m in members}
        why = {m.id: "" for m in members}
        for (x, y), p in pair_index.items():
            if x in best and y in best:
                for z in (x, y):
                    if p["confidence"] > best[z]:
                        best[z], why[z] = p["confidence"], "; ".join(p["reasons"])
        clusters.append({
            "cluster_id": f"C{n:04d}",
            "survivor": survivor.id,
            "members": [{"account_id": m.id, "name": m.raw_name, "domain": m.domain,
                         "survivor": m.id == survivor.id, "confidence": best[m.id], "reasons": why[m.id]}
                        for m in sorted(members, key=lambda m: (m.id != survivor.id, m.id))],
        })

    review.sort(key=lambda p: -p["confidence"])
    dupes = sum(len(c["members"]) - 1 for c in clusters)
    return {
        "tool": "account-identity-resolver",
        "version": __version__,
        "summary": {
            "accounts_read": len(rows),
            "accounts_compared": len(accounts),
            "pairs_compared": len(pairs),
            "clusters": len(clusters),
            "duplicate_records": dupes,
            "duplicate_rate_pct": round(100.0 * dupes / len(accounts), 1) if accounts else 0.0,
            "review_pairs": len(review),
            "review_by_kind": count_by(review, "kind"),
            "thresholds": {"merge_at": merge_at, "review_at": review_at},
            "warnings": warnings,
        },
        "clusters": clusters,
        "review": [{**p, "a_name": by_id[p["a"]].raw_name, "b_name": by_id[p["b"]].raw_name,
                    "a_domain": by_id[p["a"]].domain, "b_domain": by_id[p["b"]].domain} for p in review],
    }


def count_by(items, key):
    out = defaultdict(int)
    for it in items:
        out[it[key]] += 1
    return dict(out)


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #
KIND_TEXT = {
    "shared_domain": "Same domain, different names",
    "parent_subsidiary": "Possible parent and subsidiary",
    "domain_conflict": "Same name, different domains",
    "name_only": "Similar names, no domain to confirm",
    "domain_match": "Same domain, below merge threshold",
    "cluster_conflict": "Chained match across domains",
}


def render(r: dict) -> str:
    s = r["summary"]
    lines = [
        "# Account identity resolution",
        "",
        f"**{s['accounts_compared']}** accounts compared ({s['pairs_compared']:,} candidate pairs). "
        f"Found **{s['clusters']}** duplicate clusters covering **{s['duplicate_records']}** extra records "
        f"(**{s['duplicate_rate_pct']}%** of the file), and **{s['review_pairs']}** pairs that need a human decision.",
        "",
        f"Thresholds: merge at {s['thresholds']['merge_at']}, review from {s['thresholds']['review_at']}.",
        "",
        "## Proposed merges",
        "",
        "| Cluster | Survivor | Merge into it | Why |",
        "|---|---|---|---|",
    ]
    for c in sorted(r["clusters"], key=lambda c: -len(c["members"])):
        surv = next(m for m in c["members"] if m["survivor"])
        others = [m for m in c["members"] if not m["survivor"]]
        lines.append(
            f"| {c['cluster_id']} | {surv['account_id']} · {surv['name']} | "
            + "<br>".join(f"{m['account_id']} · {m['name']} ({m['confidence']:.2f})" for m in others)
            + f" | {others[0]['reasons'] if others else ''} |"
        )
    lines += ["", "## Needs review", "", "| Pair | Confidence | Type | Why |", "|---|---:|---|---|"]
    for p in r["review"]:
        lines.append(
            f"| {p['a']} · {p['a_name']}<br>{p['b']} · {p['b_name']} | {p['confidence']:.2f} | "
            f"{KIND_TEXT.get(p['kind'], p['kind'])} | {'; '.join(p['reasons'])} |"
        )
    if s["warnings"]:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in s["warnings"]]
    lines += [
        "",
        "---",
        "Nothing is merged by this tool. Load merge_plan.csv into your CRM's merge tool after review. "
        f"Generated by account-identity-resolver v{r['version']}.",
        "",
    ]
    return "\n".join(lines)


def write_outputs(r: dict, out: str):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "merge_plan.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["cluster_id", "account_id", "name", "domain", "survivor", "confidence", "reasons"])
        for c in r["clusters"]:
            for m in c["members"]:
                w.writerow([c["cluster_id"], m["account_id"], m["name"], m["domain"],
                            "yes" if m["survivor"] else "no", m["confidence"], m["reasons"]])
    with open(os.path.join(out, "review_pairs.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["account_a", "name_a", "domain_a", "account_b", "name_b", "domain_b", "confidence", "type", "reasons"])
        for p in r["review"]:
            w.writerow([p["a"], p["a_name"], p["a_domain"], p["b"], p["b_name"], p["b_domain"],
                        p["confidence"], p["kind"], "; ".join(p["reasons"])])
    with open(os.path.join(out, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(r, fh, indent=2)
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as fh:
        fh.write(render(r))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Find duplicate company accounts with explainable rules.")
    ap.add_argument("accounts_csv")
    ap.add_argument("--out", default="out")
    ap.add_argument("--merge-at", type=float, default=0.9, help="confidence to propose a merge (default 0.9)")
    ap.add_argument("--review-at", type=float, default=0.75, help="confidence to ask for review (default 0.75)")
    ap.add_argument("--block-cap", type=int, default=400, help="largest block to compare in full")
    for col, default in (("account-id", "account_id"), ("name", "name"), ("domain", "domain"),
                         ("website", "website"), ("country", "country"), ("created-at", "created_at")):
        ap.add_argument(f"--col-{col}", default=default, help=f"column for {col} (default {default})")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    cols = {"account_id": args.col_account_id, "name": args.col_name, "domain": args.col_domain,
            "website": args.col_website, "country": args.col_country, "created_at": args.col_created_at}
    with open(args.accounts_csv, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if not rows or cols["account_id"] not in rows[0] or cols["name"] not in rows[0]:
        print("Need at least account_id and name columns (map them with --col-account-id / --col-name).",
              file=sys.stderr)
        return 2
    r = resolve(rows, cols, args.merge_at, args.review_at, args.block_cap)
    write_outputs(r, args.out)
    if not args.quiet:
        s = r["summary"]
        print(f"{s['accounts_compared']} accounts · {s['clusters']} clusters · {s['duplicate_records']} duplicates "
              f"({s['duplicate_rate_pct']}%) · {s['review_pairs']} to review -> {args.out}/report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
