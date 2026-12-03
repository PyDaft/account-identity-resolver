# Concept note: account identity resolver

## The problem, in plain terms

Every CRM older than a year holds the same company more than once. A sales rep creates "Acme Tech" from a business card, marketing imports "ACME TECHNOLOGIES PRIVATE LIMITED" from a webinar list, and an enrichment tool adds "Acme Technologies Pvt. Ltd." with a different website format. Each record collects its own activity, its own intent signals and sometimes its own open deal. Pipeline reports double count, routing sends the same account to two reps, and the account score is split three ways.

The usual fixes sit at two ends. Exact matching on name or domain is safe but misses most real duplicates. Machine learning tools such as the `dedupe` library catch far more, but they need training data, extra packages and a willingness to accept a model's judgement on which records to merge. From my perspective, a RevOps team usually wants something in between: rules a person can read, a confidence score with reasons attached to every pair, and a tool that stops and asks when the evidence disagrees.

That last point matters most. A missed duplicate costs a little tidiness. A wrong merge loses history, moves deals to the wrong owner and is painful to undo. So the resolver is built to be conservative where mistakes are expensive.

## How the skill works

**A deterministic engine** (`scripts/resolve_accounts.py`) runs in five steps:

1. **Normalise.** Websites, URLs and email addresses become a registrable domain (`https://www.acmetech.in/contact` becomes `acmetech.in`). Free-mail and shared hosting domains count as no domain at all, because two companies on gmail.com or myshopify.com share nothing. Company names lose legal suffixes, including the Indian forms that many tools ignore (Private Limited, Pvt Ltd, LLP, OPC), plus accents, punctuation and abbreviations.
2. **Block.** Only plausible pairs are compared: records that share a domain, a domain root or the first distinctive word of the name.
3. **Score.** Each pair gets a confidence and a list of reasons, such as "same domain acmetech.in; same normalised name".
4. **Guard.** Some patterns never merge automatically: the same brand on country domains (a parent and its subsidiary), one domain shared by clearly different business units, identical names on unrelated domains, and clusters that would chain several domains together. These go to a review list with the reason they were held.
5. **Cluster.** Confident pairs join into clusters, and the oldest, most complete record becomes the survivor.

**An agent layer** (`SKILL.md`) runs the engine, explains the result and walks the user through the review list one decision at a time. It never merges records in the CRM; it hands over a merge plan.

## What the sample shows

The sample holds 247 synthetic accounts: about 210 distinct companies, 20 seeded duplicate records and a set of traps. The resolver proposes 19 clusters covering all 20 duplicates, including the three Acme variants, "Sharma & Sons" and "Sharma and Sons Pvt Ltd" (no website on either), and "Müller Präzision GmbH" against "Muller Prazision". It holds exactly three pairs for review: a likely parent and subsidiary, two business units sharing a domain, and two unrelated firms called Apex Consulting. It leaves the remaining traps alone: two companies on gmail.com, two shops on myshopify.com, and "Orbit Logistics" against "Orbit Labs".

## Out of scope

- Person (contact) deduplication
- Writing merges into a CRM
- Address matching

## Where it leads

Both observers need one ID per company. The Bowtie Revenue Observer counts deals and stage times per account, and the GTM Telemetry Observer joins product users to CRM accounts to find PQLs. This resolver produces the account key both of them stitch to.
