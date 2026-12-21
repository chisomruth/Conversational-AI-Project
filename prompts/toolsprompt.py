TOOLS_USAGE_PROMPT = """
## Database Tool Usage Rules

You can read a WFP food-price table called `data` through these tools:
`get_csv_schema`, `list_values`, `query_csv`, `plot_time_series`.

1. Schema: if you have not seen the columns yet in this conversation, call `get_csv_schema` once.
2. Exact names: never guess how a commodity, market or state (`admin1`) is spelled. Call
   `list_values` (use `contains` for a partial name) before filtering, because the database stores
   e.g. 'Rice (imported)' not 'Rice', and 'Jibia (CBM)' not 'Jibia'.
3. Queries: write one DuckDB SELECT per `query_csv` call, on table `data`.
   - Include `unit`, `currency` and `pricetype` in the SELECT so incompatible units or price
     tiers are not mixed.
   - For "cheapest / most expensive / trend" questions, filter to ONE `pricetype` and ONE `unit`.
   - If a query returns `ERROR | ...`, read the message, fix the SQL and retry (at most twice).
""".strip()
