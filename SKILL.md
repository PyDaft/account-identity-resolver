---
name: account-identity-resolver
description: Find duplicate company accounts in a CRM or list export using domain-first, explainable rules. Normalises domains and company names (including Indian and international legal suffixes), scores candidate pairs with stated reasons, holds conflicting evidence for human review, and outputs a merge plan with a survivor per cluster. Use for CRM cleanup, before enrichment or scoring, or whenever someone asks about duplicate accounts.
license: MIT
metadata:
  version: 0.1.0
  author: Abhineet Gupta (PyDaft)
  category: revops
  tags: [deduplication, entity-resolution, crm-hygiene, revops, data-quality]
---

# Account identity resolver

This skill finds the same company recorded more than once and explains every proposed merge in plain words. A deterministic Python script does the matching. Your job is to run it, summarise the result and help the user decide the pairs it deliberately left for a human.

## When to use

- "How many duplicate accounts do we have?"
- "Clean up this account list before we load it into the CRM."
- "Are 'Acme Tech' and 'Acme Technologies Pvt Ltd' the same company?"

Not for contact (person) deduplication; it works on company records.

## Inputs

A CSV with at least `account_id` and `name`. Strongly recommended: `website` or `domain` (an email address works too), `country`, `created_at`. Map other column names with `--col-account-id`, `--col-name`, `--col-website`, `--col-domain`, `--col-country`, `--col-created-at`.

## Run it

```bash
python3 "${CLAUDE_SKILL_DIR:-.}/scripts/resolve_accounts.py" "<accounts.csv>" --out "<out-dir>" \
  [--merge-at 0.9] [--review-at 0.75]
```

## How it decides

1. **Same registrable domain** is the strongest evidence. Free-mail domains (gmail.com and others) and shared hosts (myshopify.com, wixsite.com and others) count as no domain.
2. **Names** are compared after removing legal suffixes (Pvt Ltd, Private Limited, LLP, Inc, LLC, GmbH, Pte Ltd and more), punctuation, accents and `&`, and after expanding abbreviations (Tech, Intl, Mfg).
3. **Guards** send these to review instead of merging:
   - same brand on different country domains (`acme.in` and `acme.com`): possible parent and subsidiary
   - one domain shared by clearly different names (`Vertex Retail` and `Vertex Pharma` on `vertexgroup.com`): business units
   - identical names on different domains: two companies with one name, or a rebrand
   - name-only matches where one name merely contains the other
   - clusters that would chain together more than one domain
4. **Survivor**: the oldest record by `created_at`, then the most complete, then the lowest ID.

## Outputs

- `merge_plan.csv`: cluster, account, survivor flag, confidence and reasons
- `review_pairs.csv`: pairs that need a decision, with type and reasons
- `report.md` and `summary.json`

## What to give the user

1. The duplicate rate and the number of clusters, in one or two sentences.
2. The review pairs as a short list, each with the reason it was held and the question the user needs to answer (for example: "Is Nimbus Cloud India a subsidiary you want as a separate account?").
3. How to apply the plan: most CRMs merge in bulk from a file or through their merge tool; the survivor ID is the record to keep.

Never merge records in a CRM yourself, even if a connector would allow it. Hand over the plan and let the user apply it.

See [references/matching-rules.md](references/matching-rules.md) for the full rule set and how to tune it.
