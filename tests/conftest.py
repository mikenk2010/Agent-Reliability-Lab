import pandas as pd
import pytest


@pytest.fixture
def orders() -> pd.DataFrame:
    """120 synthetic orders: 100 for B (10 mention LEAK), 20 for C. Cost is 1, 2, 3, ..."""
    n = 120
    return pd.DataFrame({
        "row_id": range(n),
        "date": pd.date_range("2005-01-01", periods=n, freq="D"),
        "asset": ["B"] * 100 + ["C"] * 20,
        "description": ["OIL LEAK" if i % 10 == 0 else "REPAIR" for i in range(n)],
        "type": "PM01",
        "cost": [float(i + 1) for i in range(n)],
    })
