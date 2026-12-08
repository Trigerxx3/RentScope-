"""POST /feedback endpoint for reporting data issues without user accounts or PII."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.errors import ApiError
from src.api.schemas import FeedbackRequest, FeedbackResponse
from src.db.session import get_db

router = APIRouter(tags=["Feedback"])

ALLOWED_ISSUE_TYPES = {
    "wrong_rent",
    "wrong_location",
    "missing_metro",
    "outdated_amenity",
    "other",
}


@router.post("/feedback", response_model=FeedbackResponse, status_code=201)
def submit_data_feedback(
    payload: FeedbackRequest, db: Session = Depends(get_db)
) -> FeedbackResponse:
    """Store an anonymous data-quality issue report in PostgreSQL."""
    issue_type = payload.issue_type.strip().lower()
    if issue_type not in ALLOWED_ISSUE_TYPES:
        raise ApiError(
            status_code=422,
            code="INVALID_ISSUE_TYPE",
            message=f"Unsupported issue_type '{payload.issue_type}'.",
            details={"allowed": sorted(ALLOWED_ISSUE_TYPES)},
        )

    row = db.execute(
        text(
            """
            INSERT INTO data_feedback (page_url, locality_slug, issue_type, note)
            VALUES (:page_url, :locality_slug, :issue_type, :note)
            RETURNING id
            """
        ),
        {
            "page_url": payload.page_url.strip()[:300],
            "locality_slug": payload.locality_slug.strip()[:100]
            if payload.locality_slug
            else None,
            "issue_type": issue_type,
            "note": payload.note.strip(),
        },
    ).one()
    db.commit()

    return FeedbackResponse(
        id=int(row[0]),
        status="recorded",
        message="Thank you — your data report has been logged for review.",
    )
