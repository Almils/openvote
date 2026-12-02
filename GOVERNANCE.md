# Governance

OpenVote exists to make election result documents easier to check. It is only useful if people of every political view can trust it. These rules come before any deadline. If the project cannot meet them for an election, it publishes less rather than something weaker.

## Integrity rules

1. **Source first.** Every published figure links to the archived image and its SHA-256 hash.
2. **Nothing is overwritten.** A change is a new record, and the full history is public.
3. **Independent timestamps.** The event log is hash-chained. Each day's Merkle root is timestamped with OpenTimestamps and sent to every partner organisation to keep. A Git commit alone is not proof, because commit dates can be set by hand.
4. **Blind double entry.** Sheets are assigned at random. Two people key each sheet without seeing each other's entry or choosing their sheets. A random 5% of accepted sheets are keyed a third time as an audit. Error rates are published, and so is every raw entry.
5. **No partisan signal.** No party colours, no rankings of parties or candidates, no projections and no "rigged" language. Flags describe documents, never parties or people.
6. **Same rules everywhere.** Every check runs the same way for every party and every state. Nobody chooses by hand where to look.
7. **Method fixed in advance.** Check definitions and thresholds in METHODOLOGY.md are frozen at code freeze before each election. Any later change is logged with the reason.
8. **Code integrity.** Signed commits, a protected main branch, two-person review for every change, and releases anyone can rebuild from the archived images.
9. **Public corrections within 24 hours,** each with a changelog entry.
10. **Full disclosure** of funders, amounts, advisers and their affiliations.

## People

Maintainers, reviewers and advisers must not hold a role in any political party or campaign, and must not campaign publicly while involved. Each person's affiliations are listed in [docs/DISCLOSURES.md](docs/DISCLOSURES.md).

## Funding

OpenVote does not accept money or in-kind support from political parties, candidates, government bodies, or anyone with a stake in an election result. Every funder and amount is listed in docs/DISCLOSURES.md.

## Public statements

Statements say what the data shows and link to the evidence. They do not speculate about intent, name individuals as wrongdoers, or comment on who should have won.

## Decisions

Changes to the methodology or these rules need approval from two maintainers and a public note explaining the reason. Changes after a code freeze are logged in METHODOLOGY.md with the date.
