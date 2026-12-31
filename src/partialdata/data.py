"""Load the excavator work orders and answer filter queries over them."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

RAW_NAME = "Excavator_2015_Raw_ForPDL.csv"
RAW_SHA256 = "546261d062f439210fd5aa35557fb434d5b67f5f476b9c0fb0287277de5f046b"
RAW_URL = (
    "https://raw.githubusercontent.com/nlp-tlp/pdl_excavator/main/data/" + RAW_NAME
)
COLUMNS = {
    "BscStartDate": "date",
    "Asset": "asset",
    "OriginalShorttext": "description",
    "PMType": "type",
    "Cost": "cost",
}
ASSETS = ("A", "B", "C", "D", "E")


@dataclass(frozen=True)
class Query:
    """Filters a work-order search accepts. None means no filter."""

    asset: str | None = None
    keyword: str | None = None
    date_from: str | None = None
    date_to: str | None = None

    @property
    def key(self) -> str:
        return "|".join(str(v or "").upper() for v in
                        (self.asset, self.keyword, self.date_from, self.date_to))


def load(path: Path) -> pd.DataFrame:
    """Read the published CSV, checking it is the exact file the study used."""
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != RAW_SHA256:
        raise ValueError(f"{path} has sha256 {digest}, expected {RAW_SHA256}")
    df = pd.read_csv(path, escapechar="\\", parse_dates=["BscStartDate"])
    df = df.rename(columns=COLUMNS)[list(COLUMNS.values())]
    df = df.sort_values(["date", "asset"], kind="stable").reset_index(drop=True)
    return df.rename_axis("row_id").reset_index()


def select(df: pd.DataFrame, query: Query) -> pd.DataFrame:
    """Rows matching every filter, oldest first."""
    mask = pd.Series(True, index=df.index)
    if query.asset:
        mask &= df["asset"] == query.asset.upper()
    if query.keyword:
        mask &= df["description"].str.upper().str.contains(query.keyword.upper(), regex=False)
    if query.date_from:
        mask &= df["date"] >= pd.Timestamp(query.date_from)
    if query.date_to:
        mask &= df["date"] <= pd.Timestamp(query.date_to)
    return df[mask]
