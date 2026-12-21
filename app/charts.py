"""Chart spec TO interactive Plotly figure in a chosen language."""

import json

import pandas as pd
import plotly.graph_objects as go

from app.labels import commodity_label, month_year, t
from core import CHART_DIR

INDIGO, LEAF, SAFFRON = "#1F2A5A", "#2F6B4F", "#C98A0B"


def load_spec(chart_id: str) -> dict | None:
    path = CHART_DIR / f"{chart_id}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def build_figure(spec: dict, language: str) -> go.Figure:
    dates = pd.to_datetime(spec["dates"])
    values = spec["values"]
    labels = [month_year(language, d) for d in dates]

    place = spec.get("market") or spec.get("admin1") or t(language, "average_markets")
    tier = spec.get("pricetype")
    tier = t(language, tier.lower()) if tier else ""
    title = f"{commodity_label(language, spec['commodity'])} · {place}" + (f" · {tier}" if tier else "")
    price_axis = f"{t(language, 'price')} ({spec['currency']}/{spec['unit']})"

    fig = go.Figure(go.Scatter(
        x=dates, y=values, mode="lines+markers", line=dict(color=INDIGO, width=3),
        marker=dict(size=5, color=INDIGO), customdata=labels, showlegend=False,
        hovertemplate=f"%{{customdata}}<br>{t(language, 'price')}: %{{y:,.2f}} {spec['currency']}<extra></extra>",
    ))

    hi, lo = max(range(len(values)), key=values.__getitem__), min(range(len(values)), key=values.__getitem__)
    for idx, key, colour, pos in ((hi, "highest", SAFFRON, "top center"), (lo, "lowest", LEAF, "bottom center")):
        fig.add_trace(go.Scatter(
            x=[dates[idx]], y=[values[idx]], mode="markers+text", showlegend=False,
            marker=dict(size=12, color=colour), text=[f"{t(language, key)}: {values[idx]:,.0f}"],
            textposition=pos, hoverinfo="skip", cliponaxis=False,
        ))

    step = max(1, len(dates) // 6)        
    ticks = list(range(0, len(dates), step))
    fig.update_xaxes(
        title=t(language, "date"), tickmode="array",
        tickvals=[dates[i] for i in ticks], ticktext=[labels[i] for i in ticks],
        rangeslider_visible=False, showline=True, linecolor="#d9dce6",
    )
    fig.update_yaxes(title=price_axis, rangemode="tozero", tickformat=",", showgrid=True, gridcolor="#eef0f5", zeroline=True, zerolinecolor="#d9dce6")
    fig.update_layout(
        title=dict(text=title, x=0.02, font=dict(size=17)), height=460, margin=dict(l=60, r=20, t=75, b=50),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", hovermode="x unified",
        font=dict(family="Noto Sans, system-ui, sans-serif", size=14),
    )
    return fig
