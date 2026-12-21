"""Run the 20-dialogue (60-turn) rubric-annotated multi-turn experiment.

Usage:
    python3 -m eval.run_experiment --testset eval/test.json --pipelines direct translate
"""

import argparse
import asyncio
import csv
import io
import json
import re
import time
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

import pandas as pd
from scipy.stats import wilcoxon
from statsmodels.stats.contingency_tables import mcnemar

from agent.agent import AgentRuntime
from core import AGENT_MODEL, DATA_CSV, JUDGE_MODEL, RESULTS_DIR, ROOT
from eval.metrics import LLMJudge
from pipelines import PIPELINES, Translator, build_pipeline
from tools.toolsutils import MarketDataRepository

FIELDS = [
    "language", "pipeline", "dialogue_id", "title", "turn", "user_ts", "bot_ts",
    "question", "translated_question", "answer", "answer_en", "rubric_criteria",
    "db_result", "sql_generated", "sql_total", "sql_valid", "all_sql_valid",
    "pattern_match", "judge_correctness", "judge_helpfulness", "judge_rationale",
    "seconds", "input_tokens", "output_tokens", "total_tokens", "cost_usd",
    "step_usage", "error",
]


def check_pattern(sql_queries: list[str], tool_names: list[str], pattern: str) -> bool:
    if pattern == "NONE":
        return True
    combined = " | ".join((sql_queries or []) + (tool_names or []))
    return bool(re.search(pattern, combined, flags=re.IGNORECASE | re.DOTALL))


def execute_sql_for_judge(repo: MarketDataRepository, sql_queries: list[str]) -> str:
    """Run the agent's SQL queries against DuckDB so LLMJudge sees verified ground-truth numbers."""
    if not sql_queries:
        return "(No SQL query executed — check if out-of-scope refusal or schema lookup)"
    outputs = []
    for q in sql_queries:
        try:
            md = repo.query_markdown(q)
            outputs.append(f"SQL: {q}\nResult:\n{md}")
        except Exception as exc:
            outputs.append(f"SQL: {q}\nError: {exc}")
    return "\n\n".join(outputs)


def format_rubric_inputs(
    repo: MarketDataRepository,
    history: list[dict],
    rubric: dict,
    expected_pattern: str,
    sql_queries: list[str],
) -> tuple[str, str]:
    """Build reference rubric text and verified DuckDB execution result for LLMJudge.score()."""
    hist_str = (
        " | ".join(f"T{h['turn']} User: {h['q']} -> Bot: {h['a']}" for h in history)
        if history else "First turn"
    )
    rubric_text = (
        f"Rubric Criteria:\n"
        f"- Query validity: {rubric['query_validity']}\n"
        f"- Correctness: {rubric['correctness']}\n"
        f"- Context awareness: {rubric['context_awareness']}\n"
        f"- Expected SQL pattern: {expected_pattern}"
    )
    db_output = execute_sql_for_judge(repo, sql_queries)
    db_context = f"Prior dialogue: {hist_str}\n\nVerified Database Output:\n{db_output}"
    return rubric_text, db_context


def save_and_print_summary(csv_path: Path, summary_txt_path: Path, stats_json_path: Path) -> None:
    df = pd.read_csv(csv_path)
    df = df[df["error"].isna()].copy()
    for c in ["all_sql_valid", "pattern_match"]:
        df[c] = df[c].map({True: 1, False: 0, "True": 1, "False": 0})

    num = [
        "pattern_match", "all_sql_valid", "judge_correctness", "judge_helpfulness",
        "seconds", "input_tokens", "output_tokens", "total_tokens", "cost_usd",
    ]
    pd.set_option("display.width", 200)

    by_pipe = df.groupby("pipeline")[num].mean().round(3).T
    by_lang_pipe = df.groupby(["language", "pipeline"])[num].mean().round(3).T

    stats_payload = {
        "mean_by_pipeline": by_pipe.to_dict(),
        "mean_by_language_pipeline": {f"{k[0]}_{k[1]}": v for k, v in by_lang_pipe.to_dict().items()},
        "paired_tests": {},
    }

    buf = io.StringIO()
    with redirect_stdout(buf):
        print("== Mean by Pipeline ==\n", by_pipe)
        print("\n== Mean by Language x Pipeline ==\n", by_lang_pipe)

        wide = df.pivot_table(
            index=["language", "dialogue_id", "turn"], columns="pipeline", values=num, aggfunc="first"
        ).dropna(how="any")

        if len(wide) > 0 and "direct" in df["pipeline"].values and "translate" in df["pipeline"].values:
            print(f"\n== Paired Statistical Tests (N={len(wide)} turns) ==")
            for col in ["pattern_match", "all_sql_valid"]:
                a, b = wide[(col, "direct")], wide[(col, "translate")]
                t = [
                    [int(((a == 1) & (b == 1)).sum()), int(((a == 1) & (b == 0)).sum())],
                    [int(((a == 0) & (b == 1)).sum()), int(((a == 0) & (b == 0)).sum())],
                ]
                pval = float(mcnemar(t, exact=True).pvalue)
                print(f"McNemar {col}: p={pval:.4f}  table={t}")
                stats_payload["paired_tests"][f"mcnemar_{col}"] = {"p_value": round(pval, 4), "table": t}

            for col in ["judge_correctness", "judge_helpfulness", "seconds", "total_tokens"]:
                a, b = wide[(col, "direct")], wide[(col, "translate")]
                try:
                    pval = float(wilcoxon(a, b).pvalue)
                except ValueError:
                    pval = float("nan")
                med_a, med_b = float(a.median()), float(b.median())
                print(f"Wilcoxon {col}: p={pval:.4f}  median direct={med_a:.3f}  median translate={med_b:.3f}")
                stats_payload["paired_tests"][f"wilcoxon_{col}"] = {
                    "p_value": None if pd.isna(pval) else round(pval, 4),
                    "median_direct": round(med_a, 3),
                    "median_translate": round(med_b, 3),
                }

    report_text = buf.getvalue()
    print("\n" + report_text)

    summary_txt_path.write_text(report_text, encoding="utf-8")
    stats_json_path.write_text(json.dumps(stats_payload, indent=2), encoding="utf-8")


