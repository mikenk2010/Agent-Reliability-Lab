"""Make a paginated tool honest about partial data. Run: python examples/wrap_a_tool.py"""
import json

from partialdata.contract import Page, Signal, advice, envelope

INVOICES = [{"id": i, "amount": 10 * i} for i in range(1, 121)]
LIMIT = 50


def _page(offset: int) -> Page:
    loaded = len(INVOICES[offset:offset + LIMIT])
    return Page(query="all invoices", offset=offset, loaded=loaded, matched=len(INVOICES))


def list_invoices(offset: int = 0) -> dict:
    """Say how much of the data this page holds, and what to do about the rest."""
    return {"result_id": f"r{offset}", "rows": INVOICES[offset:offset + LIMIT],
            **envelope(_page(offset), Signal.WARN)}


def total_amount(result_ids: list[str]) -> dict:
    """Refuse to add up a partial set."""
    offsets = sorted({int(r.removeprefix("r")) for r in result_ids})
    if problem := advice([_page(o) for o in offsets]):
        return {"error": problem}
    return {"total": sum(row["amount"] for o in offsets for row in INVOICES[o:o + LIMIT])}


if __name__ == "__main__":
    first = {k: v for k, v in list_invoices().items() if k != "rows"}
    print("list_invoices():", json.dumps(first, indent=2))
    print("total_amount(['r0']):", json.dumps(total_amount(["r0"]), indent=2))
    print("total_amount(['r0', 'r50', 'r100']):", total_amount(["r0", "r50", "r100"]))
