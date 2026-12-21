from ..dependencies.db import get_new_session
from ..repository.interactive import fail_pending_checks
from ..repository.submission import fail_pending_submissions
from ..utils.logger import logger


def fail_interrupted_background_work() -> None:
    db = get_new_session()
    try:
        submissions = fail_pending_submissions(db)
        checks = fail_pending_checks(db)
        db.commit()
        if submissions or checks:
            logger.warning(
                f"Marked work interrupted by a restart as FAILED: {submissions} submissions, {checks} interactive checks"
            )
    finally:
        db.close()
