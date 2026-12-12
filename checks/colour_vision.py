"""Simulate protanopia, deuteranopia and greyscale on a page screenshot, to check that colour is never the only cue.

Usage: uv run python checks/colour_vision.py <page.png> <output folder> [--name NAME]

Reads an 8-bit, non-interlaced RGB or RGBA PNG, such as a screenshot captured from Power BI
Desktop, and writes three RGB PNGs of the same size to the output folder: NAME.protanopia.png,
NAME.deuteranopia.png and NAME.greyscale.png, where NAME defaults to the input's file name
without its extension.

Protanopia and deuteranopia use the protanomaly and deuteranomaly matrices at severity 1.0
from Machado, Oliveira and Fernandes (2009), "A Physiologically-based Model for Simulation of
Color Vision Deficiency", IEEE TVCG 15(6), 1291-1298, as tabulated on the authors' page
https://www.inf.ufrgs.br/~oliveira/pubs_files/CVD_Simulation/CVD_Simulation.html. Greyscale is
relative luminance with the Rec. 709 weights. All three apply to linear RGB: each pixel is
decoded from sRGB, transformed, clipped to [0, 1] and encoded back to sRGB. PNGs are read and
written with zlib and struct alone.
"""

import argparse
import struct
import zlib
from pathlib import Path

import numpy as np

SIGNATURE = b"\x89PNG\r\n\x1a\n"
CHANNELS = {2: 3, 6: 4}
PROTANOPIA = np.array(
    [
        [0.152286, 1.052583, -0.204868],
        [0.114503, 0.786281, 0.099216],
        [-0.003882, -0.048116, 1.051998],
    ]
)
DEUTERANOPIA = np.array(
    [
        [0.367322, 0.860646, -0.227968],
        [0.280085, 0.672501, 0.047413],
        [-0.011820, 0.042940, 0.968881],
    ]
)
LUMINANCE = np.array([0.2126, 0.7152, 0.0722])


def chunks(data: bytes):
    if not data.startswith(SIGNATURE):
        raise SystemExit("not a PNG file")
    at = len(SIGNATURE)
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at : at + 8])
        yield kind, data[at + 8 : at + 8 + length]
        at += 12 + length


def paeth(left: int, up: int, corner: int) -> int:
    guess = left + up - corner
    to_left, to_up, to_corner = abs(guess - left), abs(guess - up), abs(guess - corner)
    if to_left <= to_up and to_left <= to_corner:
        return left
    return up if to_up <= to_corner else corner


def unfilter(kind: int, row: bytearray, prior: bytearray, step: int) -> bytearray:
    if kind == 0:
        return row
    if kind == 2:
        return bytearray(
            (np.frombuffer(row, np.uint8) + np.frombuffer(prior, np.uint8)).tobytes()
        )
    for index in range(len(row)):
        left = row[index - step] if index >= step else 0
        up = prior[index]
        corner = prior[index - step] if index >= step else 0
        if kind == 1:
            row[index] = (row[index] + left) & 0xFF
        elif kind == 3:
            row[index] = (row[index] + (left + up) // 2) & 0xFF
        elif kind == 4:
            row[index] = (row[index] + paeth(left, up, corner)) & 0xFF
        else:
            raise SystemExit(f"unknown PNG filter type {kind}")
    return row


def read_png(path: Path) -> np.ndarray:
    """Return the image as a height x width x 3 array of sRGB bytes."""
    header, packed = None, b""
    for kind, body in chunks(path.read_bytes()):
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            packed += body
    width, height, depth, colour, _, _, interlace = header
    if depth != 8 or colour not in CHANNELS or interlace:
        raise SystemExit(
            f"{path}: needs an 8-bit, non-interlaced RGB or RGBA PNG, not bit depth "
            f"{depth}, colour type {colour}, interlace {interlace}"
        )
    step = CHANNELS[colour]
    stride = width * step
    raw = zlib.decompress(packed)
    prior = bytearray(stride)
    rows = []
    for top in range(height):
        start = top * (stride + 1)
        prior = unfilter(
            raw[start], bytearray(raw[start + 1 : start + 1 + stride]), prior, step
        )
        rows.append(bytes(prior))
    pixels = np.frombuffer(b"".join(rows), np.uint8).reshape(height, width, step)
    return pixels[:, :, :3]


def write_png(path: Path, pixels: np.ndarray) -> None:
    height, width, _ = pixels.shape
    raw = b"".join(b"\x00" + pixels[top].tobytes() for top in range(height))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return (
            struct.pack(">I", len(body))
            + kind
            + body
            + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
        )

    path.write_bytes(
        SIGNATURE
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def to_linear(pixels: np.ndarray) -> np.ndarray:
    value = pixels.astype(np.float64) / 255
    return np.where(value <= 0.04045, value / 12.92, ((value + 0.055) / 1.055) ** 2.4)


def to_srgb(linear: np.ndarray) -> np.ndarray:
    value = np.clip(linear, 0, 1)
    encoded = np.where(
        value <= 0.0031308, value * 12.92, 1.055 * value ** (1 / 2.4) - 0.055
    )
    return np.round(encoded * 255).astype(np.uint8)


def protanopia(pixels: np.ndarray) -> np.ndarray:
    return to_srgb(to_linear(pixels) @ PROTANOPIA.T)


def deuteranopia(pixels: np.ndarray) -> np.ndarray:
    return to_srgb(to_linear(pixels) @ DEUTERANOPIA.T)


def greyscale(pixels: np.ndarray) -> np.ndarray:
    grey = to_srgb(to_linear(pixels) @ LUMINANCE)
    return np.repeat(grey[:, :, np.newaxis], 3, axis=2)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("page", type=Path, help="the page PNG to simulate")
    parser.add_argument(
        "folder", type=Path, help="the folder to write the three PNGs to"
    )
    parser.add_argument("--name", help="the output files' name before the suffix")
    args = parser.parse_args()
    pixels = read_png(args.page)
    name = args.name or args.page.stem
    args.folder.mkdir(parents=True, exist_ok=True)
    for kind, simulate in (
        ("protanopia", protanopia),
        ("deuteranopia", deuteranopia),
        ("greyscale", greyscale),
    ):
        out = args.folder / f"{name}.{kind}.png"
        write_png(out, simulate(pixels))
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
