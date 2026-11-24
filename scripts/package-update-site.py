#!/usr/bin/env python3
"""Stage a Couch TV APK and update feed for a static HTTPS download site."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
GRADLE = ROOT / "tv-home" / "android" / "app" / "build.gradle.kts"
PAGE = ROOT / "update-site" / "index.html"
APPS_FILE = ROOT / "update-site" / "apps.json"
NEWS_FILE = ROOT / "update-site" / "news.json"
MEDIA_DIR = ROOT / "update-site" / "media"
SIGNING_CERT_FILE = ROOT / "update-site" / "signing-cert.sha256"
UPSTREAM_CACHE = ROOT / "dist" / "upstream-apks"
APK_HOSTS = {"github.com", "f-droid.org", "app.agseyl.ir"}
SOURCE_HOSTS = {"github.com", "gitlab.com"}
PACKAGE = re.compile(r"^package: name='([^']+)' versionCode='([0-9]+)' versionName='([^']*)'", re.MULTILINE)
SIGNER = re.compile(r"Signer #\d+ certificate SHA-256 digest:\s*([0-9a-f:]{64,95})", re.IGNORECASE)
VERSION = re.compile(r"[0-9]+(?:\.[0-9]+){0,3}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def android_build_identity() -> tuple[str, int, str]:
    source = GRADLE.read_text(encoding="utf-8")
    package = re.search(r'^\s*applicationId\s*=\s*"([A-Za-z0-9_.]+)"', source, re.MULTILINE)
    code = re.search(r"^\s*versionCode\s*=\s*(\d+)", source, re.MULTILINE)
    version = re.search(r'^\s*versionName\s*=\s*"([0-9]+(?:\.[0-9]+){0,3})"', source, re.MULTILINE)
    if not package or not code or not version:
        raise ValueError(f"could not read package ID, versionCode and versionName from {GRADLE}")
    return package.group(1), int(code.group(1)), version.group(1)


def android_build_tools() -> tuple[Path, Path]:
    roots = [
        os.environ.get("ANDROID_HOME"),
        os.environ.get("ANDROID_SDK_ROOT"),
        str(Path.home() / "Android" / "Sdk"),
        str(Path.home() / "Library" / "Android" / "sdk"),
        str(Path.home() / "AppData" / "Local" / "Android" / "Sdk"),
        os.environ.get("LOCALAPPDATA", "") + r"\Android\Sdk",
        str(ROOT / "build" / "android-sdk"),
    ]
    seen: set[Path] = set()
    for root in roots:
        if not root:
            continue
        sdk = Path(root).expanduser()
        if sdk in seen:
            continue
        seen.add(sdk)
        build_tools = sdk / "build-tools"
        if not build_tools.is_dir():
            continue
        versions = sorted(
            (p for p in build_tools.iterdir() if p.is_dir()),
            key=lambda p: tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[^0-9]+", p.name)),
            reverse=True,
        )
        for folder in versions:
            aapt = folder / ("aapt.exe" if os.name == "nt" else "aapt")
            apksigner = folder / ("apksigner.bat" if os.name == "nt" else "apksigner")
            if aapt.is_file() and apksigner.is_file():
                return aapt, apksigner
    raise ValueError("Android SDK build-tools with aapt and apksigner were not found; set ANDROID_HOME")


def inspect_release_apk(apk: Path, tools: tuple[Path, Path] | None = None) -> tuple[str, int, str, str]:
    aapt, apksigner = tools or android_build_tools()
    try:
        badging = subprocess.run(
            [str(aapt), "dump", "badging", str(apk)], check=True, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=60,
        ).stdout
        signature = subprocess.run(
            [str(apksigner), "verify", "--print-certs", str(apk)], check=True, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"could not inspect the release APK with Android SDK build-tools: {exc}") from exc

    match = PACKAGE.search(badging)
    if not match:
        raise ValueError("aapt did not report the APK package ID and version")
    signer_text = signature.stdout + "\n" + signature.stderr
    signers = {m.replace(":", "").lower() for m in SIGNER.findall(signer_text)}
    if len(signers) != 1:
        raise ValueError("the release APK must have exactly one verifiable signing certificate")
    return match.group(1), int(match.group(2)), match.group(3), next(iter(signers))


def verify_release_apk(apk: Path, expected_package: str, expected_code: int,
                       expected_version: str, tools: tuple[Path, Path] | None = None) -> None:
    try:
        expected_cert = SIGNING_CERT_FILE.read_text(encoding="ascii").strip().replace(":", "").lower()
    except OSError as exc:
        raise ValueError(f"could not read the pinned app signing certificate: {exc}") from exc
    if not re.fullmatch(r"[0-9a-f]{64}", expected_cert):
        raise ValueError("update-site/signing-cert.sha256 must contain one SHA-256 certificate digest")

    package, code, version, cert = inspect_release_apk(apk, tools)
    if package != expected_package:
        raise ValueError(f"APK package ID is {package!r}; expected {expected_package!r}")
    if code != expected_code:
        raise ValueError(f"APK versionCode is {code}; Gradle declares {expected_code}")
    if version != expected_version:
        raise ValueError(f"APK versionName is {version!r}; expected {expected_version!r}")
    if cert != expected_cert:
        raise ValueError("APK signing certificate does not match update-site/signing-cert.sha256")


def verified_upstream_apk(app: dict[str, object]) -> Path:
    filename = str(app["filename"])
    if not re.fullmatch(r"[A-Za-z0-9._-]+\.apk", filename):
        raise ValueError(f"invalid optional app filename: {filename!r}")

    expected_hash = str(app["sha256"]).lower()
    expected_size = int(app["size"])
    if not re.fullmatch(r"[0-9a-f]{64}", expected_hash) or expected_size <= 0:
        raise ValueError(f"invalid pinned checksum metadata for {filename}")

    local_apk = app.get("local_apk")
    if local_apk is not None:
        local_path = (ROOT / str(local_apk)).resolve()
        if not local_path.is_relative_to(ROOT) or not local_path.is_file():
            raise ValueError(f"local APK must exist inside the repository: {local_apk!r}")
        if local_path.stat().st_size != expected_size or sha256(local_path) != expected_hash:
            raise ValueError(f"local APK failed its pinned size or SHA-256 check: {filename}")
        return local_path

    url = str(app["asset_url"])
    parsed = urlparse(url)
    if (parsed.scheme != "https" or parsed.hostname not in APK_HOSTS or parsed.port is not None
            or parsed.username is not None or parsed.password is not None or not parsed.path.startswith("/")):
        raise ValueError(f"optional APK must come from an allow-listed HTTPS host: {url}")

    cached = UPSTREAM_CACHE / filename
    if cached.is_file() and cached.stat().st_size == expected_size and sha256(cached) == expected_hash:
        return cached

    UPSTREAM_CACHE.mkdir(parents=True, exist_ok=True)
    temporary = cached.with_suffix(cached.suffix + ".download")
    request = Request(url, headers={"User-Agent": "couch-tv-update-site-packager"})
    try:
        with urlopen(request, timeout=60) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output)
        if temporary.stat().st_size != expected_size or sha256(temporary) != expected_hash:
            raise ValueError(f"downloaded optional APK failed its pinned size or SHA-256 check: {filename}")
        temporary.replace(cached)
        return cached
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path, help="built couch-tv-home.apk")
    parser.add_argument("--base-url", default="https://app.agseyl.ir/couch-tv", help="public HTTPS site base URL")
    parser.add_argument("--output", type=Path, default=Path("dist/tv-agseyl-site"), help="staging folder")
    parser.add_argument("--version", help="override versionName read from the Android Gradle file")
    args = parser.parse_args()

    apk = args.apk.resolve()
    if not apk.is_file():
        parser.error(f"APK not found: {apk}")
    parsed = urlparse(args.base_url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.query or parsed.fragment
            or any(segment in (".", "..") for segment in parsed.path.split("/"))
            or not re.fullmatch(r"/[A-Za-z0-9_/-]*|", parsed.path)):
        parser.error("--base-url must be an HTTPS URL with an optional simple path")

    try:
        package, version_code, gradle_version = android_build_identity()
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    version = args.version or gradle_version
    if not VERSION.fullmatch(version):
        parser.error("version must be a dotted numeric version such as 0.12.2")
    try:
        verify_release_apk(apk, package, version_code, version)
    except ValueError as exc:
        parser.error(str(exc))

    try:
        news = json.loads(NEWS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        parser.error(f"could not read release notes: {exc}")
    if (not isinstance(news, dict) or news.get("version") != version
            or not isinstance(news.get("title"), str) or len(news.get("title", "")) > 120
            or not isinstance(news.get("summary"), str) or len(news.get("summary", "")) > 500
            or not isinstance(news.get("highlights"), list) or not news["highlights"]
            or len(news["highlights"]) > 8
            or any(not isinstance(line, str) or not line.strip() or len(line) > 240 for line in news["highlights"])):
        parser.error(f"release notes must contain a title, summary and highlights for version {version}")
    if not MEDIA_DIR.is_dir():
        parser.error(f"site media directory not found: {MEDIA_DIR}")

    output = args.output.resolve()
    releases = output / "releases"
    releases.mkdir(parents=True, exist_ok=True)
    staged_apk = releases / "couch-tv-home.apk"
    shutil.copy2(apk, staged_apk)
    base = args.base_url.rstrip("/")
    manifest = {
        "version": version,
        "title": news["title"],
        "summary": news["summary"],
        "highlights": news["highlights"],
        "url": f"{base}/releases/couch-tv-home.apk",
        "sha256": sha256(staged_apk),
        "size": staged_apk.stat().st_size,
    }
    (output / "update.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    shutil.copy2(NEWS_FILE, output / "news.json")
    shutil.copytree(MEDIA_DIR, output / "media", dirs_exist_ok=True)

    try:
        app_data = json.loads(APPS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        parser.error(f"could not read optional app catalog: {exc}")
    if not isinstance(app_data, list):
        parser.error("optional app catalog must be a JSON array")

    site_apps = []
    licenses = output / "licenses"
    licenses.mkdir(parents=True, exist_ok=True)
    inter_license = ROOT / "update-site" / "licenses" / "Inter-OFL.txt"
    if not inter_license.is_file():
        parser.error(f"missing Inter font license: {inter_license}")
    shutil.copy2(inter_license, licenses / inter_license.name)
    for app in app_data:
        if not isinstance(app, dict):
            parser.error("each optional app catalog item must be a JSON object")
        try:
            source_apk = verified_upstream_apk(app)
            license_name = str(app["license_file"])
            if not re.fullmatch(r"[A-Za-z0-9._-]+\.txt", license_name):
                raise ValueError(f"invalid license filename: {license_name!r}")
            license_source = ROOT / "update-site" / "licenses" / license_name
            if not license_source.is_file():
                raise ValueError(f"missing license file: {license_source}")
            source_url = str(app["source"])
            source_parsed = urlparse(source_url)
            if (source_parsed.scheme != "https" or source_parsed.hostname not in SOURCE_HOSTS
                    or source_parsed.port is not None or source_parsed.username is not None
                    or source_parsed.password is not None):
                raise ValueError(f"upstream source link must point to an allow-listed HTTPS host: {source_url}")
            staged_name = str(app["filename"])
            shutil.copy2(source_apk, releases / staged_name)
            shutil.copy2(license_source, licenses / license_name)
            catalog_item = {
                "id": str(app["id"]),
                "name": str(app["name"]),
                "version": str(app["version"]),
                "description": str(app["description"]),
                "url": f"{base}/releases/{staged_name}",
                "source": source_url,
                "license": str(app["license"]),
                "license_url": f"{base}/licenses/{license_name}",
                "sha256": str(app["sha256"]).lower(),
                "size": int(app["size"]),
            }
            if app.get("recommended") is True:
                catalog_item["recommended"] = True
            site_apps.append(catalog_item)
        except (KeyError, TypeError, ValueError, OSError) as exc:
            parser.error(f"invalid optional app entry: {exc}")
    (output / "apps.json").write_text(json.dumps(site_apps, indent=2) + "\n", encoding="utf-8")
    saturn = next((app for app in site_apps if app["id"] == "saturn-browser"), None)
    if saturn is not None:
        saturn_feed = {
            "tag_name": "v" + saturn["version"],
            "html_url": saturn["source"],
            "body": saturn["description"],
            "assets": [{
                "name": Path(urlparse(saturn["url"]).path).name,
                "browser_download_url": saturn["url"],
                "size": saturn["size"],
            }],
        }
        feed_dir = output / "saturn"
        feed_dir.mkdir(parents=True, exist_ok=True)
        (feed_dir / "update.json").write_text(json.dumps(saturn_feed, indent=2) + "\n", encoding="utf-8")
    shutil.copy2(PAGE, output / "index.html")
    print(f"Staged site files at: {output}")
    print("Upload the contents of this folder to " + base + ".")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
