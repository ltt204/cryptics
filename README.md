# cryptics

Support-article bot: scrapes a Zendesk help center to Markdown, keeps an OpenAI vector store in sync (only the delta), and a Responses-API assistant with `file_search` answers from it.

## How it works
- `scraper.py` pulls published articles from the public Zendesk API, converts HTML to Markdown (headings, code blocks and relative links kept; scripts/styles dropped). Each file starts with `# title` and an `Article URL:` line so the bot can cite it. Files are written to `out/<slug>.md`.
- `main.py` hashes each file and compares it with the `article_id`/`hash` attributes stored on the files already in the vector store (the store is the state, so the job needs no volume or DB). Then it uploads only **added** and **updated** files (old version deleted after the new one is indexed), deletes **removed** ones, and logs `added/updated/skipped/removed/failed`. Exit code is 0 unless an upload failed.
- **Chunking:** static, 800 tokens with 200 overlap. Articles are short and heading-structured, so a chunk is roughly a section; the overlap keeps multi-step instructions from being cut in half. The API does not report chunk counts, so the log shows an *estimate* (~4 chars/token).

## Setup
```bash
cp .env.sample .env        # set OPENAI_API_KEY
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```

## Run
```bash
python -m app.main                      # MAX_ARTICLES=5 python -m app.main for a quick test
python -m app.ask "How do I add a YouTube video?"
pytest
docker build -t job . && docker run --rm -e OPENAI_API_KEY=... job
```
Assistant: in the OpenAI Playground (Responses), paste the system prompt from `ask.py`, enable **File search** and select the `kb-support-articles` vector store.

## Daily job (hosting)
Hosted on **Google Cloud**: the Docker image lives in Artifact Registry and runs as a **Cloud Run Job** (`cryptics-sync`, `asia-southeast1`); **Cloud Scheduler** triggers it once a day (02:00 UTC). `OPENAI_API_KEY` comes from Secret Manager, not from the image.
```bash
IMAGE=asia-southeast1-docker.pkg.dev/cryptics-518606/cryptics/job:v1
docker buildx build --platform linux/amd64 -t $IMAGE --push .
gcloud run jobs create cryptics-sync --image $IMAGE --region asia-southeast1 \
  --service-account job-runner@cryptics-518606.iam.gserviceaccount.com \
  --set-secrets OPENAI_API_KEY=openai-api-key:latest --max-retries 1 --task-timeout 30m
gcloud run jobs execute cryptics-sync --wait     # manual run; logs: Cloud Run > Jobs > cryptics-sync > Logs
```
Schedule: **TODO: add the Cloud Scheduler command once created.** Logs / last run: **TODO: link or screenshot**

## Sample answer
**TODO: screenshot of "How do I add a YouTube video?" with cited URLs**

## Results (local Docker run)
First run: 399 scraped, 399 added (~1170 chunks est.). Re-run: 0 added, 0 updated, 399 skipped.

## Not done / known limits
- Chunk count is estimated, not read from the API.
- The vector store file listing can briefly lag right after a big upload, so an immediate re-run may re-upload one file; a later run is stable.
