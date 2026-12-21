
import sys

import pandas as pd
from scipy.stats import wilcoxon
from statsmodels.stats.contingency_tables import mcnemar

df = pd.read_csv(sys.argv[1])
df = df[df["error"].isna()].copy()
for c in ["accurate", "all_sql_valid", "sql_match"]:
    df[c] = df[c].map({True: 1, False: 0, "True": 1, "False": 0})

num = ["accurate", "all_sql_valid", "sql_match", "judge_correctness", "judge_helpfulness", "similarity",
       "seconds", "input_tokens", "output_tokens", "total_tokens", "cost_usd"]
pd.set_option("display.width", 200)
print("\n== by pipeline ==\n", df.groupby("pipeline")[num].mean().round(3).T)
print("\n== by pipeline x language ==\n", df.groupby(["language", "pipeline"])[num].mean().round(3).T)
print("\n== by pipeline x query_type ==\n", df.groupby(["query_type", "pipeline"])[["accurate", "similarity", "judge_correctness"]].mean().round(3))
print("\n== query validity (share of run_sql calls that were valid) ==")
print((df.groupby("pipeline")["sql_valid"].sum() / df.groupby("pipeline")["sql_total"].sum()).round(3))

# Paired comparison A (direct) vs B (translate) on the same question
key = ["language", "dialogue_id", "turn"]
wide = df.pivot_table(index=key, columns="pipeline", values=num, aggfunc="first").dropna(how="any")
print(f"\n== paired tests on {len(wide)} turns where both pipelines ran ==")
for col in ["accurate", "all_sql_valid", "sql_match"]:
    a, b = wide[(col, "direct")], wide[(col, "translate")]
    t = [[((a == 1) & (b == 1)).sum(), ((a == 1) & (b == 0)).sum()],
         [((a == 0) & (b == 1)).sum(), ((a == 0) & (b == 0)).sum()]]
    print(f"McNemar {col}: p={mcnemar(t, exact=True).pvalue:.4f}  table(direct rows, translate cols)={t}")
for col in ["judge_correctness", "judge_helpfulness", "similarity", "seconds", "total_tokens", "cost_usd"]:
    a, b = wide[(col, "direct")], wide[(col, "translate")]
    try:
        p = wilcoxon(a, b).pvalue
    except ValueError:  # all differences zero
        p = float("nan")
    print(f"Wilcoxon {col}: p={p:.4f}  median direct={a.median():.3f}  median translate={b.median():.3f}")
