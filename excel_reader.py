"""Excel / CSV reading."""
from __future__ import annotations

from pathlib import Path
from typing import List

import pandas as pd


def read_table(path: str) -> pd.DataFrame:
    """Read .xlsx / .xls / .csv into a DataFrame with string columns."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Data file not found: {path}")
    suffix = p.suffix.lower()
    if suffix in {".xlsx", ".xls", ".xlsm"}:
        df = pd.read_excel(p, dtype=str, engine="openpyxl")
    elif suffix == ".csv":
        df = pd.read_csv(p, dtype=str)
    else:
        raise ValueError(f"Unsupported file type: {suffix}")
    df = df.fillna("")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def get_columns(path: str) -> List[str]:
    return list(read_table(path).columns)
