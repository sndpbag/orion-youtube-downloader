"""System diagnostics (`doctor`) and PyPI update checker."""

from __future__ import annotations

import shutil
import sqlite3
import sys
from importlib.metadata import version as pkg_version
from pathlib import Path

import httpx

from orion_downloader import __package_name__, __version__
from orion_downloader.config import ConfigManager
from orion_downloader.constants import HISTORY_DB_NAME, get_app_data_dir
from orion_downloader.core.models import DoctorCheck, UpdateCheckResult


def _parse_version_tuple(version_str: str) -> tuple[int, ...]:
    parts: list[int] = []
    for piece in version_str.strip().lstrip("v").split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts)


def run_doctor(
    config_manager: ConfigManager | None = None,
    db_path: Path | None = None,
) -> list[DoctorCheck]:
    """Run environment and application health checks."""
    checks: list[DoctorCheck] = []

    py_ok = sys.version_info >= (3, 12)
    checks.append(
        DoctorCheck(
            name="Python Runtime",
            ok=py_ok,
            detail=f"Python {sys.version.split()[0]}",
            required=True,
            suggestion=None if py_ok else "Install Python 3.12 or newer.",
        )
    )

    try:
        import yt_dlp
        import yt_dlp.version

        yt_ver = str(getattr(yt_dlp.version, "__version__", ""))
        if not yt_ver:
            yt_ver = pkg_version("yt-dlp")
        checks.append(
            DoctorCheck(
                name="yt-dlp Engine",
                ok=True,
                detail=f"yt-dlp {yt_ver}",
                required=True,
            )
        )
    except Exception as exc:
        checks.append(
            DoctorCheck(
                name="yt-dlp Engine",
                ok=False,
                detail=f"Import failed: {exc}",
                required=True,
                suggestion="Run 'pip install -U yt-dlp'.",
            )
        )

    ffmpeg_path = shutil.which("ffmpeg")
    checks.append(
        DoctorCheck(
            name="FFmpeg",
            ok=ffmpeg_path is not None,
            detail=ffmpeg_path or "Not found on PATH",
            required=True,
            suggestion=None
            if ffmpeg_path
            else "Install FFmpeg and add it to your system PATH.",
        )
    )

    ffprobe_path = shutil.which("ffprobe")
    checks.append(
        DoctorCheck(
            name="FFprobe",
            ok=ffprobe_path is not None,
            detail=ffprobe_path or "Not found on PATH",
            required=False,
            suggestion=None
            if ffprobe_path
            else "Install FFmpeg (includes ffprobe) for detailed media probing.",
        )
    )

    deno_path = shutil.which("deno")
    node_path = shutil.which("node")
    js_detail = deno_path or node_path or "Neither deno nor node found on PATH"
    checks.append(
        DoctorCheck(
            name="JS Runtime (Deno/Node)",
            ok=(deno_path is not None or node_path is not None),
            detail=js_detail,
            required=False,
            suggestion=None
            if (deno_path or node_path)
            else "Install Deno or Node.js for full yt-dlp YouTube challenge support.",
        )
    )

    cfg_mgr = config_manager or ConfigManager()
    try:
        cfg = cfg_mgr.load()
        cfg_state = "exists" if cfg_mgr.config_path.exists() else "defaults"
        checks.append(
            DoctorCheck(
                name="Configuration",
                ok=True,
                detail=f"{cfg_mgr.config_path} ({cfg_state})",
                required=True,
            )
        )
        dl_dir = cfg.resolved_download_directory()
        try:
            dl_dir.mkdir(parents=True, exist_ok=True)
            probe_file = dl_dir / ".orion_write_test"
            probe_file.write_text("ok", encoding="utf-8")
            probe_file.unlink()
            checks.append(
                DoctorCheck(
                    name="Download Directory",
                    ok=True,
                    detail=str(dl_dir),
                    required=True,
                )
            )
        except OSError as exc:
            checks.append(
                DoctorCheck(
                    name="Download Directory",
                    ok=False,
                    detail=f"{dl_dir} ({exc})",
                    required=True,
                    suggestion="Update 'download_directory' via 'orion-dl config set'.",
                )
            )
    except Exception as exc:
        checks.append(
            DoctorCheck(
                name="Configuration",
                ok=False,
                detail=str(exc),
                required=True,
                suggestion="Run 'orion-dl config reset'.",
            )
        )

    target_db = db_path or (get_app_data_dir() / HISTORY_DB_NAME)
    try:
        target_db.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(target_db) as conn:
            conn.execute("SELECT 1")
        checks.append(
            DoctorCheck(
                name="SQLite History DB",
                ok=True,
                detail=str(target_db),
                required=True,
            )
        )
    except Exception as exc:
        checks.append(
            DoctorCheck(
                name="SQLite History DB",
                ok=False,
                detail=str(exc),
                required=True,
            )
        )

    return checks


def check_for_updates(
    timeout: float = 5.0,
    client: httpx.Client | None = None,
) -> list[UpdateCheckResult]:
    """Check PyPI for newer versions of Orion YouTube Downloader and yt-dlp."""
    try:
        yt_dlp_ver = pkg_version("yt-dlp")
    except Exception:
        try:
            import yt_dlp.version

            yt_dlp_ver = str(yt_dlp.version.__version__)
        except Exception:
            yt_dlp_ver = "unknown"

    targets = [
        (__package_name__, __version__),
        ("yt-dlp", yt_dlp_ver),
    ]
    results: list[UpdateCheckResult] = []
    owns_client = client is None
    http_client = client or httpx.Client(timeout=timeout, follow_redirects=True)

    try:
        for pkg_name, current in targets:
            url = f"https://pypi.org/pypi/{pkg_name}/json"
            try:
                response = http_client.get(url)
                if response.status_code == 404:
                    results.append(
                        UpdateCheckResult(
                            package_name=pkg_name,
                            current_version=current,
                            latest_version=None,
                            update_available=False,
                            error="Not published on PyPI yet.",
                        )
                    )
                    continue
                response.raise_for_status()
                data = response.json()
                latest = str(data.get("info", {}).get("version", ""))
                is_newer = False
                if latest and current != "unknown":
                    is_newer = _parse_version_tuple(latest) > _parse_version_tuple(current)
                results.append(
                    UpdateCheckResult(
                        package_name=pkg_name,
                        current_version=current,
                        latest_version=latest or None,
                        update_available=is_newer,
                    )
                )
            except Exception as exc:
                results.append(
                    UpdateCheckResult(
                        package_name=pkg_name,
                        current_version=current,
                        latest_version=None,
                        update_available=False,
                        error=str(exc),
                    )
                )
    finally:
        if owns_client:
            http_client.close()

    return results
