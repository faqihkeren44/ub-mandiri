import threading
from concurrent.futures import ThreadPoolExecutor
import pytest

@pytest.mark.integration
@pytest.mark.concurrency
def test_concurrent_number_generation_is_unique():
    from app.core.database import SessionLocal
    from app.services.member_service import generate_member_number

    barrier = threading.Barrier(2)

    def generate():
        db = SessionLocal()
        try:
            barrier.wait(timeout=10)
            number = generate_member_number(db)
            db.commit()
            return number
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(generate) for _ in range(2)]
        numbers = [future.result(timeout=30) for future in futures]

    assert len(numbers) == 2
    assert len(set(numbers)) == 2
