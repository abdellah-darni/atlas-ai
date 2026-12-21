# Draws docs/images/architecture.svg, the diagram shown in the README.
#
# 1. Install the Graphviz program, which the Python package only calls:
#    macOS: brew install graphviz
#    Ubuntu: sudo apt install graphviz
#    Windows: winget install graphviz, then add its "bin" folder to the PATH
# 2. Run: uv run python -m scripts.draw_architecture

import graphviz

from atlas import config

IMAGE_PATH = config.ROOT / "docs" / "images" / "architecture.svg"
# Graphviz sizes the boxes for the first of these fonts it finds. Arial is on most computers, so
# the text also fits its box for a reader who does not have Source Sans.
FONT = "Source Sans, Arial, sans-serif"
BLUE = "#1F4E79"
TEXT = "#31333F"
GREY_TEXT = "#5F6368"
BORDER = "#BFC3C9"
PANEL = "#F3F4F6"

# Positions and sizes are in points. x goes to the right and y goes up.
PANEL_WIDTH = 570
PANEL_HEIGHT = 90
ROW_STEP = 98
INTERFACE, AGENT, CONTROL, TOOLS, DATA = [-ROW_STEP * row for row in range(5)]
SIDE_WIDTH = 130
SIDE_X = PANEL_WIDTH + 8 + SIDE_WIDTH / 2


def add_panel(diagram, title, x, y, width=PANEL_WIDTH, height=PANEL_HEIGHT):
    # The table is only there to put the title in the top left corner.
    label = (
        f'<<table border="0" width="{width}" height="{height}" cellpadding="6">'
        f'<tr><td align="left" valign="top"><b>{title}</b></td></tr></table>>'
    )
    diagram.node(
        title,
        label,
        pos=f"{x},{y}!",
        color=PANEL,
        fillcolor=PANEL,
        fontcolor=GREY_TEXT,
        fontsize="12",
        margin="0",
    )


def add_box(diagram, name, x, row, title, details="", details_color=GREY_TEXT, **style):
    label = f"<b>{title}</b>"
    if details:
        label += f'<br/><font point-size="11" color="{details_color}">{details}</font>'
    # A little below the middle of the row, to leave room for the title of the panel.
    diagram.node(name, f"<{label}>", pos=f"{x},{row - 8}!", **style)


def draw():
    # neato keeps the positions we give. The default engine, dot, would choose its own.
    diagram = graphviz.Digraph(
        engine="neato",
        graph_attr={"bgcolor": "white", "inputscale": "72", "splines": "line"},
        node_attr={
            "shape": "box",
            "style": "rounded,filled",
            "color": BORDER,
            "fillcolor": "white",
            "fontname": FONT,
            "fontsize": "13",
            "fontcolor": TEXT,
            "margin": "0.13,0.09",
        },
        edge_attr={"color": GREY_TEXT, "arrowsize": "0.7"},
    )

    # The panels come first, so that the boxes are drawn on top of them.
    middle = PANEL_WIDTH / 2
    add_panel(diagram, "Interface", middle, INTERFACE)
    add_panel(diagram, "Agent", middle, AGENT)
    add_panel(diagram, "Point de contrôle", middle, CONTROL)
    add_panel(diagram, "Outils", middle, TOOLS)
    add_panel(diagram, "Données et modèles", middle, DATA)
    add_panel(
        diagram,
        "Autour de l'agent",
        SIDE_X,
        (AGENT + CONTROL) / 2,
        width=SIDE_WIDTH,
        height=ROW_STEP + PANEL_HEIGHT,
    )

    add_box(diagram, "user", 180, INTERFACE, "Utilisateur", "client, conseiller,<br/>conformité")
    add_box(
        diagram, "app", 353, INTERFACE, "app.py", "Streamlit : connexion,<br/>chat, confirmation"
    )
    add_box(
        diagram, "security", 498, INTERFACE, "security.py", "connexion,<br/>masquage des cartes"
    )

    add_box(diagram, "model", 100, AGENT, "LM Studio : Qwen 3.5 9B", "ou Groq")
    add_box(diagram, "llm", 244, AGENT, "llm.py")
    add_box(diagram, "agent", 353, AGENT, "agent.py", "boucle de l'agent,<br/>historique")

    add_box(
        diagram,
        "run",
        353,
        CONTROL,
        "tools.run()",
        "rôles, validation, confirmation, audit",
        details_color="white",
        fillcolor=BLUE,
        color=BLUE,
        fontcolor="white",
        fontsize="16",
        margin="0.4,0.14",
    )

    add_box(diagram, "search_docs", 63, TOOLS, "search_docs")
    add_box(diagram, "bank_tools", 201, TOOLS, "get_balance<br/>block_card<br/>read_audit_log")
    add_box(diagram, "open_complaint", 353, TOOLS, "open_complaint")
    add_box(diagram, "simulate_credit", 499, TOOLS, "simulate_credit")

    add_box(diagram, "documents", 67, DATA, "17 documents")
    add_box(diagram, "rag", 204, DATA, "rag.py", "e5-small + FAISS")
    add_box(diagram, "sqlite", 327, DATA, "SQLite", "banque fictive,<br/>journal d'audit")
    add_box(diagram, "classifier", 484, DATA, "classifier.py", "DistilCamemBERT + LoRA")

    add_box(diagram, "mlflow", SIDE_X, AGENT, "MLflow", "traces")
    add_box(diagram, "mcp", SIDE_X, CONTROL, "mcp_server.py")

    diagram.edge("user", "app")
    diagram.edge("app", "security")
    diagram.edge("app", "agent")
    diagram.edge("agent", "llm", dir="both")
    diagram.edge("llm", "model", dir="both")
    diagram.edge("agent", "mlflow", style="dashed")

    diagram.edge("agent", "run", color=BLUE, penwidth="2")
    for tool in ["search_docs", "bank_tools", "open_complaint", "simulate_credit"]:
        diagram.edge("run", tool, color=BLUE, penwidth="2")
    diagram.edge("mcp", "simulate_credit")

    diagram.edge("search_docs", "rag")
    diagram.edge("rag", "documents")
    diagram.edge("bank_tools", "sqlite")
    diagram.edge("open_complaint", "sqlite")
    diagram.edge("open_complaint", "classifier")

    diagram.render(outfile=IMAGE_PATH, cleanup=True)


if __name__ == "__main__":
    draw()
