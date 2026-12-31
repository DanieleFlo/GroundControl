"""CLI subcommands for the C functions (`spec native`)."""

from __future__ import annotations

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command
from groundcontrol.native.library import load
from groundcontrol.services.native_build import NativeBuildError, build_native_library

native_app = typer.Typer(help="Build the C functions of the local model and of repeated reads (`S081`, `S083`).")


@native_app.command("build")
def native_build(
    ctx: typer.Context,
    package: bool = typer.Option(False, "--package", help="Put the library in the package, before a release."),
) -> None:
    """Compile the C functions with a compiler that is already on this computer. Nothing is downloaded."""
    try:
        data = build_native_library(for_package=package)
    except (NativeBuildError, OSError) as exc:
        fail_command(ctx, "native.build", str(exc), code=1, error_code="NATIVE_BUILD_FAILED")
    emit_ok(ctx, "native.build", data)


@native_app.command("status")
def native_status(ctx: typer.Context) -> None:
    """Tell whether the C functions are in use or Python does the work."""
    library = load()
    emit_ok(ctx, "native.status", {"in_use": library is not None, "library": library._name if library else None})
