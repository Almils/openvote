# Methodology

Status: **draft**. To be frozen at code freeze on 12 January 2027 for the Presidential and National Assembly elections (16 January 2027). Any change after freeze is listed under "Change log" with its date and reason.

## What a flag means

A flag means a result sheet needs a closer look. It is not evidence of fraud, and it is never presented as such. Flags describe the document, not a party or a person.

## Figures taken from each Form EC8A

| Field | Meaning |
| --- | --- |
| `registered_voters` | Number of registered voters on the sheet |
| `accredited_voters` | Number of accredited voters on the sheet |
| `party_votes` | Votes recorded for each party |
| `rejected_votes` | Rejected ballots |
| `total_valid_votes` | Total valid votes on the sheet |
| `total_votes_cast` | Total votes cast on the sheet |

A field that cannot be read is recorded as missing, never guessed. A check that needs a missing field is reported as "not run", not as passed or failed.

## Public checks (phase 1)

| Code | Rule | Severity |
| --- | --- | --- |
| OV-1 | `total_votes_cast` is greater than `accredited_voters` | High |
| OV-2 | `accredited_voters` is greater than `registered_voters` | High |
| AR-1 | Sum of `party_votes` is not equal to `total_valid_votes` | Medium |
| AR-2 | `total_valid_votes` plus `rejected_votes` is not equal to `total_votes_cast` | Medium |
| DOC-1 | Sheet unreadable, cropped, or not a Form EC8A (human judgement, two reviewers) | Medium |
| DOC-2 | Stamp or presiding officer signature missing (human judgement, two reviewers) | Medium |
| DOC-3 | The file at the same source changed after it was first seen. A person then compares both images, because re-saving alone changes a file | High |
| TM-1 | Upload time far later than other sheets in the same ward, using INEC's upload time only, never our own fetch time | Low |

All arithmetic checks use exact comparison. There is no tolerance, because the figures on a sheet are whole numbers written by the presiding officer.

## Internal indicators (not published per polling unit)

Turnout far from the ward pattern, or one party with almost all votes, happens legitimately in strongholds of every party. Publishing these per polling unit would mislead and could look partisan. They are used only internally and reported in aggregate in the methods report. Benford and last-digit tests are not used, because they are unreliable for polling unit counts this small.

## Change log

- 2026-12-02: first draft.
