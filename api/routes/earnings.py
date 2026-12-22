"""Read the last verified earnings brief without performing upstream requests."""

from fastapi import APIRouter, Response

from engine.earnings.cache import get_earnings_brief

router = APIRouter()


@router.get("/earnings/infosys")
def infosys_earnings(response: Response) -> dict:
    response.headers["Cache-Control"] = "public, max-age=120"
    return get_earnings_brief()
