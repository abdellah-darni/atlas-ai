from openai import OpenAI, omit

from atlas import config

client = OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)


def chat(messages, tools=None):
    """Yield the text as it arrives, then return the complete message, tool calls included."""
    stream = client.chat.completions.create(
        model=config.LLM_MODEL,
        messages=messages,
        tools=tools or omit,
        temperature=config.TEMPERATURE,
        stream=True,
    )
    text = ""
    calls = {}
    for chunk in stream:
        # The last chunk can hold only statistics, without any text.
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if delta.content:
            text += delta.content
            yield delta.content
        # A tool call arrives in pieces: the id and the name first, then the arguments bit by bit.
        for piece in delta.tool_calls or []:
            if piece.index not in calls:
                function = {"name": piece.function.name, "arguments": ""}
                calls[piece.index] = {"id": piece.id, "type": "function", "function": function}
            calls[piece.index]["function"]["arguments"] += piece.function.arguments or ""

    message = {"role": "assistant", "content": text}
    if calls:
        message["tool_calls"] = list(calls.values())
    return message
