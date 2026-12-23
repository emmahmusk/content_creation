# Kraftaa

A production-ready Django/DRF foundation for an AI-powered clipping production pipeline built for high-volume content teams. Agencies, professional clippers, creator teams, and growing operators submit one long-form recording, review AI-ranked moments with reasoning, and selectively produce publication-ready clip batches without spending render or generation budget on rejected ideas.

The content engine runs an end-to-end, resumable pipeline: media validation, 16 kHz audio extraction, timestamped speech recognition and clip discovery (Groq by default, with NVIDIA Riva/NIM available as an alternative), human approval/rejection, optional AI-planned B-roll, vertical H.264 renders with restrained captions, hooks, reframing, SRT files, source-derived thumbnails, social/YouTube/newsletter copy, optional cleaned audio, batch export, and quality-review handoff.

## Local setup

### Spotify discovery fallback

The collaboration idea form searches Wikidata for people, brands and shows by default. Both person or brand fields can search YouTube channels; person fields also offer Spotify and Apple Music. The show selector offers Apple Podcasts, Spotify, YouTube and Twitch. A YouTube result represents a channel, which is not proof of a person or business's identity. Set `YOUTUBE_DATA_API_KEY` on the Render web service to enable channel search. Searches use a short-lived cache, and selected channel IDs are saved to retrieve current thumbnails for the receipt. When Wikidata or Apple Podcasts returns no matches or is unavailable, search can fall back to Spotify for people or shows. Apple Music's public artist directory provides names and profile links. For an artist whose Apple ID matches a Wikidata record with a commercially reusable Wikimedia Commons portrait, the form shows that portrait and saves its image URL and credit with the idea for later cards. Artists without a verified reusable portrait keep the initials placeholder. Spotify artwork stays in the short-lived search cache and links back to Spotify rather than being stored permanently in a pitch. Manual name entry remains available.

YouTube channel search uses the YouTube Data API v3 `search.list` endpoint, which returns public results but still requires a Google Cloud API key. Enable YouTube Data API v3 in the Google Cloud project, create an API key restricted to that API and the Render server's outbound IP if a stable IP is available, then set `YOUTUBE_DATA_API_KEY` in both the local `.env` and the Render web service environment. `YOUTUBE_CLIENT_ID` and `YOUTUBE_CLIENT_SECRET` are OAuth credentials for publishing and do not replace this key. Without the key, the form offers a direct YouTube search link and manual name entry; it cannot provide in-form channel results or thumbnails.

Set `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` as server-side environment variables, then set `SPOTIFY_SEARCH_ENABLED=True`. Add all three to the Render web service environment to enable the fallback in production. A Spotify app needs access approved for this production use; the feature stays off if the flag or either credential is missing. No Spotify OAuth redirect URL is needed for this server-side catalog search.

Use Python 3.13. Python 3.14 is not currently supported by the NVIDIA Riva client's pinned gRPC packages on Windows.

1. Create and activate your Python 3.13 virtual environment.
2. Install dependencies: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and adjust its values (a local `.env` is already included for convenience).
4. Run `python manage.py migrate`.
5. Create staff access with `python manage.py createsuperuser`.
6. Start the service with `python manage.py runserver`.

The default local configuration uses `PIPELINE_EXECUTION_MODE=thread`, so processing buttons run jobs in a background thread inside the Django process. Redis and a Celery worker are not required locally; start only `python manage.py runserver`. FFmpeg and FFprobe are used for media processing. YouTube imports use current `yt-dlp` (2026.10.26 or newer) and are enabled by default. Set `YOUTUBE_IMPORTS_ENABLED=False` to disable them. Install Deno (2.3+) on PATH, or Node (22+) with `YOUTUBE_JS_RUNTIME=node`; the Docker image includes Node. The `yt-dlp[default]` dependency supplies the EJS scripts needed for current YouTube extraction.

### Clip distribution pilot

The authenticated `/clipper-marketplace/` route is a lightweight workspace for creators who already have a clipper, teammate, or helper ready to post a finished clip. It lets a creator choose one of their rendered clips, set allowed accounts and platforms, add an attribution line and optional instructions, then approve the plan and record published post links. Briefs and logs are visible only to their creator. This is useful as a private coordination and audit tool, but it is not an open marketplace: it does not find clippers, assign work, transfer clips to them, or handle compensation. The creator coordinates sharing and any payment separately. Revoke an approved plan to stop future posting, then tell participating clippers directly; existing posts remain in the log. No schema changes were needed for the clearer wording or simpler platform selection.

### YouTube connect and publish now

