from gen.messages_pb2 import TelnetRequest, TelnetResponse
from gen.axiom_context import AxiomContext

BANNER = "Welcome to telnet-hello, an Axiom-powered telnet server. Type anything for a greeting; 'quit' to disconnect."


def handle_line(ax: AxiomContext, input: TelnetRequest) -> TelnetResponse:
    """Handles one telnet session event (connect, line, or disconnect) and
    returns the text to write back to the client, plus a close flag. Says
    Hello World: a bare or 'hello' line greets the world, any other line is
    greeted by name, and 'quit'/'exit' ends the session.
    """
    event = input.event or "line"
    line = input.line.strip()

    if event == "connect":
        ax.log.info("session connected", session_id=input.session_id)
        return TelnetResponse(reply=BANNER, close=False)

    if event == "disconnect":
        ax.log.info("session disconnected", session_id=input.session_id)
        return TelnetResponse(reply="", close=True)

    if line.lower() in ("quit", "exit"):
        return TelnetResponse(reply="Goodbye!", close=True)

    if line == "" or line.lower() in ("hello", "hi", "hello world"):
        return TelnetResponse(reply="Hello, World!", close=False)

    return TelnetResponse(reply=f"Hello, {line}!", close=False)
