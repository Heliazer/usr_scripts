#!/usr/bin/env python3
"""
Utilidad CLI para obtener el tamaño recursivo de un directorio o archivo.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import stat
import sys
from typing import Iterator


SUFFIXES = ("B", "KB", "MB", "GB", "TB", "PB")


def format_human(size: int) -> str:
    """Convierte bytes a formato legible con base 1024."""
    count = float(size)
    suffix_index = 0

    while count >= 1024 and suffix_index + 1 < len(SUFFIXES):
        count /= 1024
        suffix_index += 1

    precision = 1 if count < 10 and suffix_index > 0 else 0
    return f"{count:.{precision}f} {SUFFIXES[suffix_index]}"


def scandir_safe(path: Path) -> Iterator[os.DirEntry]:
    try:
        with os.scandir(path) as it:
            for entry in it:
                yield entry
    except PermissionError as exc:
        print(f"Advertencia: sin permisos para acceder a {path} ({exc})", file=sys.stderr)
    except OSError as exc:
        print(f"Advertencia: error al leer {path} ({exc})", file=sys.stderr)


def entry_size(entry: os.DirEntry) -> int:
    try:
        return entry.stat(follow_symlinks=False).st_size
    except OSError as exc:
        print(f"Advertencia: no se pudo obtener el tamaño de {entry.path} ({exc})", file=sys.stderr)
        return 0


def compute_size(path: Path) -> int:
    try:
        stat_result = path.lstat()
    except FileNotFoundError:
        raise FileNotFoundError(f"La ruta no existe: {path}") from None
    except OSError as exc:
        raise OSError(f"No se pudo acceder a {path}: {exc}") from exc

    mode = stat_result.st_mode
    if stat.S_ISLNK(mode):
        return 0
    if stat.S_ISREG(mode):
        return stat_result.st_size
    if not stat.S_ISDIR(mode):
        return 0

    total = 0
    for entry in scandir_safe(path):
        entry_path = Path(entry.path)
        try:
            total += compute_size(entry_path)
        except (FileNotFoundError, OSError) as exc:
            print(f"Advertencia: no se pudo procesar {entry_path} ({exc})", file=sys.stderr)
    return total


def collect_children(path: Path, include_files: bool) -> tuple[int, list[tuple[Path, int]]]:
    children: list[tuple[Path, int]] = []
    total = 0

    for entry in scandir_safe(path):
        if entry.is_symlink():
            continue
        entry_path = Path(entry.path)
        if entry.is_file(follow_symlinks=False):
            size = entry_size(entry)
            total += size
            if include_files:
                children.append((entry_path, size))
            continue

        if entry.is_dir(follow_symlinks=False):
            try:
                size = compute_size(entry_path)
            except (FileNotFoundError, OSError) as exc:
                print(f"Advertencia: no se pudo procesar {entry_path} ({exc})", file=sys.stderr)
                size = 0
            total += size
            children.append((entry_path, size))

    return total, children


def build_bar(share: float, width: int) -> str:
    if width <= 0:
        return ""
    filled = int(round(share * width))
    if share > 0 and filled == 0:
        filled = 1
    filled = min(width, max(0, filled))
    return "#" * filled + "." * (width - filled)


def format_size(size: int, human: bool) -> str:
    return format_human(size) if human else f"{size} bytes"


def label_for(path: Path, base: Path) -> str:
    try:
        relative = path.relative_to(base)
        return str(relative) or str(path.resolve())
    except ValueError:
        return str(path.resolve())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Calcula recursivamente el tamaño total de un archivo o directorio."
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Ruta objetivo (por defecto el directorio actual).",
    )
    parser.add_argument(
        "-H",
        "--human",
        action="store_true",
        help="Muestra el resultado en formato legible (KB, MB, ...).",
    )
    parser.add_argument(
        "-a",
        "--all",
        action="store_true",
        help="Incluye archivos además de directorios en el desglose.",
    )
    parser.add_argument(
        "-n",
        "--limit",
        type=int,
        default=8,
        help="Número de entradas a mostrar (0 para todas).",
    )
    parser.add_argument(
        "--dirs-only",
        action="store_true",
        help="Muestra solo directorios (los archivos se incluyen en el total).",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=40,
        help="Ancho de la barra visual.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    target = Path(args.path).expanduser()

    if not target.exists():
        print(f"La ruta no existe: {target}", file=sys.stderr)
        return 1

    try:
        if target.is_file():
            size = compute_size(target)
            print(f"{format_size(size, args.human)}\t{target.resolve()}")
            return 0
    except (FileNotFoundError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1

    include_files = args.all and not args.dirs_only

    try:
        total, children = collect_children(target, include_files=include_files)
    except (FileNotFoundError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1

    children.sort(key=lambda item: item[1], reverse=True)
    limit = args.limit if args.limit > 0 else len(children)
    shown = children[:limit]
    shown_total = sum(size for _, size in shown)
    remainder = max(0, total - shown_total)

    try:
        print(f"Ruta: {target.resolve()}")
        print(f"Total: {format_size(total, args.human)}")
        print()

        if not shown:
            if include_files:
                print("Sin entradas para mostrar.")
            else:
                print("No hay subdirectorios visibles. Usa --all para incluir archivos.")
            return 0

        for item_path, size in shown:
            share = size / total if total else 0
            bar = build_bar(share, args.width)
            size_str = format_size(size, args.human)
            percent = f"{share * 100:5.1f}%"
            print(f"{label_for(item_path, target):<30} {bar} {size_str:>10} ({percent})")

        if remainder > 0:
            share = remainder / total if total else 0
            bar = build_bar(share, args.width)
            size_str = format_size(remainder, args.human)
            percent = f"{share * 100:5.1f}%"
            print(f"{'Otros':<30} {bar} {size_str:>10} ({percent})")
    except BrokenPipeError:
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
