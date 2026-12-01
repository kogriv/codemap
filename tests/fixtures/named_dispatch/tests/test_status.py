import commands as exported
from commands import internal as second
from commands.handlers import ordinary


def _invoke():
    exported.api.dispatch("status")
    return exported.api.dispatch("status")


def test_public():
    assert ordinary() == "ordinary"
    assert _invoke() == "ordinary"


def test_private():
    assert second.dispatch("status") == "private"
