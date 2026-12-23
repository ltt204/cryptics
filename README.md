# cryptics

Support-article bot: scrapes a Zendesk help center to Markdown, keeps an OpenAI vector store in sync (only the delta), and an assistant with `file_search` answers questions from it.

## How it works
- **Scrape:** published articles come from the public Zendesk API (`app/services/scraper_service.py`) and are converted to Markdown (headings, code blocks and relative links kept; scripts/styles dropped) in `app/services/markdown_service.py`. Each file starts with `# title` and an `Article URL:` line so the bot can cite it.
- **Delta:** every file in the vector store carries `article_id`, `hash` and `citation` attributes, so the store itself is the job's memory (no database or volume). On each run `build_sync_plan()` compares the new content hash with the stored one: new articles are **added**, changed ones **updated** (old version deleted after the new one is indexed), unchanged ones **skipped**, unpublished ones **removed**. The counts are logged as `RESULT added=… updated=… skipped=… removed=… failed=…`.
- **Upload:** files are uploaded through the OpenAI API only (`app/services/vector_store_service.py`), never by hand in the UI.
- **Chunking:** static, 800 tokens with 200 overlap. Articles are short and heading-structured, so a chunk is roughly one section, and the overlap keeps multi-step instructions from being cut in half. The API does not report chunk counts, so the log shows an *estimate* (~4 characters per token).

## Setup

### Prerequisite
- Python 3.11+ (the Dockerfile uses 3.12)
- OpenAI API key (set in `.env` or `OPENAI_API_KEY` env var)
- Docker (optional, if you want to run the job in a container)
### Commands to run

#### Sync Job
- Quickly set up the sync job
  ```bash
  cp .env.sample .env        # set OPENAI_API_KEY
  python -m venv .venv && . .venv/bin/activate
  pip install -r requirements.txt
  ```

- Run Sync job:
  ```
  python -m app.main                                  # MAX_ARTICLES=5 for a quick test
  ```

#### Ask LLM
Ask the bot from the terminal (needs `OPENAI_API_KEY` in `.env` and a vector store already filled by the sync job):
```
python -m app.ask "How do I add a YouTube video?"   # ask the bot from the terminal
```
Or use the assistant in the OpenAI Playground ([Sample Answer](#sample-answer) section below) with the following settings:
- System prompt: copy from `app/services/assistant_service.py`
- Enable `file search` and select the `kb-support-articles` vector store that the sync job created (nothing is uploaded by hand).
- Model: your choice

#### For Testing and build Docker Image
```
pytest
docker build -t job . && docker run --rm -e OPENAI_API_KEY=... job
```

## GCP Job Logs
I used Cloud Run Job to run the sync job, and Cloud Scheduler to trigger it once a day at 00:00 UTC (07:00 in Vietnam):

![Execution Page](docs/gcp_logs/cloud-run-job-execution.png)


Since GCP project cannot be public, here are screenshots of the run logs (25s, skipped 399 files, exit 0). The same logs are exported as text in [`docs/gcp_logs/`](docs/gcp_logs/) (`results-per-execution.log` has one `RESULT` line per execution):
![Cloud Run Job Logs](docs/gcp_logs/cloud-run-job-logs.png)


## Sample answer
![How can I add a YouTube video?](docs/openai_playground/add_video_youtube.png)

![How can I set up Wi-Fi on a Raspberry Pi?](docs/openai_playground/set_up_wifi.png)

## Not done / known limits
- Chunk count is estimated, not read from the API.
- The vector store file listing can briefly lag right after a big upload, so an immediate re-run may re-upload one file; a later run is stable.
- `Article URL:` is written once at the top of each file, so it is only in the first chunk of a long article; the bot may not print it when it answers from a later chunk.