async def main(args):
    with open(args.testset, "r", encoding="utf-8") as f:
        dialogues = json.load(f)
    if args.limit_dialogues:
        dialogues = dialogues[: args.limit_dialogues]

    stamp = time.strftime("%Y%m%d_%H%M%S")
    out_csv = Path(args.out or RESULTS_DIR / f"rubric_run_{stamp}.csv")
    out_summary_txt = out_csv.with_name(f"rubric_summary_{stamp}.txt")
    out_stats_json = out_csv.with_name(f"rubric_stats_{stamp}.json")

    logs_dir = ROOT / "outputs" / "logs"
    out_jsonl = logs_dir / f"rubric_eval_{stamp}.jsonl"
    out_txt = logs_dir / f"rubric_transcripts_{stamp}.txt"

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    repo = MarketDataRepository(str(DATA_CSV), row_limit=20)
    judge, translator = LLMJudge(), Translator()
    print(f"agent={AGENT_MODEL} judge={JUDGE_MODEL} -> {out_csv}")

    with out_csv.open("w", newline="", encoding="utf-8") as cf, \
         out_jsonl.open("w", encoding="utf-8") as jf, \
         out_txt.open("w", encoding="utf-8") as tf:
        writer = csv.DictWriter(cf, fieldnames=FIELDS)
        writer.writeheader()

        async with AgentRuntime() as rt:
            for dlg in dialogues:
                language = dlg["lang"]
                dialogue_id = dlg["id"]
                for pipe_name in args.pipelines:
                    pipe = build_pipeline(pipe_name, rt, language, translator)
                    session = f"{dialogue_id}-{pipe_name}-{int(time.time())}"
                    history = []

                    tf.write(f"=== {dialogue_id}: {dlg['title']} ({language}) | pipeline={pipe_name} ===\n")

                    for turn in sorted(dlg["turns"], key=lambda x: int(x["turn_id"])):
                        t_id = turn["turn_id"]
                        q = turn["user_message"]
                        user_ts = datetime.now().strftime("%H:%M:%S")
                        tf.write(f"{user_ts} User: {q}\n")

                        rec = {
                            "language": language, "pipeline": pipe_name, "dialogue_id": dialogue_id,
                            "title": dlg["title"], "turn": t_id, "user_ts": user_ts, "question": q, "error": "",
                        }
                        try:
                            res = await pipe.run_turn(session, q)
                            bot_ts = datetime.now().strftime("%H:%M:%S")
                            tf.write(f"{bot_ts} Bot: {res.answer}\n")

                            pat_ok = check_pattern(res.sql_queries, res.tool_names, turn["expected_query_pattern"])
                            rubric_text, db_ctx = format_rubric_inputs(
                                repo, history, turn["rubric"], turn["expected_query_pattern"], res.sql_queries
                            )
                            j = await judge.score(language, q, res.answer, rubric_text, db_ctx)

                            rec.update(
                                bot_ts=bot_ts,
                                translated_question=res.translated_question or "",
                                answer=res.answer,
                                answer_en=res.answer_en or "",
                                rubric_criteria=rubric_text,
                                db_result=db_ctx,
                                sql_generated=" || ".join(res.sql_queries),
                                sql_total=res.sql_total,
                                sql_valid=res.sql_valid,
                                all_sql_valid=(res.sql_valid == res.sql_total) if res.sql_total else "",
                                pattern_match=pat_ok,
                                judge_correctness=j.correctness,
                                judge_helpfulness=j.helpfulness,
                                judge_rationale=j.rationale,
                                seconds=round(res.seconds, 2),
                                input_tokens=res.input_tokens,
                                output_tokens=res.output_tokens,
                                total_tokens=res.total_tokens,
                                cost_usd=round(res.cost_usd, 6),
                                step_usage=json.dumps([[s.name, s.input_tokens, s.output_tokens, round(s.seconds, 2)] for s in res.steps]),
                            )
                            history.append({"turn": t_id, "q": q, "a": res.answer})
                        except Exception as exc:
                            rec["error"] = f"{type(exc).__name__}: {exc}"

                        writer.writerow(rec); cf.flush()
                        jf.write(json.dumps({**rec, "rubric": turn["rubric"]}, ensure_ascii=False) + "\n"); jf.flush()
                        print(
                            f"{language:7} {pipe_name:9} {dialogue_id} t{t_id} "
                            f"pat={rec.get('pattern_match')} corr={rec.get('judge_correctness')} "
                            f"help={rec.get('judge_helpfulness')} s={rec.get('seconds')} {rec['error'][:50]}"
                        )
                    tf.write("\n")

    save_and_print_summary(out_csv, out_summary_txt, out_stats_json)
    print(f"\nSaved CSV:          {out_csv}")
    print(f"Saved Summary TXT:  {out_summary_txt}")
    print(f"Saved Stats JSON:   {out_stats_json}")
    print(f"Saved JSONL:        {out_jsonl}")
    print(f"Saved Transcripts:  {out_txt}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--testset", default="eval/test.json")
    ap.add_argument("--pipelines", nargs="+", default=list(PIPELINES), choices=list(PIPELINES))
    ap.add_argument("--limit-dialogues", type=int, default=0)
    ap.add_argument("--out", default="")
    asyncio.run(main(ap.parse_args()))