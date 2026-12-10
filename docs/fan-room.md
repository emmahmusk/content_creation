# Fan Room

The public route is `/fan-room/`. The experience uses MusicBrainz artist credits, member Current favorites, and the Fan Captain referral challenge. It does not call Spotify or use streaming metrics. The route is available with `DEBUG=False`; the development-only `DEBUG` URL block in `config/urls.py` is only for serving local media files.

## Deploying

Apply the database migrations against the production database:

```sh
python manage.py migrate
```

This creates the persisted artist snapshots, member picks, and Fan Captain challenge tables. The challenge seed is included in the migration. For a populated overview on the default Fan Room page, seed the current-year snapshot after migrating:

```sh
python manage.py collab_clash
```

The command uses the current date by default and stores the result in `CollabArtistSnapshot`, so every web instance can serve the same data. In Render, run it from the service Shell after the first deploy. Artist searches create their own persistent database snapshots on demand. MusicBrainz `429`, `502`, `503`, and `504` responses are retried with backoff; a failed refresh leaves any previously saved snapshot in place, so you can retry later.

Optional licensed portrait enrichment can also run against a database snapshot from Render Shell:

```sh
python manage.py collab_clash_images --name 2026
```

Both commands use MusicBrainz/Wikimedia endpoints with the Kraftaa support email in their User-Agent and do not require API keys. Snapshot refreshes are operator-triggered; the public view does not repeatedly crawl external services for the yearly sample.

## Poll and Fan Captain rules

Current favorites and Fan Captain referrals require signed-in Kraftaa accounts. A captain chooses one artist, then shares a link. A member counts once for that artist after opening the captain link and saving a pick for the same artist. The member can choose any eligible song for that artist; the captain cannot count their own pick. The first captain link followed by a saved pick receives the referral. The three highest mobilization totals lead the challenge, with ties resolved by the earlier captain campaign. Public standings do not expose member identities.

The challenge dates and confirmed reward terms are managed in Django Admin. Do not publish a ticket or other prize until it has been confirmed and the terms are filled in. Portraits are optional and only display when a verified artist match and photo credit are available.

## Evidence and scope

MusicBrainz coverage can be incomplete and credits can be edited. Credited title counts are not certified career totals, streams, sales, or popularity rankings. Current Favorite totals represent Kraftaa member picks, not a representative poll of all music fans.
