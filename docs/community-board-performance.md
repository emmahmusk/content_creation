# Community board performance

Run `python scripts/profile_routes.py` against a representative local database. It reports warm Django request time, database query count and execution time, and outbound connection count separately. The script uses GET requests and does not submit votes. Compare runs with the same data and environment; a local SQLite result does not predict Render latency.

For browser timing, open the board with `?profile_load=1` and inspect the `Kraftaa load profile` browser console entry. It reports navigation time to first byte, DOM ready, full load, resource count, and the five slowest resource entries. Browser extensions can add their own requests and delay the full load event, so review the resource paths before attributing that time to Kraftaa.

The default board first ranks public pairing keys in the database and hydrates records for at most 24 pairings. Its shared database cache contains only public card summaries. Vote totals and the current member's choice are queried separately. Creating, editing, or deleting an idea clears the card cache; votes need no card-cache invalidation because vote state is not cached. Searches and focused pairing links query current data directly.

On Render, apply `python manage.py migrate` before routing traffic to the new version. The `hub.0029` migration fills persisted pairing keys; `hub.0030` creates the shared database cache table. No Redis service or Celery worker is required. If older public cards lack portraits, run `python manage.py backfill_collaboration_portraits --limit 100` from the Render Shell. Portrait lookup is never part of the board GET request.
