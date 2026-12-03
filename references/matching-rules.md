# Matching rules

## Scoring

| Evidence | Confidence | Outcome at default thresholds |
|---|---|---|
| Same domain, names compatible | 0.90 + 0.10 × name similarity | Merge |
| Same domain, countries differ | capped at 0.85 | Review |
| Same domain, names clearly different (each has a distinctive word the other lacks, or similarity under 0.35) | 0.80 | Review: shared domain |
| Same brand root on different domains (`acme.in`, `acme.com`) | 0.60 + 0.25 × name similarity, capped at 0.85 | Review: parent and subsidiary |
| Different domains, identical names | 0.78 | Review: same name, different domains |
| Different domains, other names | at most 0.50 | Ignored |
| No usable domain on one or both | name similarity (× 0.8 if countries differ) | Merge at 0.90 or more, review from 0.75 |
| One name fully contains the other (`Acme` in `Acme Logistics`) | 0.88 when no domain confirms it | Review |

Name similarity is the highest of: character similarity, word overlap, sorted-word similarity, and containment. All of it uses Python's `difflib`.

## Normalisation

- **Domain**: lowercase; strip scheme, `www.`, path, query and port; take the part after `@` for emails; reduce to the registrable domain, with two-level suffixes such as `co.in`, `co.uk`, `com.sg` and `com.au` handled.
- **Ignored domains**: free mail (gmail.com, yahoo.com, outlook.com, rediffmail.com and others) and shared hosts (myshopify.com, wixsite.com, wordpress.com, linkedin.com and others). Extend `FREE_MAIL` and `HOSTED` in the script for your market.
- **Name**: Unicode-normalise and drop accents; lowercase; `&` and `+` become `and`; punctuation removed; legal phrases and trailing legal words removed; abbreviations expanded.

Legal forms removed include Private Limited, Pvt Ltd, LLP and OPC (India); Inc, LLC, Corp (US); Ltd, PLC (UK); GmbH, AG (Germany); Pte Ltd (Singapore); Sdn Bhd (Malaysia); BV, NV, SA, SRL, Oy, AB, KK and Pty.

## Blocking

Pairs are compared only when they share a domain, a domain root, or the first distinctive word of the name (skipping words such as "the", "global", "india", "technologies"). This keeps the comparison count close to linear. A block above `--block-cap` (default 400) is truncated and reported as a warning.

## Tuning

| Situation | Change |
|---|---|
| Too many name-only merges you disagree with | Raise `--merge-at` to 0.95 |
| Review list too long | Raise `--review-at` to 0.8 |
| Your CRM uses subsidiaries as separate accounts on purpose | Keep the parent and subsidiary guard; decide per pair |
| Many accounts have only an email domain | Map the email column with `--col-domain`; the script reads the domain after `@` |

## Known limits

- Names in scripts without spaces between words (Chinese, Japanese, Thai) compare poorly; rely on domains there.
- Address matching is out of scope.
- A company that changed its domain after a rebrand appears as "same name, different domains" and needs a human.
