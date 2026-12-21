import json
import uuid

import pandas as pd

from core import CHART_DIR
from schemas.schema import PlotTimeSeriesInput


class ChartSpecWriter:
    @staticmethod
    def save(df: pd.DataFrame, params: PlotTimeSeriesInput) -> str:
        CHART_DIR.mkdir(parents=True, exist_ok=True)
        chart_id = uuid.uuid4().hex[:10]
        spec = {
            "chart_id": chart_id,
            "commodity": params.commodity,
            "market": params.market,
            "admin1": params.admin1,
            "pricetype": params.pricetype,
            "price_column": params.price_column,
            "unit": str(df["unit"].iloc[0]),
            "currency": "USD" if params.price_column == "usdprice" else str(df["currency"].iloc[0]),
            "dates": [d.strftime("%Y-%m-%d") for d in df["date"]],
            "values": [round(float(v), 2) for v in df["avg_price"]],
        }
        (CHART_DIR / f"{chart_id}.json").write_text(json.dumps(spec), encoding="utf-8")
        return chart_id
