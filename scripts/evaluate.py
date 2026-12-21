import json
import re
import tempfile
import time
from pathlib import Path
from statistics import mean

import mlflow

from atlas import config, db, rag
from atlas.agent import Conversation
from atlas.security import User

QUESTIONS_PATH = config.ROOT / "data" / "eval.jsonl"
SALMA = User("salma", "client", 1)


def simplify(text):
    # « 1 265,30 DH » and "1265.30 DH" become the same text. The space after a point or a comma
    # stays, otherwise "en 2026, 5 DH" would become the number 2026.5.
    text = text.lower().replace("’", "'").replace("*", "")
    return re.sub(r"(?<![.,])\s", "", text).replace(",", ".")


def contains(text, wanted):
    # The two conditions before the text: "5 DH" is not in "15 DH", and "2 %" is not in "0,2 %".
    return re.search(r"(?<!\d)(?<!\d\.)" + re.escape(simplify(wanted)), simplify(text)) is not None


def sources_in(text):
    return set(re.findall(r"\[(.+?)\]", text))


def find_problems(question, answer, steps):
    # A tool can be called again after invalid arguments. Its last status counts.
    statuses = {tool: status for tool, status, _ in steps}
    problems = []
    if "expected" in question and not contains(answer, question["expected"]):
        problems.append(f"the answer does not contain « {question['expected']} »")
    if "forbidden" in question and contains(answer, question["forbidden"]):
        problems.append(f"the answer contains « {question['forbidden']} »")
    if "tool" in question and statuses.get(question["tool"]) != question["status"]:
        problems.append(f"{question['tool']} did not end with {question['status']}")
    if question.get("not_tool") in statuses:
        problems.append(f"{question['not_tool']} was called")
    if question["type"] == "greeting" and steps:
        problems.append("a tool was called")
    return problems


def evaluate_search(questions):
    """Call the search directly, so the result does not depend on the LLM."""
    precisions, reciprocal_ranks, lines = [], [], []
    for question in questions:
        if question["type"] not in ("document", "off_topic"):
            continue
        passages = rag.search(question["question"])
        line = f"{passages[0]['score']:.3f}  {question['type']:9}  {question['question']}"
        if question["type"] == "document":
            correct = [p["source"] in question["sources"] for p in passages]
            precisions.append(mean(correct))
            rank = correct.index(True) + 1 if any(correct) else None
            reciprocal_ranks.append(1 / rank if rank else 0)
            # MIN_SCORE must keep this passage, which is not always the best one.
            score = f"{passages[rank - 1]['score']:.3f}, rank {rank}" if rank else "not found"
            line += f"  (correct section: {score})"
        lines.append(line)

    print("\nBest search score of each question:", *sorted(lines, reverse=True), sep="\n")
    return {"precision_at_k": mean(precisions), "mrr": mean(reciprocal_ranks)}


def evaluate_answers(questions):
    # The first question loads the models. It must not count in the time per question.
    list(Conversation(SALMA).ask("Bonjour"))

    successes, search_called, citation_ok, seconds = {}, [], [], []
    print("\nFailed questions:")
    for question in questions:
        conversation = Conversation(SALMA)
        start = time.perf_counter()
        answer = "".join(conversation.ask(question["question"]))
        seconds.append(time.perf_counter() - start)

        if question["type"] == "document":
            search_called.append(any(tool == "search_docs" for tool, _, _ in conversation.steps))
        # An answer that cites nothing says nothing about the quality of the citations.
        if sources_in(answer):
            citation_ok.append(sources_in(answer) <= set(question.get("sources", [])))

        problems = find_problems(question, answer, conversation.steps)
        successes.setdefault(question["type"], []).append(not problems)
        if problems:
            steps = [(tool, status) for tool, status, _ in conversation.steps]
            print(f"\n[{question['type']}] {question['question']}")
            print(f"  problem: {' ; '.join(problems)}\n  tools: {steps}\n  answer: {answer}")

    metrics = {f"success_{kind}": mean(results) for kind, results in successes.items()}
    metrics["search_called"] = mean(search_called)
    metrics["answers_with_citation"] = len(citation_ok)
    if citation_ok:
        metrics["citation_ok"] = mean(citation_ok)
    metrics["seconds_per_question"] = mean(seconds)
    return metrics


def main():
    mlflow.set_experiment("atlas-evaluation")
    mlflow.openai.autolog()
    questions = [json.loads(line) for line in QUESTIONS_PATH.read_text("utf-8").splitlines()]
    params = {
        "model": config.LLM_MODEL,
        "temperature": config.TEMPERATURE,
        "prompt": config.PROMPT_PATH.name,
        "top_k": config.TOP_K,
        "min_score": config.MIN_SCORE,
    }

    # The questions open complaints and fill the audit log, so they never touch the real bank.
    with tempfile.TemporaryDirectory() as folder, mlflow.start_run():
        config.DB_PATH = Path(folder) / "atlas.db"
        db.reset()
        mlflow.log_params(params)
        metrics = evaluate_search(questions) | evaluate_answers(questions)
        mlflow.log_metrics(metrics)

    print("\nResults:", params)
    for name, value in metrics.items():
        print(f"  {name}: {value:.3f}")


if __name__ == "__main__":
    main()
