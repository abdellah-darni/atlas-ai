import pytest

from atlas import agent, config, llm
from atlas.security import User

SALMA = User("salma", "client", 1)

LOAN_CALL = {
    "role": "assistant",
    "content": "",
    "tool_calls": [
        {
            "id": "call_1",
            "type": "function",
            "function": {
                "name": "simulate_credit",
                "arguments": '{"amount": 200000, "annual_rate": 4.5, "months": 240}',
            },
        }
    ],
}


def text_reply(text):
    return {"role": "assistant", "content": text}


@pytest.fixture
def play(monkeypatch):
    """Make the LLM give these replies in order. Returns the messages it received at each call."""

    def start(replies):
        replies = iter(replies)
        received = []

        def fake_chat(messages, tools=None):
            received.append(list(messages))
            reply = next(replies)
            yield reply["content"]
            return reply

        monkeypatch.setattr(llm, "chat", fake_chat)
        return received

    return start


def test_the_tool_result_goes_back_to_the_llm(play):
    received = play([LOAN_CALL, text_reply("Vous paierez 1265.30 DH par mois.")])
    conversation = agent.Conversation(SALMA)
    answer = "".join(conversation.ask("Combien pour 200 000 DH sur 20 ans à 4,5 % ?"))

    assert answer == "Vous paierez 1265.30 DH par mois."
    call, result = received[1][-2:]
    assert call == LOAN_CALL
    assert result["role"] == "tool"
    assert result["tool_call_id"] == "call_1"
    assert "1265.30 DH" in result["content"]
    assert conversation.steps == [("simulate_credit", "ok", result["content"])]


def test_the_loop_stops_after_max_steps(play):
    received = play([LOAN_CALL] * (config.MAX_STEPS + 1))
    conversation = agent.Conversation(SALMA)
    answer = "".join(conversation.ask("Combien ?"))

    assert len(received) == config.MAX_STEPS
    assert answer == agent.APOLOGY
    assert conversation.history[-1] == text_reply(agent.APOLOGY)


def test_the_next_question_comes_with_the_past_text_but_not_the_tool_calls(play):
    received = play([LOAN_CALL, text_reply("1265.30 DH."), text_reply("Avec plaisir.")])
    conversation = agent.Conversation(SALMA)
    list(conversation.ask("Combien ?"))
    list(conversation.ask("Merci"))

    assert received[-1][1:] == [
        {"role": "user", "content": "Combien ?"},
        text_reply("1265.30 DH."),
        {"role": "user", "content": "Merci"},
    ]
    assert conversation.steps == []


def test_only_the_recent_history_is_sent(play, monkeypatch):
    monkeypatch.setattr(config, "HISTORY_SIZE", 2)
    received = play([text_reply("Un."), text_reply("Deux."), text_reply("Trois.")])
    conversation = agent.Conversation(SALMA)
    for question in ["1 ?", "2 ?", "3 ?"]:
        list(conversation.ask(question))

    assert [m["content"] for m in received[-1][1:]] == ["2 ?", "Deux.", "3 ?"]
