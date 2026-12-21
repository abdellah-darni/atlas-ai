from dataclasses import replace

import mlflow
import streamlit as st

from atlas import config, db, security
from atlas.agent import Conversation

CARD_WARNING = (
    "Pour votre sécurité, ne saisissez jamais votre numéro de carte complet. "
    "Les 4 derniers chiffres suffisent."
)
WELCOME = """Bonjour, je suis Atlas AI. Vous pouvez me demander par exemple :
- « Combien coûte la carte Gold ? »
- « Quel est le solde de mes comptes ? »
- « J'ai perdu ma carte, aidez-moi à la bloquer. »
"""
AVATARS = {"assistant": "🏦", "user": "👤"}
STATUS_LABELS = {
    "ok": "effectué",
    "refused": "refusé",
    "invalid": "arguments invalides",
    "to_confirm": "à confirmer",
}
ROLE_LABELS = {"client": "client", "conseiller": "conseiller", "conformite": "conformité"}


# Streamlit runs the page again at each click. The cache makes this run only once.
@st.cache_resource
def start_tracing():
    mlflow.set_experiment("atlas-ai")
    mlflow.openai.autolog()


def show_login():
    with st.form("login"):
        username = st.text_input("Identifiant")
        password = st.text_input("Mot de passe", type="password")
        submitted = st.form_submit_button("Se connecter", type="primary")
    if not submitted:
        return
    user = security.login(username, password)
    if user is None:
        st.error("Identifiant ou mot de passe incorrect.")
        return
    st.session_state.conversation = Conversation(user)
    # Run the page again from the top, this time with the chat instead of the form.
    st.rerun()


def show_user(user):
    name = user.username
    if user.role == "client":
        name = db.execute("SELECT name FROM clients WHERE id = ?", user.client_id)[0]["name"]
    st.sidebar.write(name)
    st.sidebar.caption(ROLE_LABELS[user.role])
    if st.sidebar.button("Se déconnecter"):
        st.session_state.clear()
        st.rerun()


def choose_client(adviser):
    """Return the adviser with the client_id of the client chosen in the sidebar."""
    clients = db.execute("SELECT id, name FROM clients WHERE adviser = ?", adviser.username)
    client = st.sidebar.selectbox("Client", clients, format_func=lambda c: c["name"])
    return replace(adviser, client_id=client["id"])


def wait_for_answer(pieces):
    """Yield the answer as it arrives, with a spinner until its first words."""
    with st.spinner("Atlas AI réfléchit…"):
        # Qwen sends blank lines before it calls a tool: they are not the answer yet.
        first = next((piece for piece in pieces if piece.strip()), "")
    yield first
    yield from pieces


def show_chat(conversation):
    for message in conversation.history:
        st.chat_message(message["role"], avatar=AVATARS[message["role"]]).write(message["content"])

    typed = st.chat_input("Posez votre question")
    if typed:
        question = security.mask(typed)
        st.chat_message("user", avatar=AVATARS["user"]).write(question)
        if question != typed:
            st.warning(CARD_WARNING)
        # The spinner goes inside the message only if the message is opened with "with".
        with st.chat_message("assistant", avatar=AVATARS["assistant"]):
            st.write_stream(wait_for_answer(conversation.ask(question)))
    elif conversation.user.role == "client" and not conversation.history:
        # Only displayed: the LLM does not need it in the history.
        st.chat_message("assistant", avatar=AVATARS["assistant"]).write(WELCOME)


def show_steps(steps):
    for tool, status, content in steps:
        with st.expander(f"{tool} : {STATUS_LABELS[status]}"):
            st.text(content)


def show_confirmation(conversation):
    with st.container(border=True):
        st.warning(
            "Le blocage d'une carte est définitif. "
            "Pour confirmer, retapez les 4 derniers chiffres de la carte."
        )
        with st.form("confirmation", clear_on_submit=True, border=False):
            last4 = st.text_input("4 derniers chiffres de la carte", max_chars=4)
            with st.container(horizontal=True):
                submitted = st.form_submit_button("Bloquer la carte", type="primary")
                cancelled = st.form_submit_button("Annuler")
        if cancelled:
            conversation.cancel()
            st.rerun()
        if not submitted:
            return
        if conversation.confirm(last4):
            # confirm() also returns True when the client has no card with these digits.
            if "est bloquée" in conversation.history[-1]["content"]:
                st.session_state.success = "Carte bloquée."
            # Run the page again, to show the result in the chat instead of this form.
            st.rerun()
        st.error("Ces chiffres ne sont pas ceux de la carte à bloquer. Rien n'a été bloqué.")


st.set_page_config(page_title="Atlas AI · Banque Atlas Finance", page_icon="🏦")
st.title("Atlas AI")
st.caption("L'assistant de la Banque Atlas Finance")
start_tracing()
if not config.DB_PATH.exists():
    db.reset()

if "conversation" in st.session_state:
    user = st.session_state.conversation.user
    show_user(user)
    if user.role == "conseiller":
        chosen = choose_client(user)
        # A new conversation, so one client's balance never stays in another client's chat.
        if chosen != user:
            st.session_state.conversation = Conversation(chosen)
    show_chat(st.session_state.conversation)
    if st.session_state.conversation.pending:
        show_confirmation(st.session_state.conversation)
    if "success" in st.session_state:
        st.success(st.session_state.pop("success"))
    show_steps(st.session_state.conversation.steps)
else:
    show_login()
