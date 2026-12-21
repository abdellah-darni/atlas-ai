import streamlit as st

from atlas import config, db, security
from atlas.agent import Conversation

CARD_WARNING = (
    "Pour votre sécurité, ne saisissez jamais votre numéro de carte complet. "
    "Les 4 derniers chiffres suffisent."
)
STATUS_LABELS = {
    "ok": "effectué",
    "refused": "refusé",
    "invalid": "arguments invalides",
    "to_confirm": "à confirmer",
}


def show_login():
    with st.form("login"):
        username = st.text_input("Identifiant")
        password = st.text_input("Mot de passe", type="password")
        submitted = st.form_submit_button("Se connecter")
    if not submitted:
        return
    user = security.login(username, password)
    if user is None:
        st.error("Identifiant ou mot de passe incorrect.")
        return
    st.session_state.conversation = Conversation(user)
    # Run the page again from the top, this time with the chat instead of the form.
    st.rerun()


def show_chat(conversation):
    for message in conversation.history:
        st.chat_message(message["role"]).write(message["content"])

    typed = st.chat_input("Posez votre question")
    if typed:
        question = security.mask(typed)
        st.chat_message("user").write(question)
        if question != typed:
            st.warning(CARD_WARNING)
        st.chat_message("assistant").write_stream(conversation.ask(question))


def show_steps(steps):
    for tool, status, content in steps:
        with st.expander(f"{tool} : {STATUS_LABELS[status]}"):
            st.write(content)


st.title("Atlas AI")
if not config.DB_PATH.exists():
    db.reset()

if "conversation" in st.session_state:
    show_chat(st.session_state.conversation)
    show_steps(st.session_state.conversation.steps)
else:
    show_login()
