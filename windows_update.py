"""Validate and install the complete Windows onedir package as one version."""
from pathlib import Path
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
import urllib.request


MIRROR = "https://v4.gh-proxy.org/"


def verify_digest(archive, digest):
    sha = hashlib.sha256()
    with open(archive, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    if sha.hexdigest() != digest:
        raise ValueError("更新包 SHA-256 校验失败，原版本未更改。")


def download_package(url, destination, *, size, digest, progress, cancelled, curl, validate):
    """Try the mirror before GitHub. Only the official feed supplies size and SHA-256."""
    target = Path(destination)
    if not url.startswith("https://github.com/signxer/Moisten/releases/download/"):
        raise ValueError("无效的更新包地址")
    errors = []
    for source, link, use_curl in (
        ("镜像", MIRROR + url, False),
        ("GitHub 直连", url, False),
        ("GitHub 直连（系统 curl）", url, True),
    ):
        if cancelled():
            return None
        progress(source, 0, size)
        try:
            if use_curl:
                if not curl(link, str(target)):
                    raise RuntimeError("系统 curl 下载失败")
            else:
                request = urllib.request.Request(link, headers={"User-Agent": "Moisten", "Accept-Encoding": "identity"})
                with urllib.request.urlopen(request, timeout=15 if link != url else 45) as response:
                    if response.status != 200 or not response.geturl().startswith("https://"):
                        raise RuntimeError("下载响应无效")
                    length = int(response.headers.get("Content-Length", 0))
                    if size and length and length != size:
                        raise ValueError("更新包大小不符")
                    total = size or length
                    received = 0
                    with target.open("wb") as stream:
                        while not cancelled():
                            block = response.read(128 * 1024)
                            if not block:
                                break
                            received += len(block)
                            if total and received > total:
                                raise ValueError("更新包超过预期大小")
                            stream.write(block)
                            progress(source, received, total)
                    if not cancelled() and total and received != total:
                        raise ValueError("下载不完整")
            if cancelled():
                target.unlink(missing_ok=True)
                return None
            if size and target.stat().st_size != size:
                raise ValueError("更新包大小不符")
            if not validate(target):
                raise ValueError("安装包格式无效")
            if digest:
                verify_digest(target, digest)
            return source
        except Exception as exc:
            target.unlink(missing_ok=True)
            errors.append(f"{source} · {exc}")
    raise RuntimeError("下载失败，" + "；".join(errors))


def stage_update(archive, installed, version, digest):
    """Extract beside the application, before shutting down a working session."""
    root = Path(installed).resolve().parent
    if not (root / "_internal").is_dir():
        raise ValueError("首次升级到目录版，请从下载页获取并完整解压 Windows ZIP。")
    verify_digest(archive, digest)
    stage = Path(tempfile.mkdtemp(prefix=".moisten-update-", dir=root))
    try:
        with zipfile.ZipFile(archive) as bundle:
            for item in bundle.infolist():
                name = item.filename
                if (not re.fullmatch(r"Moisten/(?:Moisten\.exe|_internal/[^:\\]*)?", name)
                        or ".." in name.split("/") or (item.external_attr >> 28) == 10):
                    raise ValueError("Windows 更新包目录结构异常")
            bundle.extractall(stage)
        new = stage / "Moisten"
        if (new / "_internal/VERSION").read_text(encoding="utf-8").strip() != version:
            raise ValueError("更新包版本号不匹配")
        with (new / "Moisten.exe").open("rb") as exe:
            if exe.read(2) != b"MZ":
                raise ValueError("无效的 Windows 程序")
        return str(new / "Moisten.exe")
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise


# Paths come from environment variables, never from interpolated shell text.
# Keep unrelated files in the application folder and all AppData intact.
_INSTALL = r"""
$ErrorActionPreference = 'Stop'
$root = $env:MOISTEN_INSTALL
$stage = $env:MOISTEN_STAGE
$old = Join-Path $stage 'backup'
$next = Join-Path $stage 'Moisten'
$exe = Join-Path $root 'Moisten.exe'
$runtime = Join-Path $root '_internal'
if (Get-Process -Id $env:MOISTEN_PID -ErrorAction SilentlyContinue) {
    Wait-Process -Id $env:MOISTEN_PID -Timeout 150 -ErrorAction SilentlyContinue
    if (Get-Process -Id $env:MOISTEN_PID -ErrorAction SilentlyContinue) { exit 1 }
}
New-Item -ItemType Directory -Path $old | Out-Null
try {
    Move-Item -LiteralPath $exe -Destination $old
    Move-Item -LiteralPath $runtime -Destination $old
    Move-Item -LiteralPath (Join-Path $next '_internal') -Destination $root
    Move-Item -LiteralPath (Join-Path $next 'Moisten.exe') -Destination $root
    Start-Process -FilePath $exe -WorkingDirectory $root
} catch {
    foreach ($item in @('Moisten.exe', '_internal')) {
        $backup = Join-Path $old $item
        $target = Join-Path $root $item
        if (Test-Path -LiteralPath $backup) {
            if (Test-Path -LiteralPath $target) { Move-Item -LiteralPath $target -Destination $next }
            Move-Item -LiteralPath $backup -Destination $root
        }
    }
    Start-Process -FilePath $exe -WorkingDirectory $root
    exit 1
}
Remove-Item -LiteralPath $stage -Recurse -Force
"""


def schedule_update(installed, staged):
    installed, staged = Path(installed).resolve(), Path(staged).resolve()
    stage = staged.parent.parent
    if (installed.name.lower() != "moisten.exe" or stage.parent != installed.parent
            or not stage.name.startswith(".moisten-update-") or staged != stage / "Moisten/Moisten.exe"):
        raise ValueError("请保持 Moisten.exe 和 _internal 在同一个目录中。")
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.Popen([str(shell), "-NoProfile", "-NonInteractive", "-Command", _INSTALL],
                     cwd=installed.parent, creationflags=subprocess.CREATE_NO_WINDOW,
                     env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1", MOISTEN_PID=str(os.getpid()),
                              MOISTEN_INSTALL=str(installed.parent), MOISTEN_STAGE=str(stage)))
