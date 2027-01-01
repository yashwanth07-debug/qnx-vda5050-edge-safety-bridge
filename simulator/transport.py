"""Bounded transport contracts; no actual external network transport in v2."""
from abc import ABC,abstractmethod
from .protocol import strict_load, normalize_order, normalize_instant_actions
class CommandTransport(ABC):
    @abstractmethod
    def decode(self, message, kind="order"): ...
class LocalJSONTransport(CommandTransport):
    def decode(self,message,kind="order"):
        value=strict_load(message) if isinstance(message,str) else message
        if kind=="order":return normalize_order(value)
        if kind=="instantActions":return normalize_instant_actions(value)
        raise ValueError("unsupported topic")
class StdioTransport(LocalJSONTransport):
    """Fleet process stdout JSON lines -> normalized C stdin lines."""
    def decode(self,message,kind="order"):
        if isinstance(message,bytes):message=message.decode("utf-8","strict")
        return super().decode(message,kind)
class MQTTTransport(CommandTransport):
    """Extension contract only: no broker, client, or connection is implemented."""
    def decode(self,message,kind="order"):
        raise NotImplementedError("optional MQTT transport is not implemented in this local prototype")
