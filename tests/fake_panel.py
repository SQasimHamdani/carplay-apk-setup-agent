"""A pretend panel that speaks just enough of the adb network protocol for a real adb program to connect to it.

It answers a few read-only shell commands with made-up values. It is test code only.
"""
import socket
import struct
import threading

CNXN, OPEN, OKAY, CLSE, WRTE = (int.from_bytes(name, "little") for name in (b"CNXN", b"OPEN", b"OKAY", b"CLSE", b"WRTE"))

ANSWERS = {
    "getprop ro.product.model": "Civic\n",
    "getprop ro.product.brand": "Honda\n",
    "getprop ro.product.manufacturer": "Honda\n",
    "getprop ro.build.version.sdk": "28\n",
    "getprop ro.build.version.release": "9\n",
    "getprop ro.product.cpu.abi": "arm64-v8a\n",
    "wm size": "Physical size: 1024x600\n",
    "wm density": "Physical density: 160\n",
}


def _send(connection, command, arg0, arg1, data=b""):
    header = struct.pack("<6I", command, arg0, arg1, len(data), sum(data) & 0xFFFFFFFF, command ^ 0xFFFFFFFF)
    connection.sendall(header + data)


def _read(connection, length):
    data = b""
    while len(data) < length:
        part = connection.recv(length - len(data))
        if not part:
            raise ConnectionError("closed")
        data += part
    return data


def _serve(connection):
    waiting, next_id = {}, 1
    try:
        while True:
            command, arg0, arg1, length, _, _ = struct.unpack("<6I", _read(connection, 24))
            data = _read(connection, length)
            if command == CNXN:
                banner = b"device::ro.product.name=fake;ro.product.model=Civic;ro.product.device=fake;"
                _send(connection, CNXN, 0x01000000, 4096, banner)
            elif command == OPEN:
                theirs, ours, next_id = arg0, next_id, next_id + 1
                service = data.rstrip(b"\0").decode("utf-8", "replace")
                if not service.startswith("shell:"):
                    _send(connection, CLSE, 0, theirs)
                    continue
                _send(connection, OKAY, ours, theirs)
                output = ANSWERS.get(service[len("shell:"):], "")
                if output:
                    _send(connection, WRTE, ours, theirs, output.encode())
                    waiting[ours] = theirs  # close once adb has taken the data
                else:
                    _send(connection, CLSE, ours, theirs)
            elif command == OKAY and arg1 in waiting:
                _send(connection, CLSE, arg1, waiting.pop(arg1))
    except (ConnectionError, OSError):
        pass
    finally:
        connection.close()


def start(host):
    """Listen on ``host`` on a free port. Returns (socket, port); close the socket to stop."""
    server = socket.create_server((host, 0))

    def accept():
        while True:
            try:
                connection, _ = server.accept()
            except OSError:
                return
            threading.Thread(target=_serve, args=(connection,), daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()
    return server, server.getsockname()[1]
