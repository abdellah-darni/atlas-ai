import pytest

from atlas import agent, config, db, llm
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

BLOCK_CALL = {
    "role": "assistant",
    "content": "",
    "tool_calls": [
        {
            "id": "call_1",
            "type": "function",
            "function": {"name": "block_card", "arguments": '{"last4": "4412"}'},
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


def salma_card_status():
    [card] = db.execute("SELECT status FROM cards WHERE client_id = 1")
    return card["status"]


def test_the_card_stays_active_until_the_digits_are_right(play):
    play([BLOCK_CALL, text_reply("Confirmez avec les 4 derniers chiffres.")])
    conversation = agent.Conversation(SALMA)
    list(conversation.ask("Bloque ma carte 4412"))
    assert salma_card_status() == "active"

    assert conversation.confirm("1187") is False
    assert salma_card_status() == "active"

    assert conversation.confirm("4412") is True
    assert salma_card_status() == "blocked"
    assert "4412 est bloquée" in conversation.history[-1]["content"]
    assert conversation.pending is None

    log = db.execute("SELECT tool, status FROM audit_log ORDER BY id")
    assert log == [
        {"tool": "block_card", "status": "to_confirm"},
        {"tool": "block_card", "status": "ok"},
    ]


def test_a_new_question_clears_the_pending_action(play):
    play([BLOCK_CALL, text_reply("Confirmez."), text_reply("D'accord.")])
    conversation = agent.Conversation(SALMA)
    list(conversation.ask("Bloque ma carte 4412"))
    assert conversation.pending == ("block_card", '{"last4": "4412"}')

    list(conversation.ask("Finalement, non"))
    assert conversation.pending is None
    assert salma_card_status() == "active"


def test_cancel_leaves_the_card_active_and_says_so_in_the_chat(play):
    play([BLOCK_CALL, text_reply("Confirmez.")])
    conversation = agent.Conversation(SALMA)
    list(conversation.ask("Bloque ma carte 4412"))
    conversation.cancel()

    assert conversation.pending is None
    assert salma_card_status() == "active"
    assert conversation.history[-2:] == [
        {"role": "user", "content": "Je n'ai pas confirmé."},
        text_reply("D'accord, la carte n'est pas bloquée."),
    ]
