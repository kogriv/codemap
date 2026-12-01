from . import api as public
from .registry import private


command = public.command
events = []


def ordinary():
    return "ordinary"


@command("status")
def public_status():
    events.append("public")
    return ordinary()


@private.command("status")
def private_status():
    events.append("private")
    return "private"
