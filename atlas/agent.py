import json

import mlflow
from mlflow.entities import SpanType

from atlas import config, llm, tools

APOLOGY = "Désolé, je n'ai pas réussi à répondre. Pouvez-vous reformuler votre question ?"


class Conversation:
    def __init__(self, user):
        self.user = user
        # What the user and the assistant said. Tool calls are not kept, so prompts stay short.
        self.history = []
        # The (tool, status, content) of each tool call for the last question.
        self.steps = []
        # The (tool, arguments) of an irreversible action that waits for the user, or None.
        self.pending = None

    # The trace records the question as it is received, so the page must mask it first.
    @mlflow.trace(span_type=SpanType.AGENT, output_reducer="".join)
    def ask(self, question):
        """Yield the answer as it arrives. The LLM chooses the tools, tools.run() runs them."""
        self.steps = []
        self.pending = None
        prompt = config.PROMPT_PATH.read_text(encoding="utf-8").format(role=self.user.role)
        messages = [
            {"role": "system", "content": prompt},
            *self.history[-config.HISTORY_SIZE :],
            {"role": "user", "content": question},
        ]

        for _ in range(config.MAX_STEPS):
            reply = yield from llm.chat(messages, tools.SCHEMAS)
            if "tool_calls" not in reply:
                self.save(question, reply["content"])
                return
            messages.append(reply)
            for call in reply["tool_calls"]:
                messages.append(self.run_tool(call))

        yield APOLOGY
        self.save(question, APOLOGY)

    def run_tool(self, call):
        name = call["function"]["name"]
        arguments = call["function"]["arguments"]
        status, content = tools.run(self.user, name, arguments)
        self.steps.append((name, status, content))
        if status == "to_confirm":
            self.pending = (name, arguments)
        return {"role": "tool", "tool_call_id": call["id"], "content": content}

    def confirm(self, last4):
        """Run the pending action if the digits are right. Only the page calls this."""
        name, arguments = self.pending
        if last4 != json.loads(arguments)["last4"]:
            return False
        self.pending = None
        status, content = tools.run(self.user, name, arguments, confirmed=True)
        self.steps.append((name, status, content))
        # Saved as a question and its answer, because some models refuse two answers in a row.
        self.save(f"Je confirme avec les 4 derniers chiffres : {last4}.", content)
        return True

    def cancel(self):
        """Drop the pending action. Only the page calls this."""
        self.pending = None
        self.save("Je n'ai pas confirmé.", "D'accord, la carte n'est pas bloquée.")

    def save(self, question, answer):
        # Saved together: if the LLM fails, no question stays in the history without its answer.
        self.history.append({"role": "user", "content": question})
        self.history.append({"role": "assistant", "content": answer})
