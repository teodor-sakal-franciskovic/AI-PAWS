from ..dependencies.db import get_new_session
from ..models.interactive import CheckStatus, InteractiveCheck
from ..services.interactive_check import evaluate_check
from ..utils.logger import logger


def run_interactive_check(check_id: int, llm):
    db = get_new_session()
    try:
        check = db.get(InteractiveCheck, check_id)
        if not check or check.status != CheckStatus.PENDING.value:
            return
        evaluate_check(db, llm, check)
        db.commit()
        logger.info(f"[BACKGROUND] Interactive check {check_id} completed")
    except Exception as e:
        logger.error(f"[BACKGROUND] Interactive check {check_id} failed: {e}")
        db.rollback()
        check = db.get(InteractiveCheck, check_id)
        if check:
            check.status = CheckStatus.FAILED.value
            db.commit()
    finally:
        db.close()
