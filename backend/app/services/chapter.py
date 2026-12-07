from fastapi import HTTPException
from sqlalchemy.orm import Session
from typing import List

from ..utils.logger import logger
from ..utils.pdf import PaperText, extract_paper
from ..repository.chapter import retrieve_all, retrieve_by_id
from ..schemas.chapter import ChapterResponse


def extract_pdf(file_bytes: bytes) -> PaperText:
    try:
        logger.info("Retrieving the text of the PDF...")
        paper = extract_paper(file_bytes)
    except Exception as e:
        logger.error(f"Error: 500; Parsing failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Parsing failed: {str(e)}")

    if not paper.markdown:
        logger.error("Error: 500; No content was extracted from the document.")
        raise HTTPException(
            status_code=500, detail="No content was extracted from the document."
        )
    logger.info("Successfully extracted the text of the PDF")

    return paper


def retrieve_chapters(db: Session):
    logger.info("Retrieving all chapters...")
    chapters: List = retrieve_all(db)
    logger.info("Successfully retrieved all chapters")
    return [ChapterResponse(id=chapter.id, name=chapter.name) for chapter in chapters]


def retrieve_chapter_object_by_id(db: Session, chapter_id: int):
    logger.info(f"Retrieving chapter with id {chapter_id}...")
    chapter = retrieve_by_id(db, chapter_id)
    logger.info("Successfully retrieved the chapter")
    return chapter
