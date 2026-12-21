import csv
from collections import Counter

import pytest

from atlas import config
from atlas.classifier import LABELS


def read_requests(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


@pytest.mark.parametrize(
    "path, minimum", [(config.REQUESTS_TRAIN_PATH, 80), (config.REQUESTS_TEST_PATH, 10)]
)
def test_each_label_is_known_and_has_enough_messages(path, minimum):
    counts = Counter(request["label"] for request in read_requests(path))
    assert set(counts) == set(LABELS)
    assert min(counts.values()) >= minimum


def test_no_message_is_in_both_files():
    # A message seen in training would make the test too easy, even with other capital letters.
    train, test = (
        {request["text"].strip().lower() for request in read_requests(path)}
        for path in (config.REQUESTS_TRAIN_PATH, config.REQUESTS_TEST_PATH)
    )
    assert not train & test