Direct publishing supports YouTube and TikTok. TikTok can receive a creator-approved direct post or a draft sent to the creator's TikTok inbox. TikTok direct posting requires the Content Posting API product, the relevant approved scopes, URL verification, and a successful TikTok app review for public visibility; until TikTok approves the app, direct posts may be restricted to private visibility. YouTube publishing uploads a rendered clip using the YouTube Data API. The YouTube form defaults to **Unlisted**; the user can choose another visibility before publishing.

1. In Google Cloud Console, create/select a project, enable **YouTube Data API v3**, and configure the OAuth consent screen. Create an OAuth client of type **Web application**.
2. Add the exact callback URL `https://YOUR-RENDER-HOST/accounts/youtube/callback/` to the OAuth client's **Authorized redirect URIs**. Use your real custom domain instead if that is the app's canonical URL. Redirect URI matching is exact.
3. Add these Render environment variables (do not commit the client secret or encryption key):

   ```ini
   PIPELINE_EXECUTION_MODE=thread
   YOUTUBE_CLIENT_ID=your-google-oauth-client-id
   YOUTUBE_CLIENT_SECRET=your-google-oauth-client-secret
   YOUTUBE_REDIRECT_URI=https://YOUR-RENDER-HOST/accounts/youtube/callback/
   YOUTUBE_TOKEN_ENCRYPTION_KEY=your-generated-fernet-key
   ```

   Generate the key once with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Keep it backed up and unchanged: replacing it makes already stored YouTube tokens unreadable.
4. Deploy so the new dependencies and migration are applied (`python manage.py migrate` is the release/deploy migration step). In Kraftaa, open **Social profiles → Connect YouTube**, grant consent, then review a rendered clip and choose **Publish to YouTube now**. The upload form defaults to **Unlisted**; change visibility only when you intend to.

