from gen.messages_pb2 import TelnetRequest, TelnetResponse
from nodes.handle_line import handle_line, BANNER


class _TestContext:
    """Minimal AxiomContext implementation for unit tests.

    Override secrets_map with a dict to supply specific secrets your node
    requires, e.g. _TestContext(secrets_map={"OPENAI_KEY": "sk-test"}).
    """

    class _Logger:
        def debug(self, msg: str, **attrs) -> None: pass
        def info(self, msg: str, **attrs) -> None: pass
        def warn(self, msg: str, **attrs) -> None: pass
        def error(self, msg: str, **attrs) -> None: pass

    class _Secrets:
        def __init__(self, m: dict) -> None:
            self._m = m or {}
        def get(self, name: str):
            v = self._m.get(name)
            return (v, True) if v is not None else ("", False)

    class _SessionHistory:
        async def last(self, n: int) -> list: return []
        async def append(self, *, role: str, content: str) -> None: pass

    class _SessionMemory:
        def __init__(self) -> None:
            self.history = _TestContext._SessionHistory()
        async def search(self, query: str, limit: int = 5) -> list: return []
        async def write(self, content: str, importance: float = 0.5) -> str: return ""
        async def end(self) -> None: pass

    class _AgentMemory:
        def session(self, session_id: str): return _TestContext._SessionMemory()
        async def search(self, query: str, limit: int = 5) -> list: return []
        async def write(self, content: str, importance: float = 0.5) -> str: return ""

    class _Agent:
        def __init__(self) -> None:
            self.memory = _TestContext._AgentMemory()

    def __init__(self, secrets_map: dict | None = None) -> None:
        self.log = self._Logger()
        self.secrets = self._Secrets(secrets_map or {})
        self.agent = self._Agent()
        self.execution_id = "test-execution-id"
        self.flow_id = "test-flow-id"
        self.tenant_id = "test-tenant-id"


def test_connect_returns_banner():
    ax = _TestContext()
    result = handle_line(ax, TelnetRequest(session_id="s1", event="connect"))
    assert result.reply == BANNER
    assert result.close is False


def test_hello_line_says_hello_world():
    ax = _TestContext()
    for line in ("hello", "Hi", "HELLO WORLD", ""):
        result = handle_line(ax, TelnetRequest(session_id="s1", line=line, event="line"))
        assert result.reply == "Hello, World!"
        assert result.close is False


def test_named_line_greets_by_name():
    ax = _TestContext()
    result = handle_line(ax, TelnetRequest(session_id="s1", line="Hamilton", event="line"))
    assert result.reply == "Hello, Hamilton!"
    assert result.close is False


def test_quit_closes_session():
    ax = _TestContext()
    for line in ("quit", "EXIT"):
        result = handle_line(ax, TelnetRequest(session_id="s1", line=line, event="line"))
        assert result.reply == "Goodbye!"
        assert result.close is True


def test_disconnect_closes_quietly():
    ax = _TestContext()
    result = handle_line(ax, TelnetRequest(session_id="s1", event="disconnect"))
    assert result.reply == ""
    assert result.close is True
