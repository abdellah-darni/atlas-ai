import csv
import time

import mlflow
from sklearn.metrics import accuracy_score, classification_report, f1_score

from atlas import config, llm
from atlas.classifier import LABELS, classify

PROMPT_PATH = config.ROOT / "prompts" / "classify_v1.md"


def classify_with_prompt(text):
    messages = [
        {"role": "system", "content": PROMPT_PATH.read_text(encoding="utf-8")},
        {"role": "user", "content": text},
    ]
    return "".join(llm.chat(messages)).strip().lower()


def evaluate(name, method, params, requests):
    # The first call loads the model. It must not count in the time per message.
    method("Bonjour")
    start = time.perf_counter()
    answers = [method(request["text"]) for request in requests]
    seconds = time.perf_counter() - start

    expected = [request["label"] for request in requests]
    metrics = {
        "accuracy": accuracy_score(expected, answers),
        # With labels, an answer that is not a label is a mistake but not one more label to average.
        "macro_f1": f1_score(expected, answers, labels=LABELS, average="macro", zero_division=0),
        "not_a_label": sum(answer not in LABELS for answer in answers),
        "seconds_per_message": seconds / len(requests),
    }
    report = classification_report(expected, answers, labels=LABELS, zero_division=0)
    with mlflow.start_run(run_name=name):
        mlflow.log_params(params)
        mlflow.log_metrics(metrics)
        mlflow.log_text(report, "report_per_label.txt")

    print(f"\n{name}: {metrics}\n{report}")
    for request, answer in zip(requests, answers):
        if answer != request["label"]:
            print(f"expected {request['label']}, got {answer}: {request['text']}")


def main():
    mlflow.set_experiment("atlas-classifiers")
    with config.REQUESTS_TEST_PATH.open(encoding="utf-8", newline="") as file:
        requests = list(csv.DictReader(file))

    evaluate("lora", classify, {"model": config.CLASSIFIER_BASE}, requests)
    prompt_params = {
        "model": config.LLM_MODEL,
        "temperature": config.TEMPERATURE,
        "prompt": PROMPT_PATH.name,
    }
    evaluate("prompt", classify_with_prompt, prompt_params, requests)


if __name__ == "__main__":
    main()
