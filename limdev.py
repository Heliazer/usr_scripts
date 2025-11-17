#!/usr/bin/env python3
"""
Informe y limpieza opcional de entornos virtuales de Python dentro de un árbol.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(slots=True)
class VirtualEnvInfo:
    """Representa un entorno virtual detectado."""

    path: Path
    size: int
    python_version: str | None
    home: str | None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Busca entornos virtuales de Python en un directorio y permite eliminarlos."
    )
    parser.add_argument(
        "ruta",
        nargs="?",
        default=".",
        help="Ruta base que se va a escanear (por defecto el directorio actual).",
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Elimina sin pedir confirmación (no recomendado).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Solo muestra el informe sin borrar nada.",
    )
    return parser.parse_args()


def read_pyvenv_cfg(cfg_path: Path) -> tuple[str | None, str | None]:
    """Lee pyvenv.cfg y devuelve (version, home)."""
    version = None
    home = None
    try:
        for line in cfg_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = (item.strip() for item in line.split("=", 1))
            if key.lower() == "version":
                version = value
            elif key.lower() == "home":
                home = value
    except OSError as exc:
        print(f"Advertencia: no se pudo leer {cfg_path} ({exc})", file=sys.stderr)
    return version, home


def directory_size(path: Path) -> int:
    """Calcula el tamaño total del directorio evitando seguir enlaces simbólicos."""
    total = 0
    try:
        with os.scandir(path) as entries:  # type: ignore[name-defined]
            for entry in entries:
                try:
                    if entry.is_symlink():
                        continue
                    if entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
                    elif entry.is_dir(follow_symlinks=False):
                        total += directory_size(Path(entry.path))
                except OSError as exc:
                    print(
                        f"Advertencia: no se pudo acceder a {entry.path} ({exc})",
                        file=sys.stderr,
                    )
    except PermissionError as exc:
        print(f"Advertencia: sin permisos para {path} ({exc})", file=sys.stderr)
    except FileNotFoundError:
        pass
    return total


def discover_virtualenvs(base: Path) -> list[VirtualEnvInfo]:
    """Detecta entornos virtuales basados en la presencia de pyvenv.cfg."""
    envs: list[VirtualEnvInfo] = []
    stack = [base]
    seen: set[Path] = set()

    while stack:
        current = stack.pop()
        try:
            current = current.resolve()
        except OSError:
            continue

        if current in seen:
            continue
        seen.add(current)

        if not current.is_dir():
            continue

        cfg_path = current / "pyvenv.cfg"
        if cfg_path.is_file():
            version, home = read_pyvenv_cfg(cfg_path)
            size = directory_size(current)
            envs.append(
                VirtualEnvInfo(path=current, size=size, python_version=version, home=home)
            )
            continue

        try:
            for child in current.iterdir():
                if child.is_symlink():
                    continue
                if child.is_dir():
                    stack.append(child)
        except PermissionError as exc:
            print(f"Advertencia: sin permisos para {current} ({exc})", file=sys.stderr)
        except OSError as exc:
            print(f"Advertencia: no se pudo entrar en {current} ({exc})", file=sys.stderr)

    envs.sort(key=lambda env: env.path)
    return envs


def format_size(size: int) -> str:
    """Devuelve el tamaño en formato legible."""
    suffixes = ("B", "KB", "MB", "GB", "TB")
    count = float(size)
    index = 0
    while count >= 1024 and index + 1 < len(suffixes):
        count /= 1024
        index += 1
    precision = 1 if count < 10 and index > 0 else 0
    return f"{count:.{precision}f} {suffixes[index]}"


def confirm(prompt: str, default: bool = False, auto_yes: bool = False) -> bool:
    """Pregunta al usuario si desea continuar."""
    if auto_yes:
        return True

    options = "[s/N]" if not default else "[S/n]"
    while True:
        answer = input(f"{prompt} {options}: ").strip().lower()
        if not answer:
            return default
        if answer in ("s", "si", "sí"):
            return True
        if answer in ("n", "no"):
            return False
        print("Por favor responde con 's' o 'n'.")


def delete_virtualenv(env: VirtualEnvInfo) -> bool:
    """Elimina el entorno virtual indicado."""
    try:
        shutil.rmtree(env.path)
        return True
    except Exception as exc:  # pylint: disable=broad-except
        print(f"Error: no se pudo eliminar {env.path} ({exc})", file=sys.stderr)
        return False


def main() -> int:
    args = parse_args()
    base = Path(args.ruta).expanduser()

    if not base.exists():
        print(f"La ruta no existe: {base}", file=sys.stderr)
        return 1

    envs = discover_virtualenvs(base)

    if not envs:
        print("No se encontraron entornos virtuales en la ruta indicada.")
        return 0

    print("Entornos virtuales detectados:\n")
    for idx, env in enumerate(envs, start=1):
        version = env.python_version or "desconocida"
        size = format_size(env.size)
        home = f" (home: {env.home})" if env.home else ""
        print(f"{idx:2d}. {env.path} | Python {version} | {size}{home}")

    if args.dry_run:
        print("\nEjecución en modo --dry-run: no se eliminó ningún entorno.")
        return 0

    if not confirm(
        "\n¿Deseas eliminar todos los entornos listados?",
        default=False,
        auto_yes=args.yes,
    ):
        print("Operación cancelada por el usuario.")
        return 0

    print("\nEliminando entornos...")
    successes = 0
    for env in envs:
        if delete_virtualenv(env):
            successes += 1
            print(f"✔ Eliminado: {env.path}")
        else:
            print(f"✖ Falló: {env.path}")

    print(f"\nCompletado. {successes}/{len(envs)} entornos eliminados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
