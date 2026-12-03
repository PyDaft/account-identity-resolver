# Step-by-step guide: find duplicate accounts in your CRM

About 15 minutes the first time. You need Python 3.9 or newer. No packages, no API keys.

## 1. Get the skill

```bash
git clone https://github.com/PyDaft/account-identity-resolver.git
cd account-identity-resolver
```

To use it as an agent skill, copy this folder into `~/.claude/skills/` (Claude Code) or your agent's skills folder.

## 2. Try the sample

```bash
python3 scripts/resolve_accounts.py sample/accounts.csv --out out
```

Expected: `247 accounts · 19 clusters · 20 duplicates (8.1%) · 3 to review`. Compare `out/report.md` with [`sample/output/report.md`](sample/output/report.md).

## 3. Export your accounts

| CRM | Export | Columns to include |
|---|---|---|
| HubSpot | Companies → Export | Record ID, Company name, Company domain name or Website URL, Country/Region, Create date |
| Salesforce | Accounts report → Export (CSV) | Account ID, Account Name, Website, Billing Country, Created Date |
| Zoho CRM | Accounts → Export | Record Id, Account Name, Website, Billing Country, Created Time |
| Pipedrive | Organizations → Export | ID, Name, Website (or a domain field), Country, Organization created |
| Attio | Companies → Export CSV | Record ID, Name, Domains, Primary location, Created at |
| Clay or a sheet | Download as CSV | Whatever identifies the company and its website |

## 4. Run it

If your columns already use the default names (`account_id`, `name`, `website`, `country`, `created_at`):

```bash
python3 scripts/resolve_accounts.py accounts.csv --out out
```

Otherwise map them, for example for a Salesforce export:

```bash
python3 scripts/resolve_accounts.py accounts.csv --out out \
  --col-account-id "Account ID" --col-name "Account Name" --col-website "Website" \
  --col-country "Billing Country" --col-created-at "Created Date"
```

Country can be a two-letter code or a name; the first two letters are compared, so codes work best.

## 5. Review what it held back

Open `out/review_pairs.csv`. Each row says why the pair was not merged:

| Type | The question to answer |
|---|---|
| Possible parent and subsidiary | Do you keep regional entities as separate accounts? Most teams do, with a parent link |
| Same domain, different names | Are these business units of one company, or a reseller using the client's domain? |
| Same name, different domains | Two companies with one name, or a rebrand that changed the domain? |
| Similar names, no domain to confirm | Look up the website; add it to the CRM and rerun |
| Chained match across domains | Split the chain by hand; usually two companies with similar names |

Or ask your agent: *"Run account-identity-resolver on accounts.csv and walk me through the review pairs."* An example answer is in [`sample/output/agent-summary.md`](sample/output/agent-summary.md).

## 6. Apply the merge plan

`out/merge_plan.csv` lists each cluster with one survivor. Keep the survivor and merge the others into it:

- **HubSpot**: merge companies two at a time from the record page, or with a data quality tool that accepts a pair list.
- **Salesforce**: Merge Accounts (up to three at a time), or a bulk tool such as Data Loader with a merge job or a deduplication app.
- **Zoho, Pipedrive, Attio**: their merge actions on the record, or their APIs for bulk work.

Merge in small batches, starting with the highest-confidence clusters, and spot-check a few after each batch.

## 7. Keep it clean

- Rerun monthly, or before every large import.
- Run it on a new list before loading it, together with an export of existing accounts, to catch duplicates before they enter the CRM.
- Fix the source: require a website on account creation and normalise it on entry.

## Tuning

`--merge-at` (default 0.9) and `--review-at` (default 0.75) set the bands. [`references/matching-rules.md`](references/matching-rules.md) explains every score.
