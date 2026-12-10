# Captain Citation Replay Receipt

A stable document ID tells you **which file** retrieval found. It does not tell you **which revision** a saved answer quoted. This standalone prototype checks exported citations against a small application-owned manifest. It does not call or modify Captain.

## Why test this?

Captain's [August 10, 2026 update](https://docs.captain.dev/changelog/2026-08-10-stable-document-ids) keeps document IDs stable after re-ingestion. Its [November 20, 2026 update](https://docs.captain.dev/changelog/2026-11-20-one-document-id-everywhere) makes the same ID available across search, job status, and listings. The hypothetical use case here is an app that caches an answer for live use and also keeps past answers for explicitly pinned replay. Those two uses need different revision checks. This is a proposed caller-side check, not a claim about a Captain bug or a native feature gap.

## Try it

Use Python 3.9 or newer; no dependencies or network connection.

```sh
python receipt.py demo.json
python -m unittest -v
```

The fixture uses fictional observatory hours. The current FAQ says **7 p.m.** An earlier revision says **5 p.m.**, and a lookalike draft also says 7 p.m.

| Citation | Result | Why |
|---|---|---|
| Current FAQ as live evidence | PASS | Exact file, revision and quoted line match |
| Cached 5 p.m. answer for a live question | BLOCK | Real quote, stale revision |
| Same 5 p.m. quote in an explicit r1 replay | PASS | Matches the requested historical snapshot |
| Current wording, revision not recorded | REVIEW | Wording alone cannot establish revision |
| Correct-looking 7 p.m. quote from a draft | BLOCK | Target identity does not match |

The demo returns exit **1** intentionally: 2 PASS, 2 BLOCK, 1 REVIEW. Exit **0** means all pass; exit **2** means malformed input or unreadable file. BLOCK takes precedence over REVIEW in the aggregate. Use `demo.json` as the input contract: documents record exact paths, current revisions and revision-local source lines; each citation records an expected identity, live or snapshot mode, an optional pinned snapshot, source revision and exact quoted lines starting at a 1-based line number. Receipt lines must match verbatim.

## Boundaries

This verifies consistency only within the supplied export. The manifest, expected identity, and replay mode must come from the application, not the answer being checked. The sample revision labels stand in for immutable revision IDs; the tool does not mint or authenticate IDs. It does not fetch history, establish freshness against live systems, verify answer entailment, repair citations, or validate access rights. A valid quote can still be irrelevant to a user's question.
