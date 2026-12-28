"""Optional mono, 20 ms raw Opus packets for the authenticated desktop audio sockets.

Each live stream owns its codec state. Use libopus's caller-allocated state API so
cancellation needs no native cleanup and different profiles never share history.
"""

import ctypes as C
import functools
import sys
from collections.abc import Iterator

from hermes_platform.resolver.opus import load_opus

_RATES = (8000, 12000, 16000, 24000, 48000)
_MAX_PACKET = 1275
_APPLICATION_VOIP = 2048
_SET_BITRATE = 4002
_GET_LOOKAHEAD = 4027


@functools.lru_cache(maxsize=1)
def _library() -> C.CDLL | None:
    lib = load_opus()
    if lib is None or sys.byteorder != "little":
        return None
    pointer, integer = C.c_void_p, C.c_int
    try:
        lib.opus_encoder_get_size.argtypes = [integer]
        lib.opus_decoder_get_size.argtypes = [integer]
        lib.opus_encoder_init.argtypes = [pointer, integer, integer, integer]
        lib.opus_decoder_init.argtypes = [pointer, integer, integer]
        lib.opus_encode.argtypes = [pointer, pointer, integer, pointer, integer]
        lib.opus_decode.argtypes = [pointer, pointer, integer, pointer, integer, integer]
        lib.opus_encoder_ctl.argtypes = [pointer, integer]  # fixed part of variadic API
    except AttributeError:
        return None
    return lib


class Decoder:
    def __init__(self, lib: C.CDLL, rate: int):
        self._lib = lib
        self._state = C.create_string_buffer(lib.opus_decoder_get_size(1))
        self._samples = rate // 50
        self._out = C.create_string_buffer(self._samples * 2)
        if lib.opus_decoder_init(self._state, rate, 1):
            raise ValueError("Cannot initialize Opus decoder")

    def decode(self, packet: bytes) -> bytes:
        if not 0 < len(packet) <= _MAX_PACKET:
            raise ValueError("Invalid Opus packet length")
        count = self._lib.opus_decode(self._state, packet, len(packet), self._out, self._samples, 0)
        if count != self._samples:
            raise ValueError("Expected one 20 ms Opus packet")
        return self._out.raw


class Encoder:
    def __init__(self, lib: C.CDLL, rate: int):
        self._lib = lib
        self._state = C.create_string_buffer(lib.opus_encoder_get_size(1))
        self._out = C.create_string_buffer(_MAX_PACKET)
        self._bytes = rate // 50 * 2
        self._tail = b""
        delay = C.c_int()
        if (lib.opus_encoder_init(self._state, rate, 1, _APPLICATION_VOIP)
                or lib.opus_encoder_ctl(self._state, _SET_BITRATE, C.c_int(24000))
                or lib.opus_encoder_ctl(self._state, _GET_LOOKAHEAD, C.byref(delay))):
            raise ValueError("Cannot initialize Opus encoder")
        self._delay = delay.value * 2

    def feed(self, pcm: bytes, *, final: bool = False) -> Iterator[bytes]:
        data = self._tail + pcm
        if final:
            # Drain codec lookahead so a final consonant cannot be lost at an exact frame boundary.
            data += bytes(self._delay)
            data += bytes(-len(data) % self._bytes)
        end = len(data) - len(data) % self._bytes
        self._tail = data[end:]
        for i in range(0, end, self._bytes):
            n = self._lib.opus_encode(self._state, data[i:i + self._bytes], self._bytes // 2,
                                      self._out, _MAX_PACKET)
            if n <= 0:
                raise ValueError("Opus encoding failed")
            yield self._out.raw[:n]


def decoder(rate: int) -> Decoder | None:
    if rate in _RATES and (lib := _library()) is not None:
        return Decoder(lib, rate)
    return None


def encoder(rate: int, channels: int) -> Encoder | None:
    if channels == 1 and rate in _RATES and (lib := _library()) is not None:
        try:
            return Encoder(lib, rate)
        except ValueError:
            return None
    return None
