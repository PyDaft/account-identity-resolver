# PRD: account-identity-resolver

**Status:** Approved for build · **Parent project:** Both observers (identity stitching) · **Decision:** GO · RICE 6.1/10

## Problem

When a RevOps lead looks at pipeline by account, they want each real company to appear once, so activity, intent signals and deals roll up to the right place and nothing is double counted.

CRMs collect the same company under different spellings: "Acme Technologies Pvt. Ltd.", "ACME Tech", "acme.io". Exact-match deduplication misses these. Machine learning tools such as `dedupe` catch them, but they need training, extra packages and trust in a model's judgement. From my perspective, most GTM teams want something in between: a transparent rule set that explains every proposed merge in plain words, and that refuses to merge when the evidence conflicts.

## Users

| Segment | Pain | How they would use it |
|---|---|---|
| RevOps and CRM admins | Duplicate accounts split activity and confuse routing | Quarterly cleanup from an account export |
| GTM engineers | Need clean account keys before enrichment or scoring | Run before loading a list into the CRM |
| Both observers | Need one account ID per company to stitch product and CRM data | Called as a module |

## Scope

### Inputs

- `accounts.csv`: required `account_id`, `name`. Optional: `domain` or `website`, `country`, `owner`, `created_at`. Column names can be remapped with flags.

### Method

1. **Normalise.** Domain: strip scheme, `www.`, paths and ports; lowercase; treat free-mail domains (gmail.com and similar) as empty. Name: Unicode-normalise, lowercase, turn `&` into `and`, drop punctuation, and strip legal suffixes, including Indian forms (Pvt Ltd, Private Limited, LLP, OPC) and international ones (Inc, LLC, Ltd, GmbH, Pte, BV, SA, PLC, Corp).
2. **Block.** Compare only records that share a domain, or share a name key (first significant token) within the same country. This keeps the work close to linear.
3. **Score.** Each pair gets a confidence from 0 to 1 built from domain agreement, name similarity (`difflib` ratio and token overlap) and country agreement. Every score carries its reasons.
4. **Guard.** Different non-empty domains on different country TLDs (acme.in and acme.com) are never auto-merged; they go to review as a possible parent and subsidiary.
5. **Cluster.** Union-find joins high-confidence pairs into clusters. Review pairs stay separate.
6. **Pick a survivor.** The oldest record by `created_at`, else the most complete record.

### Outputs

- `merge_plan.csv`: cluster ID, account ID, survivor flag, confidence and reasons
- `review_pairs.csv`: pairs that need a human decision, with reasons
- `report.md` and `summary.json`: counts, duplicate rate and the largest clusters

### Command

```
python3 scripts/resolve_accounts.py sample/accounts.csv --out out/
```

## Agent behaviour (SKILL.md)

The agent runs the script, reads `summary.json` and the review pairs, and helps the user decide the review cases. It never performs merges in a CRM; it hands over the merge plan.

## Success criteria

- Catches the duplicates seeded into the sample, including suffix variants, `&` and "and", domain-only matches and free-mail traps
- Does not auto-merge the seeded parent and subsidiary pair or two different companies with similar names
- Runs on 10,000 accounts in under ten seconds with the standard library only

## Out of scope

- Contact (person) deduplication
- Writing merges back to a CRM
- Fuzzy address matching

## Risks

| Risk | Mitigation |
|---|---|
| False merges damage trust | Conservative thresholds, a review band, and reasons on every pair |
| Common first words ("Global", "Tech") make blocks too big | Stop-word list for name keys; block size cap with a warning |
| Non-Latin names | Unicode normalisation; documented limitation for scripts without word spaces |
