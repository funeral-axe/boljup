"""Small, explicit tool result contract shared by the servers and the client."""
from dataclasses import dataclass


@dataclass
class ToolFailure(Exception):
    code: str
    retryable: bool = False

    def __str__(self):
        return self.code


def ok(data):
    return {"ok": True, "data": data}


def fail(code, retryable=False):
    return {"ok": False, "code": code, "retryable": retryable}
