# Crop Price Assistant — Multilingual Agricultural Market 

An end-to-end conversational AI Agent and evaluation benchmark that answers agricultural market price queries in local languages (**Yorùbá** and **Igbo**) for local farmers, over the WFP Food Prices dataset. It uses a read-only **DuckDB MCP server** for SQL querying and interactive time-series plotting, comparing a **Direct Multilingual Agent** against a **Translate-Then-Call** pipeline.

---

## Architecture & Pipelines

The codebase implements and benchmarks two distinct agent architectures on top of a persistent FastMCP stdio connection:

1. **Direct Pipeline (`direct` / Pipeline A):** The LangChain agent ingests the user's Yorùbá or Igbo query directly, maps local crop and market terms to English database schema values via MCP tools, executes read-only DuckDB queries, and generates the final response directly in the user's language.
2. **Translate-Then-Call Pipeline (`translate` / Pipeline B):** A three-stage pipeline that translates the local-language question into English (`question_to_english`), runs an English-only agent over the MCP tools, and translates the final answer back into Yorùbá or Igbo (`answer_from_english`).

### Available MCP Tools (`tools/db_tools.py`)
* `get_csv_schema`: Inspects table columns, data types, row count, and date coverage.
* `list_values`: Queries distinct values for columns such as `commodity`, `market`, `admin1`, and `pricetype`.
* `query_csv`: Executes a validated, single-statement read-only DuckDB `SELECT` query.
* `plot_time_series`: Generates and saves JSON chart specs rendered into interactive Plotly figures in the Gradio UI.

---

## Project Structure

```text
Root Folder/
├── agent/
│   └── agent.py              # Persistent MCP client & LangChain 
├── app/
│   ├── charts.py             # Plotly time-series renderer with 
│   ├── gradio_app.py         # Bilingual Gradio chat interface & 
│   └── labels.py             # Static Yorùbá, Igbo, and English 
├── dataset/
│   ├── load_data.py          # Downloads WFP Nigeria food prices 
│   └── resource.csv          # Local WFP food price dataset
├── eval/
│   ├── analyze.py            # Paired statistical analysis 
│   ├── metrics.py            # Exact/numeric accuracy, SQL match, 
│   ├── run_experiment.py     # End-to-end benchmark runner across 
│   └── test.json           # Multi-turn evaluation benchmark 
├── outputs/
│   ├── charts/               # Generated chart JSON specs
│   ├── logs/                 # Gradio user study logs 
│   └── results/              # Benchmark CSV outputs and 
├── pipelines/
│   ├── __init__.py           # Pipeline factory 
│   ├── base.py               # Abstract Pipeline, TurnResult, and 
│   ├── direct.py             # Pipeline A implementation
│   ├── translatecall.py      # Pipeline B implementation
│   └── translator.py         # LLM translation wrappers
├── prompts/
│   ├── agentsprompt.py       # System prompts for direct vs. 
│   ├── judgeprompt.py        # LLM-as-a-Judge evaluation prompt
│   ├── plotprompt.py         # Time-series plotting instructions
│   ├── toolsprompt.py        # DuckDB tool usage rules
│   └── translprompt.py       # Translation prompts
├── schemas/
│   └── schema.py             # Pydantic schemas for MCP tool 
├── tools/
│   ├── db_tools.py           # FastMCP server exposing DuckDB & 
│   ├── toolsplot.py          # ChartSpecWriter
│   └── toolsutils.py         # MarketDataRepository
├── core.py                   # Paths, model constants, and API 
└── llm.py                    # ChatOpenAI client factory
```

---

## Setup & Installation

1. **Create and activate a virtual environment** (Python 3.12+):
   ```bash
   python -m venv chia
   source chia/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt 
   ```
   *(Note: `mlx-lm` is used by `LLMJudge` for local Apple Silicon inference; swap in an API-based judge in `eval/metrics.py` if running on Linux/CUDA.)*

3. **Configure environment variables:**
   Create a `.env` file in the project root:
   ```env
   OPENAI_API_KEY=your_openai_api_key
   HUGGING_FACE_TOKEN= your_token
   JUDGE_MODEL=mlx-community/Qwen2.5-7B-Instruct-4bit
   APP_PIPELINE=direct          # "direct" or "translate"
   MAX_TURNS_PER_SESSION=15
   ```

4. **Download the dataset:**
   ```bash
   python dataset/load_data.py
   ```
   This fetches the WFP Nigeria food prices CSV into `dataset/resource.csv`.

---

## Test Dialogues & System Outputs (Submission Reference)

Complete multi-turn test dialogues demonstrating how the system handles diverse user inputs can be found in the following locations:

- **Input Test Dialogues (`eval/test.json`):** Contains the multi-turn evaluation suite spanning **Yorùbá** and **Igbo** (e.g., `yo_01`, `yo_02`, etc.), complete with scenario titles, turn-by-turn user queries, context-awareness requirements, and per-turn evaluation rubrics.
- **System Outputs & Evaluation Logs (`outputs/results/`):** Contains the timestamped CSV run outputs evaluating every multi-turn dialogue across both the `direct` and `translate` pipelines. Each row records a full dialogue turn (`dialogue_id`, `title`, `turn`, `user_ts`, `bot_ts`) alongside:
  - `question` & `translated_question`: The user's original Yorùbá/Igbo input (and intermediate English translation for the `translate` pipeline).
  - `answer` & `answer_en`: The system's generated response in Yorùbá or Igbo (plus the English response before back-translation in `translate`).
  - `sql_generated` & `db_result`: The exact DuckDB SQL query executed by the agent and the verified database output returned by the MCP tools.
  - `rubric_criteria`, `pattern_match`, `judge_correctness`, `judge_helpfulness`, & `judge_rationale`: Turn-level rubric checks (query validity, correctness, context awareness) and LLM-as-a-Judge evaluation scores.
## Running the Interactive App

Note: `user_ts` and `bot_ts` are the user timestamp and the agent timestamp respectively.

Launch the Gradio web interface (defaults to `APP_PIPELINE=direct`):
```bash
python -m main.py
```
* **Features:** Language selection landing screen (`Yorùbá` / `Igbo`), localized example prompt chips, interactive Plotly price-trend charts, a toggle to switch between the local-language response and an English view, and built-in Trust/Clarity Likert rating collection.
* **Logs:** Session turns, ratings, and thumbs-up/down feedback are appended to `outputs/logs/` (`turns.jsonl`, `ratings.jsonl`, `feedback.jsonl`).

---

## Running Evaluations & Printing Results

### 1. Run the Benchmark Experiment, save and print the results
Execute and save the results of both `direct` and `translate` pipelines across the evaluation test set:
```bash
python3 -m eval.run_experiment --testset eval/test.json --pipelines direct translate
```
### Analyze & Save Statistical Comparisons
Run eval.analyze on any generated results CSV to compute breakdown metrics across pipelines, languages, and query types, along with paired McNemar and Wilcoxon signed-rank tests.
```bash
python -m eval.analyze outputs/results/run_20261205_134026.csv | tee outputs/results/analysis_20261205_134026.txt
```

```
