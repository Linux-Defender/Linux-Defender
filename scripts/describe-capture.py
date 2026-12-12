#!/usr/bin/env python3
"""Describe a captured window or page as text, so no image has to be read.

Reading a screenshot with an image-capable tool is the most reliable way for
an assistant to check a layout, but images are also the single most expensive
thing to put in a model context, and some assistants' provider processes crash
on the call. This script turns the capture into text instead:

  * the PNG signature, pixel dimensions, aspect ratio and dominant colours, so
    a blank, all-white, or wrong-ratio capture is caught immediately;
  * a small terminal rendering (16 ANSI colours) so the shape of the layout is
    visible in the log;
  * the capture's own metadata (tool, timestamp, window title) when present.

Use it after `scripts/capture-app-window.sh` (real WebKitGTK window) or the
browser harness, then read the text — never the PNG — in an assistant turn.

Usage:
  python3 scripts/describe-capture.py shot.png
  python3 scripts/describe-capture.py shot.png --width 60 --grid
"""

from __future__ import annotations

import argparse
import re
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

ANSI = [
    (0, 0, 0),
    (170, 0, 0),
    (0, 170, 0),
    (170, 85, 0),
    (0, 0, 170),
    (170, 0, 170),
    (0, 170, 170),
    (170, 170, 170),
    (85, 85, 85),
    (255, 85, 85),
    (85, 255, 85),
    (255, 255, 85),
    (85, 85, 255),
    (255, 85, 255),
    (85, 255, 255),
    (255, 255, 255),
]
GRID_CHARS = " .:-=+*#%@"
PLAIN_RESET = "\x1b[0m"


def fail(message: str) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return 1


def read_png(path: Path) -> tuple[int, int, list[bytes], dict[str, str]]:
    """Return width, height, unfiltered scanlines (RGB or RGBA), and metadata."""
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("not a PNG file")
    offset = 8
    header: tuple[int, int, int, int] | None = None
    idat = bytearray()
    text: dict[str, str] = {}
    while offset < len(data):
        (length,) = struct.unpack(">I", data[offset : offset + 4])
        kind = data[offset + 4 : offset + 8]
        body = data[offset + 8 : offset + 8 + length]
        offset += 12 + length
        if kind == b"IHDR":
            width, height, depth, color, _comp, _filter, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or interlace != 0 or color not in (2, 6):
                raise ValueError(f"unsupported PNG format (depth {depth}, colour {color}, interlace {interlace})")
            header = (width, height, 3 if color == 2 else 4, color)
        elif kind == b"IDAT":
            idat.extend(body)
        elif kind == b"tEXt":
            key, _, value = body.partition(b"\0")
            text[key.decode("latin-1")] = value.decode("latin-1")
        elif kind == b"IEND":
            break
    if header is None:
        raise ValueError("missing IHDR")
    width, height, channels, _color = header
    raw = zlib.decompress(bytes(idat))
    stride = width * channels
    rows: list[bytearray] = []
    previous = bytearray(stride)
    position = 0
    for _ in range(height):
        method = raw[position]
        position += 1
        line = bytearray(raw[position : position + stride])
        position += stride
        if method == 1:
            for index in range(channels, stride):
                line[index] = (line[index] + line[index - channels]) & 0xFF
        elif method == 2:
            for index in range(stride):
                line[index] = (line[index] + previous[index]) & 0xFF
        elif method == 3:
            for index in range(stride):
                left = line[index - channels] if index >= channels else 0
                line[index] = (line[index] + ((left + previous[index]) >> 1)) & 0xFF
        elif method == 4:
            for index in range(stride):
                left = line[index - channels] if index >= channels else 0
                up = previous[index]
                upper_left = previous[index - channels] if index >= channels else 0
                estimate = left + up - upper_left
                best = min((left, up, upper_left), key=lambda value: abs(estimate - value))
                line[index] = (line[index] + best) & 0xFF
        elif method != 0:
            raise ValueError(f"unknown filter {method}")
        rows.append(line)
        previous = line
    return width, height, [bytes(row) for row in rows], text


def pixels(rows: list[bytes], channels: int):
    for row in rows:
        for index in range(0, len(row), channels):
            yield row[index], row[index + 1], row[index + 2]


def nearest(pixel: tuple[int, int, int]) -> int:
    return min(range(16), key=lambda index: sum((a - b) ** 2 for a, b in zip(pixel, ANSI[index])))


