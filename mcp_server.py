from mcp.server import MCPServer

from atlas import tools

server = MCPServer("Atlas AI")


# This server has no login, so it must never expose a tool that reads or changes client data.
@server.tool(description=tools.SimulateCredit.__doc__)
def simulate_credit(credit: tools.SimulateCredit) -> str:
    # The simulation is the same for everyone: the function does not use its user.
    return tools.simulate_credit(None, credit)
