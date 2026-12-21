"""Data access. Loads the CSV once into an in-memory DuckDB table called `data`,
then locks the connection down so the LLM can only read."""

import re
import threading

import duckdb
import pandas as pd

from schemas.schema import PlotTimeSeriesInput


class MarketDataRepository:
    def __init__(self, csv_path: str, row_limit: int = 50):
        self.row_limit = row_limit
        self._lock = threading.Lock()
        self._con = duckdb.connect(":memory:")
        self._con.execute(
            f"""
            CREATE TABLE data AS
            SELECT * REPLACE (
                CAST(date AS DATE)       AS date,
                CAST(price AS DOUBLE)    AS price,
                CAST(usdprice AS DOUBLE) AS usdprice
            )
            FROM read_csv('{csv_path}', header=true, all_varchar=true)
            WHERE date NOT LIKE '#%'
            """
        )
        # the connection can no longer touch files or settings.
        self._con.execute("SET enable_external_access=false")
        self._con.execute("SET lock_configuration=true")

    def _validate(self, sql: str) -> str:
        sql = sql.strip().rstrip(";").strip()
        if not sql:
            raise ValueError("Empty query.")
        statements = self._con.extract_statements(sql)
        if len(statements) != 1:
            raise ValueError("Send exactly one statement.")
        if statements[0].type != duckdb.StatementType.SELECT:
            raise ValueError("Only SELECT queries are allowed.")
        return sql

    def query(self, sql: str) -> pd.DataFrame:
        sql = self._validate(sql)
        with self._lock:
            cur = self._con.cursor()
            try:
                df = cur.execute(f"SELECT * FROM ({sql}) AS q LIMIT {self.row_limit}").df()
            finally:
                cur.close()
        return df

    def query_markdown(self, sql: str) -> str:
        try:
            df = self.query(sql)
        except Exception as exc:  # invalid SQL, non-SELECT, binder errors ...
            return f"ERROR | {type(exc).__name__}: {exc}"
        return f"OK | rows={len(df)}\n{self._to_md(df)}"

    @staticmethod
    def _to_md(df: pd.DataFrame) -> str:
        if df.empty:
            return "(no rows)"
        df = df.copy()
        for col in df.select_dtypes(include=["datetime", "datetimetz"]).columns:
            df[col] = df[col].dt.strftime("%Y-%m-%d")
        return df.to_markdown(index=False)

    def get_schema(self) -> str:
        with self._lock:
            cur = self._con.cursor()
            schema = cur.execute("DESCRIBE data").df()[["column_name", "column_type"]]
            n, d0, d1 = cur.execute("SELECT count(*), min(date), max(date) FROM data").fetchone()
            cur.close()
        return f"Table: data ({n} rows, dates {d0} to {d1})\n{self._to_md(schema)}"

    def list_values(self, column: str, contains: str | None = None, limit: int = 50) -> str:
        if not re.fullmatch(r"[a-z0-9_]+", column):  # column is also Literal-checked upstream
            return "ERROR | bad column"
        where, params = "", []
        if contains:
            where, params = f"WHERE {column} ILIKE ?", [f"%{contains}%"]
        sql = (
            f"SELECT {column}, count(*) AS n_rows FROM data {where} "
            f"GROUP BY {column} ORDER BY n_rows DESC LIMIT {int(limit)}"
        )
        with self._lock:
            cur = self._con.cursor()
            try:
                df = cur.execute(sql, params).df()
            finally:
                cur.close()
        return f"OK | rows={len(df)}\n{self._to_md(df)}"

    def fetch_time_series(self, params: PlotTimeSeriesInput) -> pd.DataFrame:
        conds, args = ["commodity = ?"], [params.commodity]
        for col, val in (("market", params.market), ("admin1", params.admin1),
                         ("pricetype", params.pricetype)):
            if val:
                conds.append(f"{col} = ?")
                args.append(val)
        if params.start_date:
            conds.append("date >= CAST(? AS DATE)")
            args.append(params.start_date)
        if params.end_date:
            conds.append("date <= CAST(? AS DATE)")
            args.append(params.end_date)

        sql = f"""
            SELECT date, AVG({params.price_column}) AS avg_price,
                   MAX(unit) AS unit, MAX(currency) AS currency
            FROM data WHERE {" AND ".join(conds)}
            GROUP BY date ORDER BY date
        """
        with self._lock:
            cur = self._con.cursor()
            try:
                df = cur.execute(sql, args).df()
            finally:
                cur.close()
        if not df.empty:
            df["date"] = pd.to_datetime(df["date"])
        return df
