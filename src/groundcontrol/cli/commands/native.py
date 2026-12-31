"""CLI subcommands for the optional C functions (`spec native`)."""

from __future__ import annotations

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command
from groundcontrol.native.library import library_file, load
from groundcontrol.services.native_build import NativeBuildError, build_native_library

native_app = typer.Typer(help="Build the optional C functions that make repeated reads faster (`S081`).")


@native_app.command("build")
def native_build(ctx: typer.Context) -> None:
    """Compile the C functions with a compiler that is already on this computer. Nothing is downloaded."""
    try:
        data = build_native_library()
    except (NativeBuildError, OSError) as exc:
        fail_command(ctx, "native.build", str(exc), code=1, error_code="NATIVE_BUILD_FAILED")
    emit_ok(ctx, "native.build", data)


@native_app.command("status")
def native_status(ctx: typer.Context) -> None:
    """Tell whether the C functions are in use or Python does the work."""
    emit_ok(ctx, "native.status", {"in_use": load() is not None, "library": str(library_file())})
