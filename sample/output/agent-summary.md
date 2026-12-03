# Sample agent answer

*Prompt:* "Run account-identity-resolver on accounts.csv and walk me through what needs my decision."

*What the agent read:* `summary.json` and `review_pairs.csv`.

---

Of 247 accounts, 20 are duplicates of another record (8.1%). They fall into 19 clusters, each with a clear survivor, and every one is backed by either the same website domain or an identical company name once legal suffixes are removed. The largest is Acme Technologies, recorded three times ("Acme Technologies Pvt. Ltd.", "ACME TECHNOLOGIES PRIVATE LIMITED" and "Acme Tech", all on acmetech.in). The merge plan is in `out/merge_plan.csv`.

Three pairs need your decision before anything merges:

| Pair | Why it was held | Your call |
|---|---|---|
| Nimbus Cloud India Pvt Ltd (nimbuscloud.in) and Nimbus Cloud Inc (nimbuscloud.com) | Same brand on country domains: likely a parent and its Indian subsidiary | Keep them separate with a parent link, or merge if you sell to them as one account |
| Vertex Retail and Vertex Pharma (both on vertexgroup.com) | One domain, two clearly different business names | Probably two business units of one group: keep separate and link to a parent |
| Apex Consulting (apexconsulting.co.uk) and Apex Consulting (apex-consulting.com) | Identical names on unrelated domains, one in the UK and one in the US | Most likely two different firms; check the websites before merging |

The tool also left a few look-alikes alone on purpose: two companies whose only contact is a gmail.com address, two Shopify stores, and "Orbit Logistics" against "Orbit Labs".

When you are ready, merge the 19 clusters in the order of the plan, starting with the domain matches, and keep the survivor ID in each.