def ansi256(pixel: tuple[int, int, int]) -> int:
    """xterm-256 colour nearest to a pixel, for the terminal rendering."""
    red, green, blue = pixel
    if max(pixel) - min(pixel) < 8:
        return 232 + round((red + green + blue) / 3 / 255 * 23)
    levels = [round(value / 255 * 5) for value in (red, green, blue)]
    return 16 + 36 * levels[0] + 6 * levels[1] + levels[2]


ANSI_PATTERN = re.compile("\x1b\\[[0-9;]*m")


def plain(rendered: str) -> str:
    """The visible text of a terminal rendering, without colour codes."""
    return ANSI_PATTERN.sub("", rendered)


def describe(path: Path, columns: int, show_grid: bool, sample: int) -> int:
    try:
        width, height, rows, text = read_png(path)
    except (ValueError, OSError, zlib.error) as error:
        return fail(f"{path}: {error}")

    channels = len(rows[0]) // width
    counted = Counter()
    translucent = 0
    step = max(1, sample)
    for row in rows[::step]:
        for index in range(0, len(row), channels * step):
            red, green, blue = row[index], row[index + 1], row[index + 2]
            if channels == 4 and row[index + 3] < 255:
                translucent += 1
            counted[(red // 16 * 16, green // 16 * 16, blue // 16 * 16)] += 1

    total = sum(counted.values())
    print(f"file: {path}")
    print(f"size: {width}x{height} px ({width / max(height, 1):.2f}:1), {path.stat().st_size} bytes")
    if text:
        for key, value in list(text.items())[:8]:
            print(f"meta {key}: {value}")
    distinct = len(counted)
    print(f"colours: {distinct} distinct buckets over {total} sampled pixels")
    top = counted.most_common(5)
    for colour, count in top:
        share = count * 100.0 / total
        print(f"  #{colour[0]:02x}{colour[1]:02x}{colour[2]:02x} {share:5.1f}%")
    if distinct == 1:
        print("VERDICT: single flat colour — the window is blank or never painted")
    elif top[0][1] * 100.0 / total > 97:
        print("VERDICT: almost one colour — check that the page rendered")
    else:
        print("VERDICT: content rendered")
    if channels == 4 and translucent:
        print(f"note: {translucent} sampled pixels are translucent")

    if not show_grid:
        return 0
    # Cells must tile the width exactly: a partial last cell would make the
    # row longer than the requested number of columns.
    columns = max(1, min(columns, width, height))
    rows_per_cell = max(1, round((height / columns) * 2))
    print()
    print(f"--- {columns}-column terminal rendering ---")
    for top_index in range(0, height, rows_per_cell):
        cells = []
        for cell in range(columns):
            begin = round(cell * width / columns)
            finish = round((cell + 1) * width / columns)
            block = [
                rows[y][begin * channels : finish * channels]
                for y in range(top_index, min(top_index + rows_per_cell, height))
            ]
            if not block:
                cells.append(" ")
                continue
            sum_r = sum_g = sum_b = 0
            samples = 0
            for row in block:
                for index in range(0, len(row), channels):
                    sum_r += row[index]
                    sum_g += row[index + 1]
                    sum_b += row[index + 2]
                    samples += 1
            if not samples:
                cells.append(" ")
                continue
            mean = (sum_r // samples, sum_g // samples, sum_b // samples)
            shade = GRID_CHARS[min(len(GRID_CHARS) - 1, (sum(mean) * len(GRID_CHARS)) // 766)]
            cells.append(f"\x1b[38;5;{ansi256(mean)}m{shade}\x1b[0m")
        # Escape codes are zero-width, so trailing-cell trimming has to look at
        # the visible character, not at the raw string.
        while cells and cells[-1].endswith(f" {PLAIN_RESET}"):
            cells.pop()
        print("".join(cells))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Describe a captured PNG as text.")
    parser.add_argument("image", type=Path)
    parser.add_argument("--width", type=int, default=48, help="terminal columns for the rendering (default 48)")
    parser.add_argument("--grid", action="store_true", help="also print a terminal rendering")
    parser.add_argument("--sample", type=int, default=4, help="sample every Nth pixel when counting colours")
    arguments = parser.parse_args()
    return describe(arguments.image, max(1, arguments.width), arguments.grid, max(1, arguments.sample))


if __name__ == "__main__":
    sys.exit(main())
