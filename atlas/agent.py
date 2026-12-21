from atlas import config, llm, tools

APOLOGY = "Désolé, je n'ai pas réussi à répondre. Pouvez-vous reformuler votre question ?"


class Conversation:
    def __init__(self, user):
        self.user = user
        # What the user and the assistant said. Tool calls are not kept, so prompts stay short.
        self.history = []
        # The (tool, status, content) of each tool call for the last question.
        self.steps = []

    def ask(self, question):
        """Yield the answer as it arrives. The LLM chooses the tools, tools.run() runs them."""
        self.steps = []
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
        status, content = tools.run(self.user, name, call["function"]["arguments"])
        self.steps.append((name, status, content))
        return {"role": "tool", "tool_call_id": call["id"], "content": content}

    def save(self, question, answer):
        # Saved together: if the LLM fails, no question stays in the history without its answer.
        self.history.append({"role": "user", "content": question})
        self.history.append({"role": "assistant", "content": answer})
