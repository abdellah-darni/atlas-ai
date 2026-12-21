import functools

import torch
from peft import AutoPeftModelForSequenceClassification
from transformers import AutoTokenizer

from atlas import config

# When a message fits two labels:
# - anything the bank charges as a fee is "frais", even on a loan or a card, and even when
#   the message is only a question about its price
# - a loan's interest rate is "credit", and so is a loan instalment taken twice
LABELS = ["fraude", "frais", "carte", "credit", "compte", "autre"]


@functools.cache
def load_model():
    tokenizer = AutoTokenizer.from_pretrained(config.CLASSIFIER_DIR)
    # The adapter was trained for our labels. The base model expects 2 unless we say otherwise.
    model = AutoPeftModelForSequenceClassification.from_pretrained(
        config.CLASSIFIER_DIR, num_labels=len(LABELS)
    )
    return tokenizer, model


def classify(text):
    tokenizer, model = load_model()
    # Cut long messages at the same length as in training.
    inputs = tokenizer(text, truncation=True, max_length=128, return_tensors="pt")
    # Gradients are only useful for training.
    with torch.no_grad():
        scores = model(**inputs).logits[0]
    return LABELS[scores.argmax()]
