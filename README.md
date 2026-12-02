# OpenVote

OpenVote is a nonpartisan, open-source tool for checking Nigerian election result sheets.

It archives the polling unit result sheets (Form EC8A) that INEC publishes on its Result Viewing Portal (IReV), proves when each sheet was seen and whether it later changed, turns the figures into open data, and flags sheets whose numbers do not add up.

OpenVote does not declare or project winners. Only INEC declares results. A flag means "this document needs a closer look", never "this result was rigged".

## Status

Early development. Phase 1 (archive, proof of integrity, core checks) is being built for the January and February 2027 general elections. See [the plan](docs/PLAN.md).

## Integrity rules

These rules come before any deadline. The full text is in [GOVERNANCE.md](GOVERNANCE.md).

1. Every published figure links to the archived image and its SHA-256 hash.
2. Nothing is overwritten. A change is a new record and the full history is public.
3. The event log is hash-chained, and each day's Merkle root is timestamped outside our control.
4. Sheets are assigned at random and keyed twice, blind. Error rates are published.
5. No party colours, rankings, projections or "rigged" language. Flags describe documents, never parties or people.
6. Every check runs the same way for every party and every state.
7. Check definitions are published in [METHODOLOGY.md](METHODOLOGY.md) and frozen before election day.
8. Signed commits, protected main branch, two-person review.
9. Public corrections within 24 hours.
10. Funders, advisers and their affiliations are disclosed.

## What works today

- A content-addressed image store: every file is stored under its SHA-256 hash, verified on write, and never overwritten.
- An append-only, hash-chained event log. Editing or deleting any past line breaks the chain, and `openvote verify` reports it.
- A Merkle root over the log (RFC 6962 construction) for daily timestamping.
- An archiver that fetches from a list of source URLs, slowly and politely, and records first-seen and changed events.
- The four arithmetic checks from METHODOLOGY.md (OV-1, OV-2, AR-1, AR-2).
- Structured JSON logs for every request and every decision.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest

# Archive every URL listed in a CSV (columns: election_id, pu_code, url)
openvote archive --sources sources.csv --data ./data

# Check that no stored file or log line has been altered
openvote verify --data ./data

# Print the Merkle root of the event log
openvote root --data ./data > root.txt
```

To timestamp a root independently, use the [OpenTimestamps](https://opentimestamps.org) client (`ots stamp root.txt`) and send the same `root.txt` to each partner organisation.

## Source data

The archiver reads a CSV of URLs rather than hard-coding how IReV works. How IReV serves its files must be documented in [docs/IREV_NOTES.md](docs/IREV_NOTES.md) from direct observation, with dates, before any IReV-specific source is written. Requests are rate-limited and identify the project in the User-Agent header.

## Licences

- Code: [MIT](LICENSE)
- Data published by this project: [CC BY 4.0](DATA_LICENSE.md)
- Result sheet images remain public records published by INEC.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Report security issues privately as described in [SECURITY.md](SECURITY.md).
