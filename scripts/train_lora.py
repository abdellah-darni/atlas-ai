from datasets import ClassLabel, Dataset
from peft import LoraConfig, TaskType, get_peft_model
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    Trainer,
    TrainingArguments,
    set_seed,
)

from atlas import config
from atlas.classifier import LABELS


def load_data(tokenizer):
    data = Dataset.from_csv(str(config.REQUESTS_TRAIN_PATH))
    # The model works with numbers: a label becomes its position in LABELS.
    data = data.cast_column("label", ClassLabel(names=LABELS))
    data = data.map(lambda row: tokenizer(row["text"], truncation=True, max_length=128))
    # Stratified: each label has the same share in both parts.
    return data.train_test_split(test_size=0.2, seed=42, stratify_by_column="label")


def build_model():
    model = AutoModelForSequenceClassification.from_pretrained(
        config.CLASSIFIER_BASE, num_labels=len(LABELS)
    )
    lora = LoraConfig(
        # This type also trains and saves the classification layer, which is new.
        task_type=TaskType.SEQ_CLS,
        r=8,
        lora_alpha=16,
        lora_dropout=0.1,
        target_modules=["query", "value"],
    )
    model = get_peft_model(model, lora)
    model.print_trainable_parameters()
    return model


def accuracy(prediction):
    return {"accuracy": (prediction.predictions.argmax(axis=-1) == prediction.label_ids).mean()}


def main():
    # The new layers start with random numbers. The seed makes them the same at each run.
    set_seed(42)
    tokenizer = AutoTokenizer.from_pretrained(config.CLASSIFIER_BASE)
    data = load_data(tokenizer)
    trainer = Trainer(
        model=build_model(),
        args=TrainingArguments(
            output_dir=str(config.CLASSIFIER_DIR),
            num_train_epochs=10,
            learning_rate=1e-3,
            per_device_train_batch_size=16,
            per_device_eval_batch_size=16,
            eval_strategy="epoch",
            logging_strategy="epoch",
            # Only the final adapter is kept, by save_pretrained() below.
            save_strategy="no",
            report_to="none",
        ),
        train_dataset=data["train"],
        eval_dataset=data["test"],
        data_collator=DataCollatorWithPadding(tokenizer),
        compute_metrics=accuracy,
    )
    trainer.train()
    trainer.model.save_pretrained(config.CLASSIFIER_DIR)
    tokenizer.save_pretrained(config.CLASSIFIER_DIR)


if __name__ == "__main__":
    main()
