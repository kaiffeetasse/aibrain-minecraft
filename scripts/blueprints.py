#!/usr/bin/env python3
"""Blueprint library: search schematic sites, download, convert and validate Minecraft 1.21.1 plans.

Supported input formats: Litematica .litematic (v5+) and Sponge .schem v2/v3.
Output is the internal Blueprint JSON (palette + cells) understood by Blueprint.java.

  python3 scripts/blueprints.py search "medieval house"
  python3 scripts/blueprints.py import <file-or-url> --name my_house --title "My house"
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import os
import re
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from pathlib import Path

MAX_FILE = 8 * 1024 * 1024
MAX_DIM = 64
MAX_BLOCKS = 15000
FORBIDDEN = {
    "command_block", "chain_command_block", "repeating_command_block", "barrier", "light", "structure_block",
    "structure_void", "jigsaw", "bedrock", "spawner", "trial_spawner", "vault", "end_portal_frame", "end_portal",
    "end_gateway", "portal", "moving_piston",
}
UNBUILDABLE = {
    "flowing_water", "flowing_lava", "bubble_column", "dirt_path", "melon_stem",
    "pumpkin_stem", "attached_melon_stem", "attached_pumpkin_stem", "nether_wart", "cocoa", "sweet_berry_bush",
    "kelp", "kelp_plant", "seagrass", "tall_seagrass", "tall_grass", "large_fern", "fern", "dead_bush",
    "tripwire", "sculk_sensor", "calibrated_sculk_sensor", "chiseled_bookshelf",
    "resin_clump", "resin_block", "resin_brick", "creaking_heart",
}
UNBUILDABLE_SUFFIXES = ("_wall_banner", "_wall_head", "_wall_hanging_sign", "_banner",
                        "_hanging_sign", "_skull", "_head", "_wall_skull")
# Blocks from newer versions or non-vanilla namespaces that can be mapped to a vanilla 1.21.1 equivalent.
ALIASES = {
    "iron_chain": "chain", "dry_short_grass": "short_grass", "dry_tall_grass": "tall_grass",
    "pale_oak_sapling": "oak_sapling",
}
DROP_BLOCKS = {
    "bush", "firefly_bush", "leaf_litter", "wildflowers", "closed_eyeblossom", "open_eyeblossom",
    "pale_moss_carpet", "pale_moss_block", "pale_hanging_moss", "resin_clump", "resin_block", "resin_brick",
    "creaking_heart",
}
PREFIX_ALIASES = (("pale_oak_", "oak_"),)
EXTSHAPE = {
    "petrified_oak_planks": "oak_planks", "petrified_oak_stairs": "oak_stairs", "petrified_oak_slab": "oak_slab",
    "petrified_oak_vertical_slab": "oak_slab", "oak_vertical_slab": "oak_slab",
    "spruce_vertical_slab": "spruce_slab", "birch_vertical_slab": "birch_slab",
    "cobblestone_vertical_slab": "cobblestone_slab", "stone_brick_vertical_slab": "stone_brick_slab",
    "stone_vertical_slab": "stone_slab", "deepslate_tile_vertical_slab": "deepslate_tile_slab",
}


def _modernise_block(block: str, converted: dict[str, int]) -> str | None:
    """Map a newer or modded block ID to vanilla 1.21.1 or drop it, recording every change."""
    name = block.split("[", 1)[0]
    suffix = block[len(name):]
    if name.startswith("extshape:"):
        base = name.split(":", 1)[1]
        target = EXTSHAPE.get(base)
        if target:
            converted[f"extshape:{base}->{target}"] = converted.get(f"extshape:{base}->{target}", 0) + 1
            return "minecraft:" + target + suffix
        converted[f"dropped:{name}"] = converted.get(f"dropped:{name}", 0) + 1
        return None
    if not name.startswith("minecraft:"):
        converted[f"dropped:{name}"] = converted.get(f"dropped:{name}", 0) + 1
        return None
    base = name[10:]
    target = ALIASES.get(base)
    if not target:
        for prefix, replacement in PREFIX_ALIASES:
            if base.startswith(prefix):
                target = replacement + base[len(prefix):]
                break
    if target:
        if target in DROP_BLOCKS:
            converted[f"dropped:{base}"] = converted.get(f"dropped:{base}", 0) + 1
            return None
        key = f"{base}->{target}"
        converted[key] = converted.get(key, 0) + 1
        return "minecraft:" + target + suffix
    if base in DROP_BLOCKS:
        converted[f"dropped:{base}"] = converted.get(f"dropped:{base}", 0) + 1
        return None
    return block


class BlueprintError(ValueError):
    """Schematic or plan cannot be read or built."""


class SourceError(RuntimeError):
    """A website did not answer usefully."""


class DownloadBlocked(SourceError):
    """The site requires login or CAPTCHA for this download."""


def plans_dir() -> Path:
    return Path(os.environ.get("BLOCKMATE_PLANS") or Path.home() / ".local/share/blockmate/plans")


def cache_dir() -> Path:
    return Path(os.environ.get("BLOCKMATE_BLUEPRINT_CACHE") or Path.home() / ".cache/blockmate/blueprints")


def _cache_get(url: str, ttl: int = 7 * 86400) -> bytes | None:
    path = cache_dir() / (hashlib.sha256(url.encode()).hexdigest() + ".bin")
    try:
        if time.time() - path.stat().st_mtime < ttl:
            return path.read_bytes()
    except OSError:
        pass
    return None


def _cache_put(url: str, data: bytes) -> None:
    try:
        folder = cache_dir()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (hashlib.sha256(url.encode()).hexdigest() + ".bin")
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
    except OSError:
        pass


def _fetch(url: str, *, opener: urllib.request.OpenerDirector | None = None, max_bytes: int = MAX_FILE,
           ttl: int = 7 * 86400, headers: dict | None = None, use_cache: bool = True) -> bytes:
    if use_cache:
        cached = _cache_get(url, ttl)
        if cached is not None:
            return cached[:max_bytes]
    request = urllib.request.Request(url, headers={"User-Agent": "Blockmate-Blueprints/1.0", **(headers or {})})
    try:
        response = (opener.open(request, timeout=25) if opener else urllib.request.urlopen(request, timeout=25))
        with response:
            data = response.read(max_bytes + 1)
    except urllib.error.HTTPError as error:
        detail = ""
        try:
            detail = error.read(500).decode("utf-8", "replace")
        except OSError:
            pass
        if error.code == 429:
            raise SourceError("rate limited by source (429)") from error
        raise SourceError(f"HTTP {error.code}: {detail[:120]}") from error
    except (OSError, ValueError) as error:
        raise SourceError(str(error)[:120]) from error
    if len(data) > max_bytes:
        raise SourceError("file is too large")
    if use_cache:
        _cache_put(url, data)
    return data


def _text(url: str, **kwargs) -> str:
    return _fetch(url, **kwargs).decode("utf-8", "replace")


# ---------------------------------------------------------------- NBT

class _NbtReader:
    def __init__(self, data: bytes) -> None:
        self.data, self.pos = data, 0

    def take(self, count: int) -> bytes:
        if count < 0 or self.pos + count > len(self.data):
            raise BlueprintError("truncated NBT data")
        chunk = self.data[self.pos:self.pos + count]
        self.pos += count
        return chunk

    def number(self, fmt: str):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]

    def string(self) -> str:
        return self.take(self.number(">H")).decode("utf-8", "replace")

    def value(self, tag: int, depth: int = 0):
        if depth > 64:
            raise BlueprintError("NBT nesting is too deep")
        if tag == 1:
            return self.number(">b")
        if tag == 2:
            return self.number(">h")
        if tag == 3:
            return self.number(">i")
        if tag == 4:
            return self.number(">q")
        if tag == 5:
            return self.number(">f")
        if tag == 6:
            return self.number(">d")
        if tag == 7:
            length = self.number(">i")
            if not 0 <= length <= MAX_FILE:
                raise BlueprintError("invalid NBT array length")
            return self.take(length)
        if tag == 8:
            return self.string()
        if tag == 9:
            element = self.take(1)[0]
            length = self.number(">i")
            if not 0 <= length <= MAX_FILE:
                raise BlueprintError("invalid NBT list length")
            return [self.value(element, depth + 1) for _ in range(length)]
        if tag == 10:
            result = {}
            while True:
                kind = self.take(1)[0]
                if kind == 0:
                    return result
                name = self.string()
                result[name] = self.value(kind, depth + 1)
        if tag == 11:
            length = self.number(">i")
            if not 0 <= length <= MAX_FILE:
                raise BlueprintError("invalid NBT array length")
            return list(struct.unpack(f">{length}i", self.take(4 * length)))
        if tag == 12:
            length = self.number(">i")
            if not 0 <= length <= MAX_FILE:
                raise BlueprintError("invalid NBT array length")
            return list(struct.unpack(f">{length}q", self.take(8 * length)))
        raise BlueprintError(f"unknown NBT tag {tag}")


def read_nbt(data: bytes) -> dict:
    if data[:2] == b"\x1f\x8b":
        try:
            data = gzip.decompress(data)
        except OSError as error:
            raise BlueprintError(f"broken gzip: {error}") from error
    if len(data) > 24 * 1024 * 1024:
        raise BlueprintError("uncompressed schematic is too large")
    reader = _NbtReader(data)
    kind = reader.take(1)[0]
    if kind != 10:
        raise BlueprintError("NBT root is not a compound")
    reader.string()
    root = reader.value(10)
    if not isinstance(root, dict):
        raise BlueprintError("NBT root is not a compound")
    return root


# ---------------------------------------------------------------- schematic parsing

def _block_id(block: str) -> str:
    name = block.split("[", 1)[0]
    return name.removeprefix("minecraft:")


def _normalise_state(name: str, properties: dict | None = None) -> str:
    name = name.strip()
    if not name.startswith("minecraft:"):
        name = "minecraft:" + name.removeprefix("minecraft:")
    match = re.fullmatch(r"([^\[]+)(?:\[(.*)\])?", name)
    if not match:
        raise BlueprintError(f"invalid block state {name!r}")
    props: dict[str, str] = {}
    if match[2]:
        for part in match[2].split(","):
            if "=" in part:
                key, value = part.split("=", 1)
                props[key.strip()] = value.strip()
    for key, value in (properties or {}).items():
        props[str(key)] = str(value).lower() if isinstance(value, bool) else str(value)
    if not props:
        return match[1]
    return match[1] + "[" + ",".join(f"{key}={props[key]}" for key in sorted(props)) + "]"


def _palette_entry(entry) -> str:
    if isinstance(entry, dict):
        name = entry.get("Name", "minecraft:air")
        return _normalise_state(str(name), entry.get("Properties") or {})
    return _normalise_state(str(entry))


def parse_litematic(root: dict) -> tuple[list[list[list[str | None]]], dict]:
    regions = root.get("Regions")
    if not isinstance(regions, dict) or not regions:
        raise BlueprintError("litematic has no regions")
    min_x = min_y = min_z = 10 ** 9
    max_x = max_y = max_z = -10 ** 9
    parsed = []
    for region in regions.values():
        if not isinstance(region, dict):
            continue
        size = region.get("Size") or {}
        raw = [int(size.get("x", 0)), int(size.get("y", 0)), int(size.get("z", 0))]
        widths = [abs(value) for value in raw]
        position = region.get("Position") or {}
        pos = [int(position.get("x", 0)), int(position.get("y", 0)), int(position.get("z", 0))]
        corner = [pos[axis] + (raw[axis] + 1 if raw[axis] < 0 else 0) for axis in range(3)]
        palette = region.get("BlockStatePalette") or []
        if not palette:
            raise BlueprintError("litematic region has no palette")
        states = [_palette_entry(entry) for entry in palette]
        longs = region.get("BlockStates") or []
        if not isinstance(longs, list):
            longs = list(longs)
        blocks_long = len(longs)
        bits = max(1, (len(palette) - 1).bit_length())
        mask = (1 << bits) - 1
        total = widths[0] * widths[1] * widths[2]
        if total > MAX_DIM * MAX_DIM * MAX_DIM * 4 or total <= 0:
            raise BlueprintError("litematic region has invalid size")
        if blocks_long * 64 < total * (bits - 1):
            raise BlueprintError("litematic block data is truncated")

        def get(index: int) -> int:
            start = index * bits
            first = start >> 6
            last = (start + bits - 1) >> 6
            offset = start & 63
            if first == last:
                return ((longs[first] & ((1 << 64) - 1)) >> offset) & mask
            value = (((longs[first] & ((1 << 64) - 1)) >> offset)
                     | ((longs[last] & ((1 << 64) - 1)) << (64 - offset))) & ((1 << 64) - 1)
            return value & mask

        grid = [[[None] * widths[0] for _ in range(widths[2])] for _ in range(widths[1])]
        for y in range(widths[1]):
            for z in range(widths[2]):
                base = (y * widths[2] + z) * widths[0]
                for x in range(widths[0]):
                    index = get(base + x)
                    if index >= len(states):
                        raise BlueprintError("litematic palette index out of range")
                    grid[y][z][x] = states[index]
        parsed.append((corner, widths, grid))
        min_x, max_x = min(min_x, corner[0]), max(max_x, corner[0] + widths[0])
        min_y, max_y = min(min_y, corner[1]), max(max_y, corner[1] + widths[1])
        min_z, max_z = min(min_z, corner[2]), max(max_z, corner[2] + widths[2])
    if not parsed:
        raise BlueprintError("litematic has no usable regions")
    width, height, length = max_x - min_x, max_y - min_y, max_z - min_z
    if max(width, height, length) > MAX_DIM or min(width, height, length) <= 0:
        raise BlueprintError(f"plan is {width}x{height}x{length}, allowed up to {MAX_DIM} per side")
    merged = [[[None] * width for _ in range(length)] for _ in range(height)]
    for corner, dims, grid in parsed:
        ox, oy, oz = corner[0] - min_x, corner[1] - min_y, corner[2] - min_z
        for y in range(dims[1]):
            for z in range(dims[2]):
                for x in range(dims[0]):
                    block = grid[y][z][x]
                    if block is not None:
                        merged[oy + y][oz + z][ox + x] = block
    meta = {
        "data_version": root.get("MinecraftDataVersion"),
        "format": "litematic",
        "version": root.get("Version"),
    }
    metadata = root.get("Metadata") or {}
    if metadata.get("Name"):
        meta["name"] = str(metadata["Name"])
    return merged, meta


def _varints(data: bytes, count: int) -> list[int]:
    values: list[int] = []
    cursor = 0
    for _ in range(count):
        value = shift = 0
        while True:
            if cursor >= len(data) or shift > 35:
                raise BlueprintError("broken Sponge block data")
            byte = data[cursor]
            cursor += 1
            value |= (byte & 0x7F) << shift
            if not byte & 0x80:
                break
            shift += 7
        values.append(value)
    return values


def parse_sponge(root: dict) -> tuple[list[list[list[str | None]]], dict]:
    try:
        width, height, length = (int(root[key]) for key in ("Width", "Height", "Length"))
    except (KeyError, TypeError, ValueError) as error:
        raise BlueprintError("Sponge schematic has no dimensions") from error
    if max(width, height, length) > MAX_DIM or min(width, height, length) <= 0:
        raise BlueprintError(f"plan is {width}x{height}x{length}, allowed up to {MAX_DIM} per side")
    blocks = root.get("Blocks") if isinstance(root.get("Blocks"), dict) else {}
    palette = root.get("Palette") or blocks.get("Palette")
    data = root.get("BlockData")
    if data is None:
        data = blocks.get("Data")
    if not isinstance(palette, dict) or data is None:
        raise BlueprintError("Sponge schematic has no palette or block data")
    if isinstance(data, (bytes, bytearray)):
        indices = _varints(bytes(data), width * height * length)
    elif isinstance(data, list):
        indices = [int(value) for value in data]
    else:
        raise BlueprintError("unsupported Sponge block data type")
    states: list[str] = []
    lookup: dict[int, str] = {}
    for key, value in palette.items():
        try:
            lookup[int(value)] = _normalise_state(str(key))
        except (TypeError, ValueError):
            continue
    if not lookup:
        raise BlueprintError("Sponge palette is empty")
    max_index = max(lookup)
    states = [lookup.get(index, "minecraft:air") for index in range(max_index + 1)]
    grid = [[[None] * width for _ in range(length)] for _ in range(height)]
    cursor = 0
    for y in range(height):
        for z in range(length):
            for x in range(width):
                index = indices[cursor] if cursor < len(indices) else 0
                cursor += 1
                if index < len(states):
                    grid[y][z][x] = states[index]
    return grid, {"data_version": root.get("DataVersion"), "format": "sponge", "version": root.get("Version")}


def parse_schematic(data: bytes) -> tuple[list[list[list[str | None]]], dict]:
    root = read_nbt(data)
    if "Regions" in root:
        return parse_litematic(root)
    if "Width" in root and ("Palette" in root or isinstance(root.get("Blocks"), dict)):
        return parse_sponge(root)
    if "Width" in root and isinstance(root.get("Blocks"), (list, bytes, bytearray)):
        raise BlueprintError("legacy MCEdit .schematic with numeric block IDs is not supported; use .litematic or Sponge .schem")
    raise BlueprintError("unknown schematic format; use Litematica .litematic or Sponge .schem")


def _is_air(block: str) -> bool:
    return _block_id(block) in ("air", "cave_air", "void_air")


def plan_from_grid(grid: list[list[list[str | None]]], title: str, meta: dict | None = None) -> dict:
    """Turn a 3D block grid into internal palette/cells JSON. Enclosed air becomes explicit air."""
    height, length, width = len(grid), len(grid[0]), len(grid[0][0])
    converted: dict[str, int] = {}
    for y in range(height):
        for z in range(length):
            for x in range(width):
                block = grid[y][z][x]
                if block is not None and not _is_air(block):
                    grid[y][z][x] = _modernise_block(block, converted)
    meta = dict(meta or {})
    if converted:
        meta["converted"] = dict(sorted(converted.items()))
    if max(width, height, length) > MAX_DIM:
        raise BlueprintError(f"plan is {width}x{height}x{length}, allowed up to {MAX_DIM} per side")
    non_air = 0
    for y in range(height):
        for z in range(length):
            for x in range(width):
                block = grid[y][z][x]
                if block is not None and not _is_air(block):
                    non_air += 1
    if non_air == 0:
        raise BlueprintError("plan is empty")
    if non_air > MAX_BLOCKS:
        raise BlueprintError(f"plan has {non_air} blocks, allowed up to {MAX_BLOCKS}")
    # Flood fill air reachable from the bounding box border; only enclosed air is cleared explicitly.
    exterior = [[[False] * width for _ in range(length)] for _ in range(height)]
    todo: deque[tuple[int, int, int]] = deque()

    def air_at(x, y, z):
        if not (0 <= x < width and 0 <= y < height and 0 <= z < length):
            return False
        block = grid[y][z][x]
        return block is None or _is_air(block)

    for y in range(height):
        for z in range(length):
            for x in range(width):
                if (x in (0, width - 1) or y in (0, height - 1) or z in (0, length - 1)) and air_at(x, y, z):
                    if not exterior[y][z][x]:
                        exterior[y][z][x] = True
                        todo.append((x, y, z))
    while todo:
        x, y, z = todo.popleft()
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            nx, ny, nz = x + dx, y + dy, z + dz
            if air_at(nx, ny, nz) and not exterior[ny][nz][nx]:
                exterior[ny][nz][nx] = True
                todo.append((nx, ny, nz))
    palette: list[str] = []
    lookup: dict[str, int] = {}
    cells = [[[-1] * width for _ in range(length)] for _ in range(height)]
    for y in range(height):
        for z in range(length):
            for x in range(width):
                block = grid[y][z][x]
                if block is None or _is_air(block):
                    cells[y][z][x] = -2 if not exterior[y][z][x] else -1
                else:
                    if block not in lookup:
                        lookup[block] = len(palette)
                        palette.append(block)
                    cells[y][z][x] = lookup[block]
    plan = {"title": title or "Imported plan", "front": "south", "palette": palette, "cells": cells, "meta": meta}
    return plan


def buildable_problems(plan: dict) -> list[str]:
    palette = plan.get("palette") or []
    problems: list[str] = []
    for state in palette:
        name = _block_id(str(state))
        if name in FORBIDDEN:
            problems.append(f"forbidden block {name}")
        elif name in UNBUILDABLE or name.endswith(UNBUILDABLE_SUFFIXES):
            problems.append(f"needs special placement: {name}")
        elif name.startswith("potted_"):
            problems.append(f"needs special placement: {name}")
        elif not re.fullmatch(r"[a-z0-9_]+", name):
            problems.append(f"unknown block {name}")
    return sorted(set(problems))


def validate_plan(plan: dict) -> list[str]:
    palette, cells = plan.get("palette"), plan.get("cells")
    if not isinstance(palette, list) or not isinstance(cells, list) or not cells:
        raise BlueprintError("plan has no palette or cells")
    height, length, width = len(cells), len(cells[0]), len(cells[0][0])
    if max(width, height, length) > MAX_DIM:
        raise BlueprintError(f"plan is {width}x{height}x{length}, allowed up to {MAX_DIM} per side")
    count = 0
    for y, layer in enumerate(cells):
        if len(layer) != length:
            raise BlueprintError(f"row count mismatch in layer {y}")
        for z, row in enumerate(layer):
            if len(row) != width:
                raise BlueprintError(f"cell count mismatch in layer {y}, row {z}")
            for value in row:
                if not isinstance(value, int) or value < -2 or value >= len(palette):
                    raise BlueprintError(f"invalid palette index {value}")
                if value >= 0:
                    count += 1
    if count > MAX_BLOCKS:
        raise BlueprintError(f"plan has {count} blocks, allowed up to {MAX_BLOCKS}")
    problems = buildable_problems(plan)
    if problems:
        raise BlueprintError("; ".join(problems[:4]))
    return []


# ---------------------------------------------------------------- source adapters

def _candidate(**values) -> dict:
    base = {
        "source": "", "id": "", "title": "", "author": "", "url": "", "description": "", "tags": [],
        "dimensions": None, "blocks": 0, "downloads": 0, "views": 0, "top_blocks": [],
    }
    base.update(values)
    return base


def _int(text: str) -> int:
    match = re.search(r"[\d,.]+", text or "")
    if not match:
        return 0
    raw = match.group(0).replace(",", "")
    if raw.endswith("K"):
        return int(float(raw[:-1]) * 1000)
    if raw.endswith("M"):
        return int(float(raw[:-1]) * 1_000_000)
    try:
        return int(float(raw))
    except ValueError:
        return 0


def search_abfielder(query: str, limit: int = 5) -> list[dict]:
    url = ("https://abfielder.com/Products/BrowseProducts.php?game=minecraft&sort=relevance&productType=1&search="
           + urllib.parse.quote_plus(query))
    page = _text(url)
    hits: list[dict] = []
    seen: set[str] = set()
    for match in re.finditer(r'<a href="/Products/ProductDetails\.php\?id=(\d+)"[^>]*>(.*?)</a>', page, re.S):
        pid, card = match.group(1), match.group(2)
        if pid in seen:
            continue
        title_match = re.search(r'class="card-title[^"]*"[^>]*title="([^"]*)"', card)
        title = html.unescape(title_match.group(1)) if title_match else ""
        if not title:
            label = re.search(r'aria-label="View details for ([^"]*)"', match.group(0))
            title = html.unescape(label.group(1)) if label else f"Plan {pid}"
        creator_match = re.search(r'<p class="text-muted small[^"]*">\s*([^<]+?)\s*</p>', card)
        author = html.unescape(creator_match.group(1)).strip() if creator_match else ""
        stats = re.findall(r'<i class="fa-solid fa-(download|eye)"></i>\s*([\d,.KkMm]+)', card)
        counts = {kind: _int(value) for kind, value in stats}
        hits.append(_candidate(source="Abfielder", id=pid, title=title, author=author,
                               url=f"https://abfielder.com/Products/ProductDetails.php?id={pid}",
                               downloads=counts.get("download", 0), views=counts.get("eye", 0)))
        seen.add(pid)
        if len(hits) >= limit:
            break
    return hits


def detail_abfielder(candidate: dict) -> dict:
    page = _text(candidate["url"])
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page, flags=re.S)
    text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)))
    dims = re.search(r"Build dimensions\s+(\d+)\s*[×x]\s*(\d+)\s*[×x]\s*(\d+)\s+blocks", text)
    blocks = re.search(r"([\d,]+)\s+total blocks", text)
    views = re.search(r"([\d,]+)\s+Views", text)
    downloads = re.search(r"([\d,]+)\s+Downloads", text)
    tags_match = re.search(r"\bTags\s+(.+?)\s+(?:Product image|The Abfielder Store|Reports|$)", text)
    tags = []
    if tags_match:
        tags = [tag.strip() for tag in tags_match.group(1).split(",") if tag.strip()][:8]
    author = re.search(r"Created by\s+(.+?)\s+\d", text)
    title = re.search(r"<title>\s*(?:Minecraft Schematic\s+)?(.+?)(?:\s+by\s+.+?)?\s*\|\s*abfielder\.com", page, re.S)
    out = dict(candidate)
    out.update(
        title=html.unescape(title[1]).strip() if title else candidate.get("title", ""),
        author=html.unescape(author[1]).strip() if author else candidate.get("author", ""),
        dimensions=tuple(int(x) for x in dims.groups()) if dims else None,
        blocks=_int(blocks[1]) if blocks else candidate.get("blocks", 0),
        views=_int(views[1]) if views else candidate.get("views", 0),
        downloads=_int(downloads[1]) if downloads else candidate.get("downloads", 0),
        tags=tags or candidate.get("tags", []),
    )
    return out


def download_abfielder(candidate: dict) -> tuple[bytes, str]:
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
    product = _text(candidate["url"], opener=opener, use_cache=False)
    thank = re.search(r'href="(/Products/ProductDownloadThankYou\.php\?productId=[^"]+)"', product)
    if not thank:
        raise DownloadBlocked("no free download link on Abfielder")
    thank_url = "https://abfielder.com" + html.unescape(thank[1])
    page = _text(thank_url, opener=opener, use_cache=False, headers={"Referer": candidate["url"]})
    token = re.search(r"/Products/serveProductDownload\.php\?token=([0-9a-f]+)", page)
    if not token:
        raise DownloadBlocked("no download token on Abfielder")
    download_url = "https://abfielder.com/Products/serveProductDownload.php?token=" + token[1]
    try:
        data = _fetch(download_url, opener=opener, use_cache=False, max_bytes=MAX_FILE,
                      headers={"Referer": thank_url})
    except SourceError as error:
        raise DownloadBlocked(str(error)) from error
    return data, "litematic"


def _mineschematic_json(page: str) -> dict | None:
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', page, re.S)
    text = ""
    for chunk in chunks:
        try:
            text += json.loads('"' + chunk + '"')
        except ValueError:
            continue
    marker = '"schematic":'
    index = text.find(marker)
    if index < 0:
        return None
    try:
        value, _end = json.JSONDecoder().raw_decode(text[index + len(marker):])
        return value if isinstance(value, dict) else None
    except ValueError:
        return None


def _detail_mineschematic(slug: str) -> dict | None:
    page = _text("https://mineschematic.com/s/" + slug)
    data = _mineschematic_json(page)
    if not data or not data.get("slug"):
        return None
    top_blocks = [str(item.get("name", "")) for item in data.get("top_blocks") or []]
    tags = [str(data.get("category") or "")] + [str(tag) for tag in data.get("tags") or []] + [
        _block_id(name) for name in top_blocks[:8] if name]
    return _candidate(
        source="MineSchematic", id=str(data["slug"]), title=str(data.get("title") or slug),
        author=str(data.get("uploader_username") or ""), url="https://mineschematic.com/s/" + str(data["slug"]),
        description=str(data.get("description") or ""), tags=[t for t in dict.fromkeys(tags) if t],
        dimensions=(int(data.get("width") or 0), int(data.get("height") or 0), int(data.get("length") or 0)),
        blocks=int(data.get("block_count") or 0), downloads=int(data.get("downloads") or 0),
        views=int(data.get("views") or 0), top_blocks=top_blocks, min_version=str(data.get("min_game_version") or ""),
        required_mods=list(data.get("required_mods") or []),
    )


def search_mineschematic(query: str, limit: int = 4) -> list[dict]:
    page = _text("https://mineschematic.com/search?q=" + urllib.parse.quote_plus(query))
    slugs: list[str] = []
    for slug in re.findall(r'href="/s/([a-z0-9-]+)"', page):
        if slug not in slugs:
            slugs.append(slug)
        if len(slugs) >= limit:
            break
    results = []
    for slug in slugs:
        try:
            detail = _detail_mineschematic(slug)
            if detail:
                results.append(detail)
        except SourceError:
            continue
    return results


def download_mineschematic(candidate: dict) -> tuple[bytes, str]:
    url = f"https://mineschematic.com/api/schematics/{urllib.parse.quote(candidate['id'])}/download?format=litematic"
    try:
        data = _fetch(url, use_cache=False, max_bytes=MAX_FILE,
                      headers={"Referer": "https://mineschematic.com/s/" + candidate["id"]})
    except SourceError as error:
        if "CAPTCHA" in str(error):
            raise DownloadBlocked("MineSchematic requires a browser CAPTCHA for downloads") from error
        raise DownloadBlocked(str(error)) from error
    return data, "litematic"


def download_direct(url: str) -> tuple[bytes, str]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise SourceError("only http(s) URLs are allowed")
    extension = parsed.path.rsplit(".", 1)[-1].lower() if "." in parsed.path else "litematic"
    if extension not in ("litematic", "schem"):
        raise SourceError("URL must end in .litematic or .schem")
    return _fetch(url, use_cache=False, max_bytes=MAX_FILE), extension


SOURCES = {
    "Abfielder": (search_abfielder, detail_abfielder, download_abfielder),
    "MineSchematic": (search_mineschematic, None, download_mineschematic),
}


def search_sources(queries: list[str], limit_per_source: int = 4, progress=None) -> list[dict]:
    results: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for query in queries:
        for source, (search, detail, _download) in SOURCES.items():
            try:
                hits = search(query, limit_per_source)
                if detail:
                    hits = [detail(hit) for hit in hits[:limit_per_source]]
            except (SourceError, BlueprintError, ValueError) as error:
                if progress:
                    progress(f"{source} search failed: {error}")
                continue
            for hit in hits:
                key = (hit["source"], hit["id"])
                if key not in seen:
                    seen.add(key)
                    results.append(hit)
            if progress:
                progress(f"{source}: {len(hits)} hits for {query!r}")
    return results


def plan_name(candidate: dict) -> str:
    raw = f"{candidate.get('source', 'plan')}_{candidate.get('id', '')}".lower()
    raw = re.sub(r"[^a-z0-9_]+", "_", raw).strip("_")
    return raw[:28].rstrip("_") or "plan"


def save_plan(name: str, plan: dict) -> Path:
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,29}", name):
        raise BlueprintError(f"invalid plan name {name!r}")
    folder = plans_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, path)
    index_path = folder / "index.json"
    try:
        index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {"plans": {}}
        if not isinstance(index, dict) or not isinstance(index.get("plans"), dict):
            index = {"plans": {}}
    except (OSError, ValueError):
        index = {"plans": {}}
    meta = plan.get("meta") or {}
    index["plans"][name] = {
        "title": plan.get("title", name), "kind": meta.get("kind", ""), "tags": meta.get("tags", []),
        "source": meta.get("source", ""), "source_url": meta.get("source_url", ""),
        "converted": meta.get("converted", {}),
    }
    tmp_index = index_path.with_suffix(".tmp")
    tmp_index.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp_index, index_path)
    return path


def import_bytes(data: bytes, title: str = "", meta: dict | None = None) -> dict:
    grid, info = parse_schematic(data)
    merged_meta = {**(meta or {}), **info, "imported_at": int(time.time())}
    plan = plan_from_grid(grid, title or merged_meta.get("name") or "Imported plan", merged_meta)
    validate_plan(plan)
    return plan


def import_candidate(candidate: dict) -> tuple[str, dict]:
    source = candidate.get("source")
    if source == "Abfielder":
        data, ext = download_abfielder(candidate)
    elif source == "MineSchematic":
        data, ext = download_mineschematic(candidate)
    elif source == "URL":
        data, ext = download_direct(candidate["url"])
    else:
        raise SourceError(f"unknown source {source!r}")
    plan = import_bytes(data, candidate.get("title") or "Imported plan", {
        "source": source, "source_url": candidate.get("url", ""), "source_id": candidate.get("id", ""),
        "author": candidate.get("author", ""), "sha256": hashlib.sha256(data).hexdigest(), "ext": ext,
    })
    name = plan_name(candidate)
    save_plan(name, plan)
    return name, plan


# ---------------------------------------------------------------- CLI

def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Search and import Minecraft schematics.")
    sub = parser.add_subparsers(dest="command", required=True)
    search = sub.add_parser("search")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=4)
    imp = sub.add_parser("import")
    imp.add_argument("source")
    imp.add_argument("--name", default="")
    imp.add_argument("--title", default="")
    sub.add_parser("list")
    args = parser.parse_args(argv)
    if args.command == "search":
        found = search_sources([args.query], args.limit, progress=lambda line: print(line, file=sys.stderr))
        print(json.dumps(found, ensure_ascii=False, indent=2))
        return 0
    if args.command == "import":
        source = args.source
        if source.startswith(("http://", "https://")):
            candidate = _candidate(source="URL", id=Path(urllib.parse.urlparse(source).path).stem,
                                   title=args.title or Path(urllib.parse.urlparse(source).path).stem, url=source)
            data, ext = download_direct(source)
            plan = import_bytes(data, candidate["title"], {"source": "URL", "source_url": source, "ext": ext})
            name = args.name or re.sub(r"[^a-z0-9_]+", "_", candidate["title"].lower()).strip("_")[:28]
            save_plan(name, plan)
        else:
            data = Path(source).read_bytes()
            plan = import_bytes(data, args.title or Path(source).stem)
            name = args.name or re.sub(r"[^a-z0-9_]+", "_", (args.title or Path(source).stem).lower()).strip("_")[:28]
            save_plan(name, plan)
        print(json.dumps({"name": name, "title": plan["title"], "cells": len(plan["palette"])}, ensure_ascii=False))
        return 0
    if args.command == "list":
        folder = plans_dir()
        print(json.dumps(sorted(p.stem for p in folder.glob("*.json")) if folder.exists() else []))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
