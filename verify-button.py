"""Verify the Zigbee envelope, Telink payload and compiled target of the LED build."""
import hashlib
import struct
import sys
import zlib
from pathlib import Path


def verify(image):
    header = struct.unpack_from("<I5HIH32sI", image)
    if header != (0x0BEEF11E, 0x0100, 56, 0, 4417, 45637, 0x11033001, 2,
                  b"Telink OTA Image".ljust(32, b"\0"), len(image)):
        raise ValueError("unexpected OTA header")
    fw = image[62:]
    if struct.unpack_from("<HI", image, 56) != (0, len(fw)) or len(fw) > 0x34000:
        raise ValueError("invalid subelement or image size")
    if struct.unpack_from("<I2s4s", fw, 2) != (header[6], b"\x5d\x02", b"KNLT"):
        raise ValueError("incorrect Telink signature or file version")
    if struct.unpack_from("<HH", fw, 0x12) != (4417, 45637):
        raise ValueError("firmware target mismatch")
    if len(fw) % 16 != 4 or int.from_bytes(fw[24:28], "little") != len(fw):
        raise ValueError("incorrect Telink length")
    if (zlib.crc32(fw[:-4]) ^ 0xFFFFFFFF) != int.from_bytes(fw[-4:], "little"):
        raise ValueError("incorrect Telink CRC")
    config = b"sj7jbgks;TS0043-MB;SD2u;ID4;SC2u;IC4;SC3u;ID7;BTB5;M;\0"
    if fw.count(config) != 1 or b"1.1.3-led50-01" not in fw:
        raise ValueError("incorrect default configuration or software build")
    print(f"Verified TS0043-MB, 0x{header[6]:08x}, {len(image)} bytes")
    print("SHA-512", hashlib.sha512(image).hexdigest())


if __name__ == "__main__":
    verify(Path(sys.argv[1]).read_bytes())
