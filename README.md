# account-identity-resolver

Merge duplicate CRM accounts with reasons you can read, and never merge the wrong ones.

![Architecture: inputs, deterministic resolver, agent diagnosis, RevOps outputs](assets/architecture.png)

An agent skill with a real engine underneath. It normalises domains and company names (Indian and international legal suffixes included), compares only plausible pairs, scores each one with stated reasons, and **holds conflicting evidence for a human** instead of guessing. The output is a merge plan with one survivor per cluster.

- Standard-library Python, no API keys
- Every proposed merge carries its reasons ("same domain acmetech.in; same normalised name")
- Guards for free-mail domains, shared hosts, parent and subsidiary, shared domains and chained matches
- Never writes to your CRM

## Quick start

```bash
python3 scripts/resolve_accounts.py sample/accounts.csv --out out
```

```
247 accounts · 19 clusters · 20 duplicates (8.1%) · 3 to review -> out/report.md
```

## What the sample report says

From [`sample/output/report.md`](sample/output/report.md):

| Proposed merge | Why |
|---|---|
| ACME TECHNOLOGIES PRIVATE LIMITED ← Acme Technologies Pvt. Ltd., Acme Tech | same domain acmetech.in; same normalised name |
| Sharma and Sons Pvt Ltd ← Sharma & Sons | no domain on either; same normalised name; same country |
| Müller Präzision GmbH ← Muller Prazision | same domain mueller-praezision.de; same normalised name |

| Held for review | Why |
|---|---|
| Nimbus Cloud India Pvt Ltd / Nimbus Cloud Inc | same brand on nimbuscloud.in and nimbuscloud.com: possible parent and subsidiary |
| Vertex Retail / Vertex Pharma | one domain, clearly different names: business units |
| Apex Consulting / Apex Consulting | identical names on unrelated domains |

See the [sample agent answer](sample/output/agent-summary.md) for how an agent walks a user through the review pairs.

## Install as an agent skill

```bash
git clone https://github.com/PyDaft/account-identity-resolver.git ~/.claude/skills/account-identity-resolver
```

For Gemini CLI, Cursor or another agent, clone it into that agent's skills folder or point it at `SKILL.md`.

## Files

| Path | What it is |
|---|---|
| [`SKILL.md`](SKILL.md) | Instructions the agent follows |
| [`CONCEPT.md`](CONCEPT.md) | Explainer: the problem, the method and what is out of scope |
| [`GUIDE.md`](GUIDE.md) | Step-by-step guide: export from your CRM, run, review, merge |
| [`scripts/resolve_accounts.py`](scripts/resolve_accounts.py) | The deterministic engine |
| [`references/matching-rules.md`](references/matching-rules.md) | Every score, guard and tuning option |
| [`sample/`](sample) | Synthetic accounts with seeded duplicates and traps, generator and sample output |
| [`docs/PRD.md`](docs/PRD.md) | The short product requirements doc this was built from |
| [`docs/validation-summary.md`](docs/validation-summary.md) | Why this skill was built, scored with RICE and a pre-mortem alongside its two sister skills |
| [`tools/diagram/`](tools/diagram) | Regenerates `assets/architecture.png` from `assets/architecture.json` |
| [`tests/`](tests) | `python3 -m unittest discover -s tests` |

## Related

One of three code-level GTM skills (sister repos: [speed-to-lead-sla-auditor](https://github.com/PyDaft/speed-to-lead-sla-auditor) · [event-schema-drift](https://github.com/PyDaft/event-schema-drift)); the identity-stitching module for both the Bowtie Revenue Observer and the GTM Telemetry Observer.

## Credits

The diagram is generated with `python3 tools/diagram/render.py assets/architecture.json` (needs Playwright). Tool logos come from [Simple Icons](https://simpleicons.org) (CC0) and are trademarks of their owners, shown only to indicate compatibility; tools without a Simple Icons entry appear as plain letter badges. All sample data is synthetic. MIT licensed. Built by [Abhineet Gupta](https://www.linkedin.com/in/abhineetgupta).
