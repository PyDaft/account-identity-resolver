#!/usr/bin/env python3
"""Generate the synthetic accounts.csv used in the README and tests.

Deterministic (seeded). Every company is invented. About 220 distinct
companies, plus seeded duplicates and traps documented in SEEDED below.
"""
import csv
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
rng = random.Random(11)

FIRST = ["Aarav", "Bluepeak", "Cobalt", "Deltaline", "Emberly", "Fernway", "Granite", "Helios", "Indigo",
         "Juniper", "Kestrel", "Lumen", "Meridian", "Northwind", "Oakridge", "Pinnacle", "Quill", "Riverstone",
         "Saffron", "Tidewater", "Umbra", "Vantage", "Willow", "Xylo", "Yarrow", "Zephyr", "Alder", "Brightline",
         "Cedar", "Dunmore", "Everest", "Falcon", "Garnet", "Harbor", "Ironleaf", "Jasper", "Kinetic", "Larkspur",
         "Monsoon", "Nexa", "Opal", "Prism", "Quarry", "Redwood", "Sable", "Trident", "Upland", "Vireo"]
SECOND = ["Analytics", "Logistics", "Health", "Foods", "Robotics", "Capital", "Retail", "Software", "Energy",
          "Media", "Fintech", "Learning", "Mobility", "Textiles", "Pharma"]
SUFFIX = ["Pvt Ltd", "Private Limited", "Inc", "LLC", "Ltd", "", "", "LLP", "GmbH", "Pte Ltd"]
COUNTRIES = ["IN", "IN", "IN", "US", "US", "GB", "SG", "DE", "AE"]
TLDS = {"IN": [".in", ".co.in", ".com"], "US": [".com", ".io"], "GB": [".co.uk", ".com"], "SG": [".com.sg", ".com"],
        "DE": [".de", ".com"], "AE": [".ae", ".com"]}

SEEDED = [
    # (group, name, website, country) -- groups with the same label are the same company
    ("acme", "Acme Technologies Pvt. Ltd.", "https://www.acmetech.in/", "IN"),
    ("acme", "ACME TECHNOLOGIES PRIVATE LIMITED", "acmetech.in", "IN"),
    ("acme", "Acme Tech", "http://acmetech.in/contact?ref=g2", "IN"),
    ("sharma", "Sharma & Sons", "", "IN"),
    ("sharma", "Sharma and Sons Pvt Ltd", "", "IN"),
    ("zenith", "Zenith Labs", "zenithlabs.com", "US"),
    ("zenith", "Zenith Labs, Inc.", "WWW.ZENITHLABS.COM", "US"),
    ("crm-domain-only", "Kairos Data", "kairosdata.io", "US"),
    ("crm-domain-only", "Kairos Data Systems LLC", "https://kairosdata.io/about", "US"),
    ("muller", "Müller Präzision GmbH", "mueller-praezision.de", "DE"),
    ("muller", "Muller Prazision", "mueller-praezision.de", "DE"),
    # traps: should NOT be auto-merged
    ("trap-freemail-1", "Lotus Interiors", "lotus.interiors@gmail.com", "IN"),
    ("trap-freemail-2", "Banyan Caterers", "banyancaterers@gmail.com", "IN"),
    ("trap-parent", "Nimbus Cloud India Pvt Ltd", "nimbuscloud.in", "IN"),
    ("trap-parent-2", "Nimbus Cloud Inc", "nimbuscloud.com", "US"),
    ("trap-similar-1", "Orbit Logistics", "orbitlogistics.com", "IN"),
    ("trap-similar-2", "Orbit Labs", "orbitlabs.ai", "US"),
    ("trap-shared-1", "Vertex Retail", "vertexgroup.com", "IN"),
    ("trap-shared-2", "Vertex Pharma", "vertexgroup.com", "IN"),
    ("trap-hosted-1", "Chai Point Store", "chaipoint.myshopify.com", "IN"),
    ("trap-hosted-2", "Desi Threads", "desithreads.myshopify.com", "IN"),
    ("trap-samename-1", "Apex Consulting", "apexconsulting.co.uk", "GB"),
    ("trap-samename-2", "Apex Consulting", "apex-consulting.com", "US"),
]


def slug(name):
    return "".join(ch for ch in name.lower() if ch.isalnum())


def main():
    rows, n = [], 0
    used = set()
    while len(used) < 210:
        name = f"{rng.choice(FIRST)} {rng.choice(SECOND)}"
        if name in used:
            continue
        used.add(name)
    for name in sorted(used):
        country = rng.choice(COUNTRIES)
        domain = slug(name) + rng.choice(TLDS[country])
        n += 1
        has_domain = rng.random() > 0.12
        rows.append({
            "account_id": f"A{1000 + n}",
            "name": f"{name} {rng.choice(SUFFIX)}".strip(),
            "website": ("https://www." + domain) if has_domain and rng.random() < 0.5 else (domain if has_domain else ""),
            "country": country,
            "owner": rng.choice(["Ananya", "Rohit", "Meera", "Karan", "Farah", "Vikram"]),
            "created_at": f"2025-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
        })
    # random duplicates of generated companies: re-entered with a different suffix or casing
    for src in rng.sample(rows[:], 14):
        n += 1
        base = " ".join(src["name"].split()[:2])
        variant = rng.choice([base.upper(), base + " " + rng.choice(SUFFIX), base.replace(" ", "  ") + ".", base])
        rows.append({**src, "account_id": f"A{1000 + n}", "name": variant.strip(),
                     "website": src["website"].replace("https://www.", "") if rng.random() < 0.5 else src["website"],
                     "created_at": f"2026-{rng.randint(1, 10):02d}-{rng.randint(1, 28):02d}"})
    for group, name, site, country in SEEDED:
        n += 1
        rows.append({"account_id": f"A{1000 + n}", "name": name, "website": site, "country": country,
                     "owner": rng.choice(["Ananya", "Rohit", "Meera"]),
                     "created_at": f"2026-{rng.randint(1, 10):02d}-{rng.randint(1, 28):02d}"})
    rng.shuffle(rows)
    path = os.path.join(HERE, "accounts.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["account_id", "name", "website", "country", "owner", "created_at"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} accounts to {path}")


if __name__ == "__main__":
    main()
