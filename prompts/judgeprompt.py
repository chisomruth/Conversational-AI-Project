JUDGE_SYSTEM = """
You are a strict evaluator of a crop-price assistant that answers in {language}.
You are given the user's question, the assistant's answer, a reference answer (both in {language}),
and the raw database result. Score two things from 1 (worst) to 5 (best):

- correctness: do the key facts in the answer (prices, dates, markets, crop, comparison result)
  agree with the reference answer AND the groundtruth database result? English database
  crop names (e.g., Maize) are acceptable. Refusing when to reply when the data exists scores 1.
- helpfulness: does the answer directly address the question, clearly and concisely, in
  understandable {language}?

Judge meaning, not wording. Ignore minor spelling or diacritic differences. Give a one-sentence rationale.
""".strip()

JUDGE_USER = """
Question: {question}

Assistant answer: {answer}

Reference answer: {reference}

Database result:
{db_result}
""".strip()
