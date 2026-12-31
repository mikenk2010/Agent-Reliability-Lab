"""Add a completeness signal to a paginated tool. Run: python examples/wrap_a_tool.py"""
import json

from partialdata.contract import Page, Signal, envelope

INVOICES = [{"id": i, "amount": 10 * i} for i in range(1, 121)]
LIMIT = 50


def list_invoices(offset: int = 0) -> dict:
    rows = INVOICES[offset:offset + LIMIT]
    page = Page(query="all invoices", offset=offset, loaded=len(rows), matched=len(INVOICES))
    return {"rows": rows, **envelope(page, Signal.WARN)}


if __name__ == "__main__":
    for offset in (0, 50, 100):
        fields = {k: v for k, v in list_invoices(offset).items() if k != "rows"}
        print(f"offset={offset}:", json.dumps(fields, indent=2))
