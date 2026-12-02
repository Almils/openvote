# Contributing

Thank you for helping. Please read GOVERNANCE.md first: the integrity rules apply to code as much as to data.

## Rules for every change

- Work on a branch and open a pull request. Nothing is pushed straight to `main`.
- Every pull request needs approval from a second person.
- Sign your commits (GPG, SSH or S/MIME) and sign off on them (`git commit -s`), confirming you have the right to submit the code.
- Add or update tests. CI must pass.
- Log first, fix second: when fixing a bug, add the log line or test that shows it before changing the behaviour.
- Never commit result data, volunteer data, credentials or `.env` files.

## Changes to checks

Any change to a check in METHODOLOGY.md must update the document, the code and the tests in the same pull request, and add a change log entry with the reason. After a code freeze, check changes need two maintainer approvals.

## Local setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```
