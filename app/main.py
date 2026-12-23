"""Entry point of the daily job: python -m app.main"""
import logging
import sys

from openai import OpenAI

from app.services.scraper_service import ScraperService
from app.services.sync_service import SyncService
from app.services.vector_store_service import VectorStoreService

log = logging.getLogger("job")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    for noisy in ("httpx", "httpx2", "openai"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    store = VectorStoreService(OpenAI())
    report = SyncService(ScraperService(), store).run()
    log.info("vector store %s", store.store_id)
    log.info("estimated chunks embedded: %d", report.estimated_chunks)
    log.info(report.summary())
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
