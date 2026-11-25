"""Unit tests cannot reach the network (spec: quality-gates)."""

import socket

import pytest
from pytest_socket import SocketConnectBlockedError


@pytest.mark.filterwarnings("ignore:A test tried to use socket.socket.connect")
def test_external_connection_is_refused() -> None:
    # 192.0.2.1 is TEST-NET-1 and never routed, so even a broken guard could not reach a real host.
    with pytest.raises(SocketConnectBlockedError):
        socket.create_connection(("192.0.2.1", 443), timeout=1)