OAuth consent screen **Testing** mode is suitable for a private integration check, but Google says test-user authorization expires after seven days for scopes like YouTube upload. Add the authorizing Google account as a test user and expect to reconnect when that authorization expires; move the consent screen to production and complete any Google verification Google requires before offering this broadly. Google requires OAuth for uploading, and `videos.insert` supports resumable media uploads. See [Google's web-server OAuth guide](https://developers.google.com/identity/protocols/oauth2/web-server), [YouTube upload guide](https://developers.google.com/youtube/data/guides/uploading_a_video), and [YouTube API authorization guide](https://developers.google.com/youtube/data/guides/authentication).

### TikTok connect and share

1. In TikTok for Developers, add **Login Kit** and **Content Posting API** to the app. Configure the web OAuth redirect URI exactly as `https://kraftaa.com/accounts/tiktok/callback/` (use the deployed app's canonical HTTPS hostname if it differs). Add and verify `kraftaa.com` under the app's URL properties. TikTok's `PULL_FROM_URL` transfer requires the media URL to be on a verified domain.
2. Request the TikTok scopes `user.info.basic` and `video.upload` for inbox drafts. Request `video.publish` only if direct posting is part of the intended product and the TikTok app has the Content Posting API product enabled. In Render, set `TIKTOK_SCOPES` to the comma-separated scopes currently configured and granted for the app; do not request scopes that are not enabled. A user must reconnect after you change requested scopes.
3. Set these environment variables on the Render web service. Keep the secret and Fernet key in Render's secret settings, never in source control:

   ```ini
   TIKTOK_CLIENT_KEY=your-tiktok-client-key
   TIKTOK_CLIENT_SECRET=your-tiktok-client-secret
   TIKTOK_REDIRECT_URI=https://kraftaa.com/accounts/tiktok/callback/
   TIKTOK_TOKEN_ENCRYPTION_KEY=your-generated-fernet-key
   TIKTOK_SCOPES=user.info.basic,video.upload,video.publish
   TIKTOK_MEDIA_BASE_URL=https://kraftaa.com
   ```

   Generate a separate key for TikTok with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Keep it backed up and unchanged; replacing it makes saved TikTok tokens unreadable. If direct posting is not enabled yet, omit `video.publish` from `TIKTOK_SCOPES`.
4. Deploy and apply migrations with `python manage.py migrate`. In Kraftaa, open **Social profiles → Connect TikTok**. Direct posting asks for fresh creator settings, explicit visibility and posting consent, disclosure choices, and a preview. Inbox draft upload sends the clip to TikTok, where the creator must complete publishing. Use TikTok's sandbox/test user and a demo account for review; TikTok requires the demo to show the actual website, its user interactions, and each requested product/scope. Never show client secrets or access tokens in a screen recording.

TikTok may limit unaudited direct posts to private visibility. A production review is controlled by TikTok and is separate from this integration. See [TikTok Login Kit](https://developers.tiktok.com/docs/en/login-kit-web), [Content Posting API Direct Post](https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post), [Content Posting API Upload](https://developers.tiktok.com/docs/en/content-posting-api-reference-upload-video), and [TikTok sharing UX guidelines](https://developers.tiktok.com/docs/en/content-sharing-guidelines).

The privacy and terms pages use `support@kraftaa.com` for privacy, deletion, and support requests. To change the public address, set `KRAFTAA_SUPPORT_EMAIL` on the Render web service. Once the site is deployed, use `https://kraftaa.com/privacy/` and `https://kraftaa.com/terms/` in Google Auth Platform → Branding.

Thread mode needs no Celery worker, Redis, or Key Value, but uploads run inside a web-service process. If Render restarts that process or a deployment happens mid-upload, the upload may fail and will need to be retried. A dedicated durable worker/scheduler is still the next step for dependable customer publishing. See [Google's current testing-mode expiry guidance](https://support.google.com/cloud/answer/15549945?hl=en).

For production, set `PIPELINE_EXECUTION_MODE=celery`, configure `CELERY_BROKER_URL` with a durable Redis-compatible broker, and run `celery -A config worker -l info`. Do not enable Celery mode without a running broker.

Alternatively, after filling in `.env`, run `docker compose up --build`; the included stack supplies PostgreSQL, Redis, FFmpeg, the Django web process, and a Celery media worker.

Open `http://127.0.0.1:8000/`. Staff manage orders and publish deliverables at `/admin/`; the browsable, versioned API is at `/api/v1/`.

## Architecture

- `accounts`: customer profile and registration.
- `orders`: order intake, source files/links, 24-hour deadline, and activity history.
- `deliverables`: versioned output packages and downloadable files.
- `processing`: resumable pipeline runs, individual stage attempts, timestamped transcripts, clip plans, renders, captions, and thumbnails.
- `music`: rights-safe reference analysis, original AfroFusion song direction, editable lyrics, structured production plans, and export assets.
- `core`: public pages and service health check.
- `config`: environment-led application configuration and API routing.

All customer web views and API querysets are tenant-scoped. Staff can see all orders, update production statuses through the API/admin, and create deliverables. SQLite is the local default; set a PostgreSQL `DATABASE_URL` for deployment. Supabase session-pooler URLs are supported, including URL-escaped credentials and SSL. Uploaded media uses local storage by default; the `STORAGES` setting is the extension point for S3-compatible storage. The app is WSGI/ASGI ready, serves compressed static assets with WhiteNoise, and exposes `/health/` for platform probes.

### Supabase PostgreSQL on Render

In the Render web service environment, set `DATABASE_URL` to the Supabase **Session pooler** connection URI (port `5432`) and replace `[YOUR-PASSWORD]` with the database password from Supabase. Keep this value in Render's secret environment settings; do not commit it or paste the real password into source files. If the password contains URI-reserved characters, URL-encode the password before inserting it into the URI. Supabase pooler hosts automatically use `sslmode=require`; `DB_SSLMODE` can override that setting and `DATABASE_CONN_MAX_AGE` controls Django's persistent connection lifetime. Then deploy and run `python manage.py migrate` once against the configured Supabase database. This creates/updates the schema; it does not copy existing SQLite user data.

## Approval-first production workflow

1. A team creates a production batch and uploads a file or provides an authorized public URL.
2. Kraftaa transcribes the source, discovers the strongest moments, and explains each recommendation.
3. A human approves or rejects moments before costly generation and rendering begins.
4. Approved clips optionally receive AI-selected stock, AI-generated, or hybrid B-roll at minimal, moderate, or aggressive frequency.
5. The finishing pipeline applies B-roll, captions, hooks, reframing, audio, and export polish.
6. The team reviews and downloads a complete publication-ready clip batch.

`No B-roll` is the default and preserves the established rendering path. B-roll planning runs only after approval and is fail-soft: if a stock or generation provider is unavailable, the approved clip still renders from its source footage. `AI-selected` uses licensed Pexels video when configured and can fall back to NVIDIA-generated visuals; `AI-generated` uses NVIDIA visual generation; `Stock + AI-generated` combines both.

## API

Session and Basic authentication are enabled initially. Endpoints include `/api/v1/orders/`, `/api/v1/assets/`, and `/api/v1/deliverables/`. Add token/JWT authentication at the REST framework boundary when a mobile client or external integration needs it.

Processing endpoints are `/api/v1/pipeline-runs/`, `/api/v1/clips/`, and `/api/v1/transcript/`. A failed or queued run can be dispatched with `POST /api/v1/pipeline-runs/{id}/retry/`.

Music Studio endpoints begin at `/api/v1/music-projects/`. Projects expose owner-scoped status and assets; the `direction`, `lyrics`, `progress`, and `retry` actions support the studio workflow without exposing another customer’s sessions.

## NVIDIA configuration

Add the provided key to `NVIDIA_API_KEY` in `.env`. Text generation uses the OpenAI-compatible NVIDIA NIM endpoint and its model is configurable with `NVIDIA_LLM_MODEL`. Transcription uses NVIDIA Riva gRPC; its server, function ID, and language are all environment settings. Optional generated B-roll uses `NVIDIA_IMAGE_API_URL`, `NVIDIA_IMAGE_MODEL`, `NVIDIA_VIDEO_API_URL`, and `NVIDIA_VIDEO_MODEL`; licensed stock discovery uses `PEXELS_API_KEY`. With no key, `PIPELINE_ALLOW_MOCK_AI=True` permits deterministic development output while still exercising the database workflow. Set it to `False` in production so missing credentials fail loudly. Never commit `.env`.

When `AI_PROVIDER=nvidia`, the default ASR is Parakeet TDT 0.6B v2, chosen for punctuation and word timestamps, and the default strategist is NVIDIA Nemotron Nano 9B v2. These model names and endpoint identifiers are configuration, not hard-coded workflow assumptions, so newer NIM endpoints can be swapped without migrations.

Install `requirements-nvidia.txt` instead of the base requirements only when using the NVIDIA/Riva provider. The Groq workflow uses the standard requirements and does not need the Riva gRPC packages.

## Groq clip-finder

The default configuration uses Groq for timestamped Whisper transcription and clip recommendations. Set `groq_api_key` in `.env` or Render; `GROQ_TEXT_MODEL` and `GROQ_TRANSCRIPTION_MODEL` can override the defaults. Groq response telemetry is written to the application logs (Render captures stdout/stderr), including endpoint, model, status, request ID, rate-limit remaining/limit/reset headers, retry-after, and the provider's structured error code/message. Prompts, transcripts, uploaded files, and API keys are never included. Use these fields to distinguish request-per-minute, token-per-minute, daily quota, and malformed-request errors; `GROQ_LOG_LEVEL` defaults to `INFO`. Long transcripts are reviewed in overlapping windows controlled by `GROQ_TRANSCRIPT_WINDOW_CHARS` (default 12000 characters), preserving the end of the recording and ranking non-overlapping candidates across windows. Short provider cooldowns of up to 60 seconds are respected; oversized requests are not retried unchanged. Analysis produces timestamped recommendations and instant previews; the customer approves the moments they want, then **Produce approved clips** creates vertical MP4 clips, matching MP3 audio cuts, movie-style SRT captions, thumbnails, and a downloadable ZIP without repeating transcription or ranking. Use `PIPELINE_EXECUTION_MODE=thread` locally or `celery` with a durable production worker. FFmpeg and FFprobe power final rendering and the local fallback path.

### Cloudinary-first media pipeline

Set the Cloudinary credentials and keep `MEDIA_PIPELINE_PRIMARY=cloudinary`. The source is uploaded once, Cloudinary supplies duration metadata and a compressed 16 kHz/64 kbps MP3 for timestamped STT, and AI-selected ranges receive lazy 9:16 preview URLs immediately. Approved ranges are rendered by FFmpeg for precise captions, thumbnails, audio, and downloadable files. If Cloudinary is unavailable, FFprobe and FFmpeg automatically provide ingest and audio extraction; if local media tools fail, `CLOUDINARY_FALLBACK_ENABLED=True` enables the reverse fallback. `SUBTITLE_FONT_SIZE` and `SUBTITLE_MARGIN_V` control movie-style captions and their lower-middle placement, while `SUBTITLE_MAX_WORDS` controls words displayed at once. Captions are burned from a portrait-sized ASS script so font size and bottom margin use the same 1080×1920 frame as the rendered clip.

### Upload recordings before queuing work

With Cloudinary configured, the new-project page sends recording bytes directly from the browser to Cloudinary in signed chunks. It shows upload progress and cancellation, then submits only a short-lived upload token with the project brief. Cloudinary's API secret stays on the server. The server verifies the completed recording with Cloudinary, checks media type and size, binds it to the signed-in account, and prevents the same upload token being attached to another project. No unsigned upload preset is required.

The project and queued pipeline record are accepted only after storage verification succeeds. Actual processing still starts through the existing project action and credit checks. Failed or cancelled uploads do not queue processing. API clients can request a signature through authenticated `POST /orders/source-upload/` with JSON `filename`, `size`, and `rights_confirmed: true`, upload to the returned endpoint, and send the returned `token` as `cloudinary_upload_token` to `/api/v1/assets/`. They must wait for the final chunk response before submitting the token. Tokens expire after one hour; choose the recording again if the token expires. The server fetches trusted metadata itself and ignores client-supplied asset URLs/IDs.

Multipart API uploads, browsers without direct upload, and source-recovery uploads also store recordings in Cloudinary before creating or restarting work. These fallback transfers pass through the web service and are subject to its request timeouts, so direct browser uploads are preferred for large files. Dispatch guards transfer older local files before sending a Celery job, then delete their local copies after the database commit. A storage error prevents dispatch and keeps an existing source available for retry.

Configure these values on both the Render web service and Celery worker:

```text
CLOUDINARY_CLOUD_NAME=your-cloud-name
CLOUDINARY_API_KEY=your-api-key
CLOUDINARY_API_SECRET=your-api-secret
CLOUDINARY_DIRECT_UPLOADS_ENABLED=True
MEDIA_PIPELINE_PRIMARY=cloudinary
```

Keep `PIPELINE_EXECUTION_MODE=celery` and the same `DATABASE_URL` and `CELERY_BROKER_URL` on both services. The broker receives job identifiers; the worker restores recordings from Cloudinary into its temporary work directory. Cloudinary stores the media and supplies existing transformations; Render still runs the website, worker and FFmpeg production. Cloudinary credentials are mandatory for uploaded-file dispatch in Celery mode. Local thread mode can retain its file-only development fallback when credentials are absent. Upload size must fit both `PUBLIC_MEDIA_MAX_BYTES` and the Cloudinary account's own limits.

Run `python manage.py collectstatic --noinput` and restart web/worker processes when deploying this update. No additional database migration is introduced by the handoff itself. Use `python manage.py cleanup_unclaimed_sources` for a dry run listing the count of abandoned originals older than 24 hours; add `--delete` to remove them. It only considers the app's `recast/source/` originals without a SourceAsset reference, preserving current projects, recent uploads and clip exports. This also covers completed uploads abandoned before project submission. Run this maintenance command regularly on the worker host. Existing YouTube source cleanup and uploaded-original retention remain in place.

Verification: `python manage.py test apps.orders.test_source_handoff` exercises ownership, replay protection, failure handling, API/browser intake and handoff to an empty worker disk. `node --test tests/source-upload.test.cjs` checks browser chunking, form submission, retry and cancellation. Primary reference: [Cloudinary signed and chunked uploads](https://cloudinary.com/documentation/upload_images).

### YouTube URL imports, AI briefs and source cleanup

On the new-project page, paste one YouTube video URL, confirm content rights and click **Suggest with AI** next to the source. This drafts the title, audience/project brief, worthwhile moments, exclusions and brand voice from the public title and description, without claiming to have transcribed the recording. Existing text stays in place unless the user selects **Replace text already entered**. File names and manually entered topics are also supported. The user reviews the draft before creating the project; transcription and clip analysis happen in the normal pipeline, and production still respects the approval/credit gates.

`YOUTUBE_IMPORTS_ENABLED=True` enables URL intake and real imports. The operator command below contacts YouTube for one video's metadata, but does not download media, create orders, reserve credits, run AI, render clips, or publish anything. Substitute a real video URL that you own or have permission to download. This is a network preflight, not proof that the media download will succeed.

```powershell
python manage.py check_youtube_import "https://www.youtube.com/watch?v=VIDEO_ID" --rights-confirmed
```

Live imports require FFmpeg/FFprobe, the JavaScript runtime described above, and `YOUTUBE_IMPORTS_ENABLED=True` in your environment. Restart Django and workers after changing configuration. First download one authorized source into an isolated test directory:

```powershell
python manage.py check_youtube_import "https://www.youtube.com/watch?v=VIDEO_ID" --rights-confirmed --download --output-dir tmp/youtube-test
```

That command downloads real media without running the production pipeline. Then create a test project with the same URL and rights confirmation to exercise ingestion and analysis. AI mock settings are independent of YouTube testing. Customer web forms, the API, model validation and the pipeline reject YouTube URL imports while the live switch is off. Uploads and direct media imports remain available.

The importer accepts one video per job, caps video selection at 1080p, checks combined download bytes against `PUBLIC_MEDIA_MAX_BYTES`, and rejects playlists, channels, live streams and upcoming streams. Temporary media and copied cookie files are removed on success, failure or cancellation. Abrupt process termination can leave temporary files for operator cleanup. Downloaded originals use an internal `SourceAsset.imported_file` cache, separate from user uploads. The cache survives the analysis/approval handoff, preventing a second download just to render approved moments. On successful export, the local imported original and any Cloudinary source copy and derived preview URLs are removed; rendered MP4/MP3/SRT/thumbnail exports remain. The same cleanup runs after a successful automatic pipeline and on cancellation. Downloaded originals are not removed at the analysis-only review step. Later requests for more clips, reanalysis or restored exports can reimport the URL; YouTube must still permit access. Uploaded originals keep their existing retention behavior. Failed jobs retain their managed source for retry, while their temporary work files are removed.

Requests use randomized 10-25 second download delays and at least 1.5 seconds between extractor requests. Retries are disabled. A file lock serializes imports across processes sharing `MEDIA_ROOT`; request spacing and a six-hour cooldown after 429, bot-check or 403 errors persist there across restarts. Short request-spacing intervals are waited out; requests during a block cooldown fail with upload/retry guidance. Brief metadata is cached for five minutes to reduce repeated extraction. The app does not automatically retry these jobs or rotate IP addresses. A separate container or host with independent storage has an independent lock: use one import worker or shared storage across all import workers before production rollout.

Optional configuration:

- `YOUTUBE_PROXY_URL`: a fixed operator-managed HTTP or SOCKS5 endpoint. Keep credentials in environment secrets. Empty means a direct connection. A system VPN requires no application change.
- `YOUTUBE_MAX_HEIGHT`: source video height cap (144-1080, default 1080). Lower values can reduce development download size.
- `YOUTUBE_IP_FAMILY`: `auto`, `4` or `6` for network compatibility. This maps to yt-dlp's `source_address`; it does not rotate addresses after blocks.
- `YOUTUBE_SLEEP_MIN`, `YOUTUBE_SLEEP_MAX`, `YOUTUBE_SLEEP_REQUESTS`: conservative throttling settings, with enforced minimums of 10, 10 and 1.5 seconds respectively.
- `YOUTUBE_BLOCK_COOLDOWN_SECONDS`: minimum 3600 seconds; defaults to 21600.
- `YOUTUBE_COOKIE_FILE` (Netscape format) or `YOUTUBE_COOKIES_BROWSER` plus optional `YOUTUBE_BROWSER_PROFILE`: an operator-controlled session for an authorized local test. Select one source, then explicitly add `--use-auth` to the test command. Browser extraction requires access to that browser/profile and may fail on locked or encrypted cookie stores. The original cookie file is copied into temporary storage, not modified. Cookies are never used by customer pipeline jobs and are never returned to the browser. Do not use a shared account to supply access to other customers' content.

Provider diagnostics are suppressed so signed URLs, proxy credentials and session details are not stored in project errors. A blocked request returns upload-and-retry recovery guidance. These packages cannot guarantee access or remove video permissions, geography restrictions or YouTube rate limits. Use the original recording or YouTube Studio export when an import is denied. OAuth device verification is not implemented; the previous README description was stale.

Current upstream references: [embedding/options](https://github.com/yt-dlp/yt-dlp#embedding-yt-dlp), [YouTube extractor guidance](https://github.com/yt-dlp/yt-dlp/wiki/Extractors#youtube), and [JavaScript runtime/EJS setup](https://github.com/yt-dlp/yt-dlp/wiki/EJS).

Run `python manage.py migrate` before starting the updated app; this adds internal source retention fields. Install the updated requirements, run `python manage.py collectstatic --noinput`, and restart web/worker processes when deploying.

Use `python manage.py cleanup_youtube_sources --older-than-hours 24` to remove abandoned review sources and retry failed remote deletions. Active jobs are skipped. Run this maintenance command regularly on the worker host. Abrupt process termination can also leave temporary job files for operator cleanup.

Run isolated adapter/workflow checks with `python manage.py test apps.processing.test_youtube apps.processing.test_youtube_workflow` (no YouTube or AI requests). Broader regression checks use `python manage.py test apps.processing apps.orders` against Django's test database.

## Content Intelligence

Every suggestion in the Publishing Queue opens a dedicated Content Intelligence Review. The review is generated asynchronously from the timestamped transcript, AI Mission, audience definition, brand voice, and selected platforms. It stores versioned Content DNA, editorial reasoning, platform strategies, business predictions, audience matching, semantic relationships, AI editor recommendations, and ten editable repurposing assets. Without an AI key the same complete workflow uses an evidence-based deterministic baseline, which keeps local development and tests functional.

Saved social handles are intentionally treated as destinations rather than authenticated accounts. Users can create drafts, queues, and schedules for those destinations. Direct publish and republish requests are rejected until a platform OAuth connector is present, avoiding a misleading “connected” state or unsafe token storage. `PublicationJob` and `LearningSignal` provide the stable adapter and feedback boundaries for authenticated connectors and performance ingestion.

## AI AfroFusion Studio

Authenticated creators can open `/music/` as a separate workspace from clipping. The upload gate accepts MP3, WAV, FLAC, AAC, and M4A up to 150 MB and requires both rights and analysis-only confirmations. FFprobe and FFmpeg extract technical metadata and a lightweight energy/tempo profile; Groq turns those high-level measurements into a producer report and, after the creator supplies direction, generates an original concept, lyrics, arrangement, chord map, and melody plan.

The reference is never transcribed for lyrics, separated into stems, sampled, or used for artist/voice imitation. The current feature exports editable lyrics and structured project JSON. Melody audio, beat generation, licensed vocal synthesis, and mix/master rendering are intentionally presented as provider adapter slots rather than simulated completed outputs. With no Groq key, `PIPELINE_ALLOW_MOCK_AI=True` keeps the workflow available using deterministic original development content; disable that fallback in production.

## Creator partnership video uploads

The admin's **Creator partnership video** form uploads video bytes directly to Cloudinary in 6 MB chunks. The signature endpoint must appear before Django's general `admin/` route. Its URL is reversed into the upload button, so deployments with a URL prefix do not depend on a hardcoded browser path. Only active staff with the model's change permission (or add permission before the first video exists) can obtain upload credentials; CSRF protection remains enabled.

Accepted extensions: MP4, M4V, MOV, WebM, MKV, AVI, WMV, FLV, MPEG, MPG, MPE, M2V, TS, M2TS, MTS, MXF, OGV, 3GP and 3G2, including upper-case filenames and files with missing or generic browser MIME types. Cloudinary must decode the actual video; renaming an extension does not convert a file. Every upload requests an eager H.264/AAC MP4 rendition and only fills the admin URL after Cloudinary confirms the complete video and returns the generated MP4. Silent videos are supported. Click **Save** after conversion to publish. Upload failures leave the previously published database record intact.

The UI shows progress, allows cancellation, blocks saving during upload, warns before navigating away, and retries transient failures twice with backoff. Retry in the same page resumes from the last acknowledged chunk; refresh/reselect starts over. Signatures refresh during long uploads using a signed ticket bound to the user, filename, size and unique asset ID. If replaying a lost final acknowledgement starts an incomplete provider session, the browser automatically restarts once with a fresh asset ID. Expired provider chunk sessions and failed conversions start a fresh upload on manual retry. Abandoned completed uploads may remain in Cloudinary; this flow deliberately does not delete published assets or reuse their IDs.

`CREATOR_PARTNERSHIP_UPLOAD_MAX_BYTES` defaults to 1 GiB. Set it to fit the Cloudinary account's actual upload and video-processing limits; chunking does not override plan quotas. Conversion runs synchronously, with a ten-minute browser timeout for each chunk/final conversion. Cloudinary restrictions, corrupt/DRM-protected files, and unavailable codecs can still prevent conversion. The form reports these failures and gives re-export guidance. An operator with FFmpeg can create a compatible export:

```powershell
ffmpeg -i "input.mov" -map 0:v:0 -map '0:a:0?' -c:v libx264 -pix_fmt yuv420p -c:a aac -movflags +faststart "output.mp4"
```

Deploy the Python, template and JavaScript changes together, run `python manage.py collectstatic --noinput`, and restart the web process. No schema migration is needed. Regression checks: `python manage.py test apps.core.test_partnership_upload apps.orders.test_source_handoff` and `node --test tests/*.test.cjs`. The opt-in `python tests/verify_partnership_formats.py` generates synthetic fixtures, exercises real signed Cloudinary uploads and MP4 delivery, probes H.264/AAC playback with FFprobe, and deletes exactly the temporary Cloudinary assets it creates. It requires Cloudinary credentials, network access and FFmpeg/FFprobe; it never changes the published video. Use `--format chunked.avi --retry-chunks` to exercise repeated chunk acknowledgements separately.

References: [Cloudinary video formats](https://cloudinary.com/documentation/video_transcoding), [signed/chunked uploads](https://cloudinary.com/documentation/upload_images), and [eager transformations](https://cloudinary.com/documentation/eager_and_incoming_transformations).

## Direct referral partners

**Earn with Kraftaa** in the public/signed-in navigation and creator partnership page opens `/referrals/`. Existing users explicitly opt in for free; joining does not require buying credits. Partners receive a personal link, WhatsApp sharing with a commission disclosure, anonymous referral activity, and separate NGN/USD commission and payout histories. Public illustrations do not create balances or promise earnings.

An invitation stores a signed, HTTP-only, SameSite=Lax cookie for 30 days (secure over HTTPS). The first valid invitation is retained; the registration form shows an optional editable/removable code. Attribution is fixed when a new account is created and is never assigned on login. Self-referrals and duplicate-email referrals are rejected; no commissions flow to upstream referrers. Partners see anonymous referral IDs rather than referred users' email addresses.

The launch rules (`direct-2026-12-v1`) award 25% of each eligible verified credit purchase during the referred account's first 12 calendar months, rounded half-up to two decimal places. Each commission has a 30-day hold from payment verification. `PaymentRequest.approve()` records it in the same transaction as the existing purchased-credit grant. A one-to-one payment reference and unique normalized receipt hash prevent duplicate commissions. Free/welcome/gift credits, unverified purchases, suspended partners, and purchases confirmed outside the window do not earn rewards. Operators must still verify genuine, unique Selar receipts before approving purchases; a submitted payment reference alone is not proof of payment.

Users can request available commissions as bank payouts, provide their own Nigerian account details, and cancel requests awaiting review. Pending requests reserve the balance under a partner row lock. NGN and USD are never mixed or converted; USD requires a suitable domiciliary account. Bank details use Fernet encryption with a domain-separated key derived from `SECRET_KEY`. Keep the same strong `SECRET_KEY` across deployments and retain it securely for existing ciphertext; rotating it without an explicit re-encryption migration makes old bank details unreadable.

Payouts are **manual**, with no transfer-provider integration or automatic money movement. Only superusers can access referral finance admin screens. Review eligibility and bank ownership, make the external transfer, then enter the unique transfer reference on the payout's admin form to record settlement. Entering a reference marks it paid; it does not send money. Use the pending-request decline action when a request cannot be fulfilled. Only record actual transfers; paid/cancelled/declined requests cannot be settled again.

For a fully refunded or invalid purchase, select its commission in admin and use **Reverse remaining commission**. Partial reversals can be recorded by finance through `apps.referrals.services.reverse_commission(commission_id, reviewer, reason, amount=Decimal(...))`, using the refunded portion of the commission rather than the full purchase amount. Reversals are append-only, bounded to the unreversed reward, and included in all balances. A refund can block an underfunded pending payout or create a negative balance after a payout; future earnings offset that balance. Reject affected pending requests as appropriate. No record of a past transfer is erased.

Deployment: install existing requirements, run `python manage.py migrate`, `python manage.py collectstatic --noinput`, then restart the web service. The new `referrals.0001_initial` migration adds only referral programme tables. Existing payments/accounts are not retroactively attributed or rewarded. The first version relies on staff payment verification and finance review; automated identity verification, payment-provider settlement/refund webhooks and automatic bank transfers are not implemented.

The rollout also includes `core.0003_distributionagreementacceptance`, the previously missing migration for the existing marketplace agreement acceptance model, so model/schema checks remain clean.

Verification: `python manage.py test apps.referrals apps.accounts apps.orders apps.core` and `node --test tests/*.test.cjs`. Use a separate test database for previews; never seed demonstration earnings or bank details in production.

## Creator–Brand Hub and support

The public **Creators ↔ Brands** menu groups creator tools, the Creator–Brand Hub, and brand campaign intake. The hub explains the process from creator interest profiles through category matching and a reviewed campaign brief to a consented introduction. Creators sign in to save an interest profile; new profiles and edits return to staff review. Brand briefs can be submitted without an account and are private to authorized staff. Approved profiles are ranked by shared interests (including Automobile, FMCG, beauty, fashion, and other categories); the shortlist is a starting point for human review, not an automatic endorsement or promise of availability. Celebrity requests are handled as introductions subject to fit, consent, and availability.

The community counters, goals, snapshot date, and donation checkout are managed through the singleton **Hub community and support settings** record in Django admin. Initial copy uses the figures supplied for launch (150 brands, 70 creators, more than 200 users; goals of 10,000 brands and 200 creators). Keep those figures and their review date current before publishing updates. Public pages read defaults without creating a database record. The supporter page links to the supplied Selar checkout; contributions are processed by Selar, and Kraftaa does not collect card details.

The account navigation shows **New project** when the signed-in user has no projects and **My projects** once a project exists. The destination remains the existing project dashboard/create flow. The mobile menu uses keyboard-operable disclosure controls and has a separate account menu for balance, profile, credit purchases, and sign out.

Deployment: run `python manage.py migrate` to create the hub tables, `python manage.py collectstatic --noinput`, and restart the web process. The `hub.0001_initial` migration adds creator interest profiles, private brand briefs, and community/support settings. Authorized staff need hub model permissions to review profiles and briefs; the admin shortlist only includes approved, active creators who are accepting briefs. A matching result does not contact creators or brands automatically.

Selar partnership outreach is prepared for review at `deliverables/selar-partnership/kraftaa-selar-partnership.eml`. It is a draft and has not been sent.

## Deployment checklist

Set `DEBUG=False`, use a strong `SECRET_KEY`, configure `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, PostgreSQL, durable media storage, transactional email, HTTPS, backups, and worker/queue infrastructure before automating transcription or media processing. Run `python manage.py collectstatic` and serve with `gunicorn config.wsgi:application`.
