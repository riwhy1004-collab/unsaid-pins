# UNSAID pins

Weekly Pinterest automation for the UNSAID message oracle deck.

- `pins/`: "pick a pile" pins (Mon–Sat, choosing only) and a deck pin (Sun); captions and links in `pins/plan.json`.
- `docs/`: GitHub Pages reveal pages. Each pick-a-pile pin links to `docs/r/<date>.html`, where the three piles are revealed, with a link to the shop.
- Every Sunday 12:00 KST, GitHub Actions schedules the next 8 days of pins on Pinterest through Buffer (`publish.py`) and writes a report to `reports/` (`metrics.py`).
- `published.json` records what is already scheduled, so a pin is never posted twice.

Settings (repo Settings → Secrets and variables → Actions):
- Secret `BUFFER_API_KEY`
- Buffer org, channel and Pinterest board IDs are set in the workflow file (not secret).
