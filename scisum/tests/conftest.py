"""No test may touch the network.

The guard is installed when pytest loads this file, before any test module or
the code under test is imported.
"""

from __future__ import annotations

import socket


class NetworkBlockedError(RuntimeError):
    pass


def _blocked(*args: object, **kwargs: object) -> None:
    raise NetworkBlockedError("Tests must not use the network")


socket.socket.connect = _blocked  # type: ignore[method-assign]
socket.socket.connect_ex = _blocked  # type: ignore[method-assign]
socket.create_connection = _blocked  # type: ignore[assignment]
socket.getaddrinfo = _blocked  # type: ignore[assignment]
