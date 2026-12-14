import time
import uuid

from .database import SessionLocal
from .services.model_training import claim_next_job, jalankan_job


def main():
    worker_id = uuid.uuid4().hex
    while True:
        with SessionLocal() as db:
            job = claim_next_job(db, worker_id)
            if job:
                try:
                    jalankan_job(db, job.id)
                except Exception:
                    pass
        time.sleep(2)


if __name__ == "__main__":
    main()
