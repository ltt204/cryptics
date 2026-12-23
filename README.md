# cryptics

Support-article bot: scrapes a Zendesk help center to Markdown, keeps an OpenAI vector store in sync (only the delta), and a Responses-API assistant with `file_search` answers from it.

## How it works
```
app/main.py                       entry point of the daily job (exits 0 unless an upload failed)
app/services/scraper_service.py   Zendesk API -> articles
app/services/markdown_service.py  article -> Markdown document (+ content hash)
app/services/sync_service.py      build_sync_plan(): added / updated / unchanged / removed; runs one sync
app/services/vector_store_service.py   the only module that talks to OpenAI's vector store
app/services/assistant_service.py system prompt + file_search answer (used by app/ask.py)
```
- **Scrape:** published articles from the public Zendesk API, HTML converted to Markdown (headings, code blocks and relative links kept; scripts/styles dropped), saved as `out/<id>-<title>.md`.
- **Delta:** each stored file carries `article_id`, `hash` and `citation` (article URL) attributes, so the vector store itself is the state and the job needs no volume or DB. Per run: upload **added** and **updated** files (the old version is deleted only after the new one is indexed), delete **removed** ones, log `added/updated/skipped/removed/failed`.
- **Citations:** every file starts with `# title` and an `Article URL:` line, and the URL is also stored as the `citation` attribute.
- **Chunking:** static, 800 tokens with 200 overlap. Articles are short and heading-structured, so a chunk is roughly a section; the overlap keeps multi-step instructions from being cut in half. The API does not report chunk counts, so the log shows an *estimate* (~4 chars/token).

## Setup and run
```bash
cp .env.sample .env        # set OPENAI_API_KEY
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m app.main                                  # MAX_ARTICLES=5 for a quick test
python -m app.ask "How do I add a YouTube video?"   # ask the bot from the terminal
pytest
docker build -t job . && docker run --rm -e OPENAI_API_KEY=... job
```
Assistant in the OpenAI Playground (Responses): paste the system prompt from `app/services/assistant_service.py`, enable **File search** and select the `kb-support-articles` vector store.

## Daily job (hosting)
Runs on **Google Cloud**: the image lives in Artifact Registry and runs as a **Cloud Run Job** (`cryptics-sync`, `asia-southeast1`); **Cloud Scheduler** triggers it once a day (00:00 UTC, 07:00 in Vietnam). `OPENAI_API_KEY` comes from Secret Manager, not from the image.
```bash
IMAGE=asia-southeast1-docker.pkg.dev/cryptics-518606/cryptics/job:v1
docker buildx build --platform linux/amd64 -t $IMAGE --push .
gcloud run jobs create cryptics-sync --image $IMAGE --region asia-southeast1 \
  --service-account job-runner@cryptics-518606.iam.gserviceaccount.com \
  --set-secrets OPENAI_API_KEY=openai-api-key:latest --max-retries 1 --task-timeout 30m
gcloud run jobs execute cryptics-sync --wait     # manual run; logs: Cloud Run > Jobs > cryptics-sync > Logs
```
Scheduler: job `cryptics-sync-scheduler-trigger` (`0 0 * * *`, `asia-southeast1`) POSTs to the job's `:run` endpoint; a manual trigger run succeeded in ~25s (`skipped=399`, exit 0).
Logs / last run: **TODO: screenshot of the Executions page**

## Sample answer
**TODO: screenshot of "How do I add a YouTube video?" with cited URLs**

## Results (local Docker run)
First run: 399 scraped, 399 added (~1170 chunks est.). Re-run: 0 added, 0 updated, 399 skipped.

## Not done / known limits
- Chunk count is estimated, not read from the API.
- The vector store file listing can briefly lag right after a big upload, so an immediate re-run may re-upload one file; a later run is stable.
- `Article URL:` is in the text of the first chunk of each article only; the `citation` attribute is the fallback.
