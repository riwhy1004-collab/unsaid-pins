# UNSAID pins

Weekly Pinterest automation for the UNSAID message oracle deck.

- `pins/`: ready-made "pick a pile" general love reading pins (Mon–Sat) and a deck pin (Sun), with captions in `pins/plan.json`.
- Every Sunday 12:00 KST, GitHub Actions schedules the next 8 days of pins on Pinterest through Buffer (`publish.py`) and writes a report to `reports/` (`metrics.py`).
- `published.json` records what is already scheduled, so a pin is never posted twice.

Settings (repo Settings → Secrets and variables → Actions):
- Secret `BUFFER_API_KEY`
- Buffer org, channel and Pinterest board IDs are set in the workflow file (not secret).
