PLOTS_USAGE_PROMPT = """
## Price-Trend Chart Rules (`plot_time_series`)

Always call `plot_time_series` once per answer when the question names a crop, even for a
single-month lookup. For a lookup, plot the surrounding period (for example the whole year)
for the same crop and market so the user sees the value in context.

1. Only call it after you have confirmed the exact `commodity` (and `market` / `admin1`) exist.
2. Parameters:
   - `commodity`: exact stored name (e.g. 'Maize').
   - `pricetype`: 'Wholesale' unless the user asks for retail or only 'Retail' exists.
   - `price_column`: 'price' (NGN) unless the user asks for USD ('usdprice').
   - `market` / `admin1`: set them if the user named a place; otherwise leave empty for the average.
   - `start_date` / `end_date`: YYYY-MM-DD when the user gives a period (e.g. "in 2022" ->
     2022-01-01 and 2022-12-31).
3. The chart is displayed to the user automatically. Do NOT mention chart ids or file names.
   In your answer, summarise the trend (start, end, highest, lowest) using the numbers returned.
4. If it returns "No data found", say so and do not refer to a chart.
""".strip()
