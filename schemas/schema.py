"""Tool argument SCHEMA. used by the MCP server signatures AND for validation."""

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field

ColumnName = Literal[
    "commodity", "market", "admin1", "admin2", "pricetype", "unit", "currency", "category"
]
IsoDate = Annotated[
    Optional[str],
    Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="Date as YYYY-MM-DD."),
]

SqlQuery = Annotated[
    str,
    Field(description="One read-only DuckDB SELECT (or WITH ... SELECT) query on the table `data`."),
]
Column = Annotated[ColumnName, Field(description="Column whose distinct values you want.")]
Contains = Annotated[
    Optional[str],
    Field(description="Optional case-insensitive substring filter"),
]
Commodity = Annotated[
    str, Field(description="Exact commodity name as stored IN DATABASE.")
]

PriceColumn = Annotated[
    Literal["price", "usdprice"],
    Field(description="'price' = local currency (NGN), 'usdprice' = USD."),
]

Market = Annotated[Optional[str], Field(description="Exact market name, e.g. 'Jibia (CBM)'.")]
Admin1 = Annotated[Optional[str], Field(description="Exact state name, e.g. 'Katsina'.")]
PriceType = Annotated[
    Optional[Literal["Wholesale", "Retail"]],
    Field(description="Avoid mixing price tiers."),
]


class QueryCsvInput(BaseModel):
    sql_query: SqlQuery


class ListValuesInput(BaseModel):
    column: Column
    contains: Contains = None
    limit: int = Field(default=50, ge=1, le=200)


class PlotTimeSeriesInput(BaseModel):
    commodity: Commodity
    price_column: PriceColumn = "price"
    market: Market = None
    admin1: Admin1 = None
    pricetype: PriceType = "Wholesale"
    start_date: IsoDate = None
    end_date: IsoDate = None
