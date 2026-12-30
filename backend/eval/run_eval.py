import os
import json
import requests
from dotenv import load_dotenv
from google import genai

load_dotenv()

API_URL = "http://localhost:8000/query"
api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise ValueError("Missing GEMINI_API_KEY or GOOGLE_API_KEY in .env")

client = genai.Client(api_key=api_key)
JUDGE_MODELS = ["gemini-3.8-flash-lite", "gemini-2.5-flash", "gemini-3.8-flash"]
test_cases = [
    {
        "question": "What does PEAS stand for in intelligent agents?",
        "ground_truth": "PEAS stands for Performance Measure, Environment, Actuators, and Sensors."
    },
    {
        "question": "What does the BathroomController class do when person_detected is yes?",
        "ground_truth": "When person_detected is 'yes', light_controller prints 'Light: ON' and otherwise prints 'Light: OFF'."
    }
]

def judge(question: str, answer: str, contexts: list[str], ground_truth: str) -> dict:
    context_text = "\n\n".join(contexts)
    prompt = f"""You are a strict RAG evaluator. Score the following response on a scale from 0.0 to 1.0 for each metric.

Question: {question}
Ground Truth: {ground_truth}
Retrieved Context:
{context_text}
Generated Answer: {answer}

Metrics:
- faithfulness: Are all factual claims in the Generated Answer directly supported by the Retrieved Context? (0.0 to 1.0)
- answer_relevancy: Does the Generated Answer directly and completely address the Question? (0.0 to 1.0)
- context_recall: Does the Retrieved Context contain the information needed to produce the Ground Truth? (0.0 to 1.0)

Return ONLY valid JSON with keys: "faithfulness", "answer_relevancy", "context_recall".
Example: {{"faithfulness": 1.0, "answer_relevancy": 0.9, "context_recall": 1.0}}"""

    resp = None
    last_err = None
    for model_name in JUDGE_MODELS:
        try:
            print(f"    Trying judge model: {model_name}...")
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            break
        except Exception as e:
            last_err = e
            if any(code in str(e) for code in ("503", "404", "429")):
                print(f"    {model_name} unavailable, trying next...")
                continue
            raise
    if resp is None:
        raise last_err
    text = resp.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(text)

scores = {"faithfulness": [], "answer_relevancy": [], "context_recall": []}

for i, case in enumerate(test_cases, 1):
    print(f"[{i}/{len(test_cases)}] Querying: {case['question']}")
    resp = requests.post(API_URL, json={"question": case["question"]}, timeout=60)
    resp.raise_for_status()
    data = resp.json()

    answer = data.get("answer", "")
    contexts = [s.get("content") or s.get("text") or "" for s in data.get("sources", [])]

    result = judge(case["question"], answer, contexts, case["ground_truth"])
    print(f"  -> {result}")
    for k in scores:
        scores[k].append(float(result.get(k, 0.0)))

print("\n=== Evaluation Results (Average) ===")
for k, vals in scores.items():
    avg = sum(vals) / len(vals) if vals else 0.0
    print(f"{k}: {avg:.3f}")