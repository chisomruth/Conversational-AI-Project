"""MCP server; Run standalone with:  python -m tools.db_tools"""

from fastmcp import FastMCP

from core import DATA_CSV
from schemas.schema import (
    Admin1, Column, Commodity, Contains, Market, PlotTimeSeriesInput, PriceColumn,
    PriceType, QueryCsvInput, SqlQuery, ListValuesInput, IsoDate,
)
from tools.toolsplot import ChartSpecWriter
from tools.toolsutils import MarketDataRepository

mcp = FastMCP("CSV_Analyst")
repo = MarketDataRepository(csv_path=str(DATA_CSV))


@mcp.tool()
def get_csv_schema() -> str:
    """Column names, types, row count and date range of the market price table `data`."""
    return repo.get_schema()


@mcp.tool()
def list_values(column: Column, contains: Contains = None, limit: int = 50) -> str:
    """Distinct values of a column with row counts.
    UseS `contains` to find the exact stored spelling of a crop or market."""
    args = ListValuesInput(column=column, contains=contains, limit=limit)
    return repo.list_values(args.column, args.contains, args.limit)


@mcp.tool()
def query_csv(sql_query: SqlQuery) -> str:
    """Run one read-only DuckDB SELECT on table `data`. Returns 'OK | rows=N' plus a table."""
    return repo.query_markdown(QueryCsvInput(sql_query=sql_query).sql_query)


@mcp.tool()
def plot_time_series(
    commodity: Commodity,
    price_column: PriceColumn = "price",
    market: Market = None,
    admin1: Admin1 = None,
    pricetype: PriceType = "Wholesale",
    start_date: IsoDate = None,
    end_date: IsoDate = None,
) -> str:
    """Create a price-trend chart. The chart is shown to the user automatically;
    this returns only a text summary of the series."""
    try:
        params = PlotTimeSeriesInput(
            commodity=commodity, price_column=price_column, market=market, admin1=admin1,
            pricetype=pricetype, start_date=start_date, end_date=end_date,
        )
        df = repo.fetch_time_series(params)
    except Exception as exc:
        return f"ERROR | {type(exc).__name__}: {exc}"

    if df.empty:
        return f"No data found for commodity '{commodity}' with these filters."

    chart_id = ChartSpecWriter.save(df, params)
    lo, hi = df.loc[df["avg_price"].idxmin()], df.loc[df["avg_price"].idxmax()]
    return (
        f"CHART_READY chart_id={chart_id} | points={len(df)} | "
        f"{df['date'].min():%Y-%m-%d} to {df['date'].max():%Y-%m-%d} | "
        f"first={df['avg_price'].iloc[0]:.2f} last={df['avg_price'].iloc[-1]:.2f} | "
        f"min={lo['avg_price']:.2f} on {lo['date']:%Y-%m-%d} | "
        f"max={hi['avg_price']:.2f} on {hi['date']:%Y-%m-%d} | "
        f"unit={df['unit'].iloc[0]} currency={df['currency'].iloc[0]}"
    )


if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)
