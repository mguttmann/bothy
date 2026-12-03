# SPDX-License-Identifier: Apache-2.0
"""Windows release of the desktop app as MSIX with App Installer (brief M7-12, ADR 0037).

`make -C apps/client release-windows VERSION=<X.Y.Z> OUT=<dir>` (release.yml job build-windows):

1. the build branding with the publisher's bundle identifier (`branding_for`), then
   `flutter build windows --release` with the version and build number of
   `appdist.app_version`; the Dart code of the build must report that version
   (`check_dart_version`), and the version resource of the executable must name the app of
   the branding as company and product (`check_version_resource`), which also names the data
   folder of the app (docs/decisions.d/BRANDING-WIN-RC.md);
2. the package directory: the build output, the Visual C++ runtime the app loads (copied next
   to it, so the package needs no framework dependency), `AppxManifest.xml` from
   `appdist.appx_manifest` (identity, toast activator, URL scheme) and the logos taken from
   the app icon;
3. `makeappx pack` and `signtool sign` with the publisher's certificate (and its timestamp
   server of `windows.timestamp_url`, which a release requires and only the trial leaves
   empty), then `signtool verify /pa`;
4. `beta.appinstaller` pointing at the new MSIX (`appdist.appinstaller`); promotion writes
   `stable.appinstaller` later (`appdist.py promote-appinstaller`). Every build opens
   `stable.appinstaller` as its update path, so while `windows.update_url` publishes none yet
   (an HTTP 404 or 410, the first release) the step writes it too, pointing at the same MSIX
   (`first_stable`); any other answer stops the step.

The certificate comes from the environment `release-windows` (WINDOWS_SECRETS); without it the
step stops before the build, and template placeholders stop it too.

`make -C apps/client trial-windows` runs the same steps with a test publisher (D-W-127, brief
Design note 1 and 2): a self-signed certificate whose subject is the template's
`windows.publisher`, trusted in the machine's TrustedPeople and Root stores for the run only,
the update host on 127.0.0.1, and an app name that differs from the given branding's
(`trial_branding`), so a build that falls back to the neutral default fails the version
resource check. It builds the two versions of TRIAL_VERSIONS and then:

- installs the older build through `beta.appinstaller` (`Add-AppxPackage -AppInstallerFile`);
- refuses an MSIX of the newer build with a changed signature that `beta.appinstaller` points
  at, and the older build stays;
- points `beta.appinstaller` at the newer build and runs the same App Installer call, which
  updates the installed package to it;
- promotes it (`stable.appinstaller` points at the same MSIX) and installs from there afresh.

The result is written to `<out>/trial-windows.json`; packages and certificates of the run are
removed at the end, also after a failure.

Usage:
  windows.py release --version X.Y.Z --out DIR [--distribution FILE] [--branding FILE]
  windows.py trial --out DIR [--branding FILE]
Exit codes: 0 done, 1 a step failed (named on stderr), 2 usage error.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import io
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import appdist
import yaml
from common import (
    CLIENT,
    DEFAULT_BRANDING,
    TRIAL_VERSIONS,
    Runner,
    StepError,
    branded_tree,
    branding_for,
    check_dart_version,
    fail,
    require_env,
    serve,
    trial_identity,
    write_native_branding,
)

WINDOWS_SECRETS = ("WINDOWS_SIGNING_PFX", "WINDOWS_SIGNING_PFX_PASSWORD")
# The compiled Dart code of the app inside the build output.
DART_CODE = Path("data") / "app.so"
# The Visual C++ runtime a Flutter Windows app loads; copied into the package (app-local
# deployment), so the MSIX installs without a framework package. The files come from the redist
# folder of the build toolchain, which Microsoft's terms allow to redistribute (ADR 0078).
VC_RUNTIME = ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll")
LOGOS = ("StoreLogo.png", "Square150x150Logo.png", "Square44x44Logo.png")
ICON = CLIENT / "windows" / "runner" / "resources" / "app_icon.ico"
SDK_BIN = Path(r"C:\Program Files (x86)\Windows Kits\10\bin")
VS_ROOT = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Microsoft Visual Studio"


@dataclass
class Certificate:
    """A code signing certificate of this run (a PFX file and its password)."""

    pfx: Path
    password: str
    timestamp_url: str = ""


@dataclass
class Release:
    """What one Windows release step produced."""

    version: appdist.AppVersion
    msix: Path
    appinstaller: Path
    # `stable.appinstaller` of a first release (`first_stable`), else None.
    stable: Path | None = None


# The HTTP status of a GET of an address; the one network seam of `release`.
Status = Callable[[str], int]


def http_status(url: str) -> int:
    """Return the HTTP status of a GET of the https address `url`.

    Raises:
        StepError: no https address, or the network fails.
    """
    if not url.startswith("https://"):
        raise StepError(f"refusing a request to {url}")
    try:
        # Only https addresses, checked above.
        with urllib.request.urlopen(url, timeout=120) as resp:  # noqa: S310  # nosec B310
            return int(resp.status)
    except urllib.error.HTTPError as err:
        return err.code
    except OSError as err:
        raise StepError(f"GET {url}: {err}") from err


def first_stable(cfg: dict[str, Any], release: Release, status: Status) -> Release:
    """Write `stable.appinstaller` of a first release next to `beta.appinstaller`.

    The build opens `windows.update_url` + `stable.appinstaller` as its update path
    (`common.update_url`); before the first promotion that file does not exist. When the
    address answers 404 or 410 the release writes it for the same MSIX, so the path of the
    first build points at a file; a published file stays as it is (200).

    Raises:
        StepError: any other answer; the step cannot tell whether a stable file is published.
    """
    url = f"{cfg['windows']['update_url']}stable.appinstaller"
    code = status(url)
    if code == 200:
        return release
    if code not in (404, 410):
        raise StepError(f"{url} answered HTTP {code}; cannot tell whether it is published")
    stable = release.appinstaller.with_name("stable.appinstaller")
    beta = release.appinstaller.read_text(encoding="utf-8")
    stable.write_text(appdist.promote_appinstaller(cfg, beta), encoding="utf-8")
    return Release(release.version, release.msix, release.appinstaller, stable)


def require_windows() -> None:
    """Stop unless this is a Windows host (MSIX tools and App Installer).

    Raises:
        StepError: on any other system.
    """
    if sys.platform != "win32":
        raise StepError("release-windows and trial-windows need a Windows host")


def sdk_tool(name: str, sdk_bin: Path | None = None) -> Path:
    """Return the x64 `name` (makeappx.exe, signtool.exe) of the newest Windows SDK.

    Raises:
        StepError: no Windows SDK with that tool.
    """

    def version(path: Path) -> tuple[int, ...]:
        return tuple(int(p) for p in path.parent.parent.name.split("."))

    sdk_bin = sdk_bin or SDK_BIN
    found = [
        p
        for p in sdk_bin.glob(f"10.*/x64/{name}")
        if re.fullmatch(r"10(\.\d+)+", p.parent.parent.name)
    ]
    if not found:
        raise StepError(f"no Windows SDK with {name} under {sdk_bin}")
    return max(found, key=version)


def icon_png(ico: Path = ICON) -> bytes:
    """Return the largest PNG image of the app icon (an ICO file stores it as is).

    Raises:
        StepError: the icon holds no PNG image.
    """
    data = ico.read_bytes()
    _, _, count = struct.unpack("<HHH", data[:6])
    best: tuple[int, bytes] | None = None
    for i in range(count):
        width, _, _, _, _, _, size, offset = struct.unpack(
            "<BBBBHHII", data[6 + 16 * i : 22 + 16 * i]
        )
        image = data[offset : offset + size]
        if image.startswith(b"\x89PNG\r\n\x1a\n"):
            pixels = width or 256
            if best is None or pixels > best[0]:
                best = (pixels, image)
    if best is None:
        raise StepError(f"{ico} holds no PNG image for the package logos")
    return best[1]


def build_app(
    run: Runner,
    cfg: dict[str, Any],
    version: appdist.AppVersion,
    branding: Path,
    workdir: Path,
) -> tuple[Path, dict[str, Any]]:
    """Build the Windows app of `version`; return the output directory and the branding used.

    Raises:
        StepError: the build fails.
    """
    release_branding = branding_for(branding, cfg, workdir / "branding.yaml", "windows")
    with branded_tree(run, branding, release_branding):
        run(
            [
                "flutter",
                "build",
                "windows",
                "--release",
                f"--build-name={version.short}",
                f"--build-number={version.build}",
                "--dart-define-from-file=build/branding/dart_defines.json",
            ],
            cwd=CLIENT,
        )
    output = CLIENT / "build" / "windows" / "x64" / "runner" / "Release"
    if not output.is_dir():
        raise StepError(f"the Windows build wrote no {output}")
    doc = yaml.safe_load(release_branding.read_text(encoding="utf-8"))
    return output, doc


def check_version_resource(run: Runner, output: Path, app_name: str) -> None:
    """Check that the executable of the build `output` names `app_name` as company and product.

    The runner's `Runner.rc` takes both from `BRANDING_APP_NAME` of `<branding.h>`, and
    path_provider_windows puts the data folder of the app under them; a build that took the
    neutral default header instead of the generated one would look for its data elsewhere
    (docs/decisions.d/BRANDING-WIN-RC.md).

    Raises:
        StepError: the output has not exactly one executable, or a name differs.
    """
    executables = sorted(output.glob("*.exe"))
    if len(executables) != 1:
        raise StepError(f"expected one executable in {output}, found {executables}")
    path = str(executables[0]).replace("'", "''")
    # JSON keeps the names exactly: app_name may start or end with a space, which the line
    # output of PowerShell and its stripping would lose.
    found = powershell(
        run,
        f"$v = (Get-Item -LiteralPath '{path}').VersionInfo; "
        "ConvertTo-Json -Compress -InputObject @($v.CompanyName, $v.ProductName)",
    )
    try:
        names = json.loads(found)
    except json.JSONDecodeError:
        names = found
    if names != [app_name, app_name]:
        raise StepError(
            f"{executables[0].name}: the version resource names {names} as company and "
            f"product, the branding {app_name!r}"
        )
    print(f"version resource: {executables[0].name} names {app_name!r}", flush=True)


def trial_branding(branding: Path, out: Path) -> Path:
    """Write `branding` with the app name `<app_name> Trial` to `out` and return it.

    The trial builds with an app name that no tracked default holds, so the version resource
    check of `release_step` sees a build that fell back to the neutral default header.

    Raises:
        StepError: the branding file is missing or no mapping.
    """
    try:
        doc = yaml.safe_load(branding.read_text(encoding="utf-8"))
    except OSError as err:
        raise StepError(f"branding file {branding}: {err.strerror}") from err
    if not isinstance(doc, dict):
        raise StepError(f"branding file {branding} is no mapping")
    doc["app_name"] = f"{doc.get('app_name', '')} Trial".strip()
    out.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    return out


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in version.split(".") if p.isdigit())


def vc_redist(vs_root: Path | None = None) -> tuple[Path, str]:
    """Return the x64 CRT folder of the build toolchain's Visual C++ redist and its version.

    Every Visual Studio under `vs_root` names its default redist version in
    ``VC/Auxiliary/Build/Microsoft.VCRedistVersion.default.txt``; the newest of them wins, and
    its ``VC/Redist/MSVC/<version>/x64/Microsoft.VC*.CRT`` holds the runtime.

    Raises:
        StepError: no Visual Studio under `vs_root` has such a folder.
    """
    root = vs_root or VS_ROOT
    found: list[tuple[tuple[int, ...], Path, str]] = []
    for marker in root.glob("*/*/VC/Auxiliary/Build/Microsoft.VCRedistVersion.default.txt"):
        version = marker.read_text(encoding="utf-8").strip()
        x64 = marker.parents[2] / "Redist" / "MSVC" / version / "x64"
        found += [(_version_key(version), crt, version) for crt in x64.glob("Microsoft.VC*.CRT")]
    if not found:
        raise StepError(f"no Visual C++ redist of a Visual Studio under {root}")
    _, crt, version = max(found)
    return crt, version


def stage(
    output: Path,
    cfg: dict[str, Any],
    version: appdist.AppVersion,
    branding: Mapping[str, Any],
    package: Path,
    vs_root: Path | None = None,
) -> Path:
    """Lay out the package directory of the MSIX from the build `output`; return it.

    A file of `VC_RUNTIME` the build lacks comes from the toolchain's redist (`vc_redist`);
    the step prints the folder and the version it took.

    Raises:
        StepError: the build has not exactly one executable, or the Visual C++ runtime is
            neither in the build nor in the redist.
    """
    shutil.rmtree(package, ignore_errors=True)
    shutil.copytree(output, package)
    executables = sorted(p.name for p in package.glob("*.exe"))
    if len(executables) != 1:
        raise StepError(f"expected one executable in {output}, found {executables}")
    missing = [dll for dll in VC_RUNTIME if not (package / dll).is_file()]
    if missing:
        crt, redist_version = vc_redist(vs_root)
        print(f"stage: Visual C++ runtime {redist_version} from {crt}", flush=True)
        for dll in missing:
            if not (crt / dll).is_file():
                raise StepError(f"{dll} is neither in the build nor in {crt}")
            shutil.copy2(crt / dll, package / dll)
    assets = package / "Assets"
    assets.mkdir(exist_ok=True)
    logo = icon_png()
    for name in LOGOS:
        (assets / name).write_bytes(logo)
    manifest = appdist.appx_manifest(
        cfg,
        version=version,
        app_name=str(branding["app_name"]),
        url_scheme=str(branding["url_scheme"]),
        executable=executables[0],
    )
    (package / "AppxManifest.xml").write_text(manifest, encoding="utf-8")
    return package


def pack(run: Runner, package: Path, msix: Path) -> None:
    """Pack `package` into `msix` with makeappx."""
    run([sdk_tool("makeappx.exe"), "pack", "/o", "/d", package, "/p", msix])


def sign(run: Runner, msix: Path, cert: Certificate) -> None:
    """Sign `msix` with `cert` (SHA-256, with a timestamp when the certificate names a server)."""
    cmd: list[str | Path] = [
        sdk_tool("signtool.exe"),
        "sign",
        "/fd",
        "SHA256",
        "/f",
        cert.pfx,
        "/p",
        cert.password,
    ]
    if cert.timestamp_url:
        cmd += ["/tr", cert.timestamp_url, "/td", "SHA256"]
    run([*cmd, msix], redact=[cert.password])


def verify(run: Runner, msix: Path) -> None:
    """Run `signtool verify /pa`: the signature verifies to a trusted root.

    Raises:
        StepError: it does not.
    """
    run([sdk_tool("signtool.exe"), "verify", "/pa", "/v", msix])


@dataclass
class Plan:
    """Inputs of one Windows release step."""

    cfg: dict[str, Any]
    version: appdist.AppVersion
    out: Path
    branding: Path
    certificate: Certificate


def release_step(run: Runner, plan: Plan, workdir: Path) -> Release:
    """Build, package, sign and verify one version; write its `beta.appinstaller`.

    Raises:
        StepError: a step fails.
    """
    plan.out.mkdir(parents=True, exist_ok=True)
    output, branding = build_app(run, plan.cfg, plan.version, plan.branding, workdir)
    check_dart_version([output / DART_CODE], plan.version.short)
    check_version_resource(run, output, str(branding["app_name"]))
    package = stage(output, plan.cfg, plan.version, branding, workdir / "package")
    msix = plan.out / appdist.msix_name(plan.cfg, plan.version)
    pack(run, package, msix)
    sign(run, msix, plan.certificate)
    verify(run, msix)
    appinstaller = plan.out / "beta.appinstaller"
    appinstaller.write_text(
        appdist.appinstaller(plan.cfg, version=plan.version, channel=appdist.BETA),
        encoding="utf-8",
    )
    return Release(plan.version, msix, appinstaller)


def release(
    run: Runner,
    *,
    distribution: Path,
    version: str,
    out: Path,
    branding: Path,
    environ: Mapping[str, str],
    status: Status = http_status,
) -> Release:
    """The release step of release.yml with the publisher's certificate (module docstring).

    Raises:
        StepError: a secret is missing, the distribution holds placeholders, or a step fails.
        appdist.DistributionError: the distribution is not usable.
    """
    require_windows()
    secret = require_env(WINDOWS_SECRETS, environ, "release-windows")
    cfg = appdist.load(distribution)
    appdist.require_publisher_values(cfg)
    app_version = appdist.app_version(version)
    with tempfile.TemporaryDirectory(prefix="release-windows-") as tmp:
        workdir = Path(tmp)
        pfx = workdir / "signing.pfx"
        pfx.write_bytes(base64.b64decode(secret["WINDOWS_SIGNING_PFX"]))
        cert = Certificate(
            pfx=pfx,
            password=secret["WINDOWS_SIGNING_PFX_PASSWORD"],
            timestamp_url=cfg["windows"].get("timestamp_url", ""),
        )
        plan = Plan(cfg=cfg, version=app_version, out=out, branding=branding, certificate=cert)
        return first_stable(cfg, release_step(run, plan, workdir), status)


# ---- the trial ------------------------------------------------------------------------------


def powershell(
    run: Runner,
    script: str,
    *,
    env: Mapping[str, str] | None = None,
    check: bool = True,
    optional: bool = False,
) -> str:
    """Run `script` in Windows PowerShell (the Appx module); return its standard output.

    With `optional` a script that hangs is skipped instead of failing (cleanup steps).

    Raises:
        StepError: with `check`, the script fails.
    """
    done = run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            # Started from pwsh 7, Windows PowerShell inherits pwsh's PSModulePath, loads no
            # certificate provider and has no `Cert:` drive; the machine's path fixes that.
            "$env:PSModulePath = [Environment]::GetEnvironmentVariable('PSModulePath', 'Machine'); "
            "$ErrorActionPreference = 'Stop'; " + script,
        ],
        env=env,
        capture=True,
        check=check,
        optional=optional,
    )
    if done.returncode != 0:
        print(f"powershell exited with {done.returncode}: {done.stdout}{done.stderr}".rstrip())
        return ""
    return done.stdout.strip()


@contextlib.contextmanager
def trial_certificate(run: Runner, subject: str, workdir: Path) -> Iterator[Certificate]:
    """A self-signed code signing certificate with `subject`, trusted for this run only.

    signtool takes it as a PFX file of the run; the machine's TrustedPeople and Root stores
    trust it (App Installer and `signtool verify /pa` need a trusted chain). Its thumbprint is
    known before the first import, so both stores lose it at the end, also after a failure.
    """
    ident = trial_identity(workdir, subject)
    stores = ("LocalMachine\\TrustedPeople", "LocalMachine\\Root")
    try:
        for store in stores:
            powershell(
                run,
                "Import-Certificate -FilePath $env:TRIAL_CER "
                f"-CertStoreLocation Cert:\\{store} | Out-Null",
                env={"TRIAL_CER": str(ident.der)},
            )
        yield Certificate(pfx=ident.p12, password=ident.password)
    finally:
        for store in stores:
            powershell(
                run,
                f"Remove-Item -Path Cert:\\{store}\\{ident.thumbprint} "
                "-ErrorAction SilentlyContinue",
                check=False,
                optional=True,
            )


def installed_version(run: Runner, package_name: str) -> str:
    """Return the installed version of the package `package_name` ("" when not installed)."""
    return powershell(
        run,
        f"$p = Get-AppxPackage -Name '{package_name}'; if ($p) {{ Write-Output $p.Version }}",
        check=False,
    )


def install_from(run: Runner, url: str, *, check: bool = True) -> bool:
    """Run App Installer's install and update call with the `.appinstaller` file at `url`."""
    done = powershell(
        run, f"Add-AppxPackage -AppInstallerFile '{url}'; Write-Output installed", check=check
    )
    return done.endswith("installed")


def remove_package(run: Runner, package_name: str) -> None:
    """Remove the package `package_name` for this user when it is installed."""
    powershell(
        run,
        f"Get-AppxPackage -Name '{package_name}' | Remove-AppxPackage",
        check=False,
        optional=True,
    )


@dataclass
class TrialLog:
    """The checks a trial passed."""

    checks: list[str] = field(default_factory=list)

    def expect(self, ok: bool, check: str) -> None:
        """Record `check` as passed, or fail the trial with it.

        Raises:
            StepError: `ok` is false.
        """
        if not ok:
            raise StepError(f"trial check failed: {check}")
        print(f"trial: ok: {check}", flush=True)
        self.checks.append(check)


def corrupt_signature(msix: bytes) -> bytes:
    """Return `msix` with one byte of its signature (`AppxSignature.p7x`) changed.

    App Installer downloads only the blocks of an update that differ from the installed
    version, so a change elsewhere can lie in a block it never reads; the signature it always
    reads and checks.

    Raises:
        StepError: the package has no signature entry.
    """
    with zipfile.ZipFile(io.BytesIO(msix)) as archive:
        try:
            info = archive.getinfo("AppxSignature.p7x")
        except KeyError as err:
            raise StepError("the MSIX has no AppxSignature.p7x") from err
    name_length, extra_length = struct.unpack(
        "<HH", msix[info.header_offset + 26 : info.header_offset + 30]
    )
    at = info.header_offset + 30 + name_length + extra_length + info.compress_size // 2
    return msix[:at] + bytes([msix[at] ^ 0xFF]) + msix[at + 1 :]


def update_test(
    run: Runner, cfg: dict[str, Any], old: Release, new: Release, www: Path, base_url: str
) -> list[str]:
    """The update test of brief Design note 2 against the served `www` (module docstring).

    Raises:
        StepError: a check fails.
    """
    log = TrialLog()
    name = cfg["windows"]["package_name"]
    for release_ in (old, new):
        shutil.copy2(release_.msix, www / release_.msix.name)
    beta = www / "beta.appinstaller"
    beta_url = f"{base_url}beta.appinstaller"

    shutil.copy2(old.appinstaller, beta)
    install_from(run, beta_url)
    log.expect(
        installed_version(run, name) == old.version.msix,
        f"{old.version.short} installed through beta.appinstaller",
    )

    served = www / new.msix.name
    good = served.read_bytes()
    served.write_bytes(corrupt_signature(good))
    shutil.copy2(new.appinstaller, beta)
    refused = not install_from(run, beta_url, check=False)
    stays = installed_version(run, name)
    log.expect(
        refused and stays == old.version.msix,
        f"an MSIX with a changed signature is refused and {old.version.short} stays "
        f"(refused {refused}, "
        f"installed {stays or 'nothing'})",
    )
    served.write_bytes(good)

    install_from(run, beta_url)
    log.expect(
        installed_version(run, name) == new.version.msix,
        f"App Installer updated {old.version.short} to {new.version.short} from beta.appinstaller",
    )

    stable = www / "stable.appinstaller"
    stable.write_text(appdist.promote_appinstaller(cfg, beta.read_text(encoding="utf-8")), "utf-8")
    remove_package(run, name)
    install_from(run, f"{base_url}stable.appinstaller")
    log.expect(
        installed_version(run, name) == new.version.msix,
        f"stable.appinstaller installs the same MSIX {new.version.short} after promotion",
    )
    return log.checks


def trial(run: Runner, *, out: Path, branding: Path) -> list[str]:
    """Run the trial of the Windows chain with a test publisher; return the passed checks.

    Raises:
        StepError: a step or check fails.
    """
    require_windows()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="trial-windows-") as tmp:
        workdir = Path(tmp)
        www = workdir / "www"
        www.mkdir()
        with serve(www) as base_url:
            cfg = appdist.trial_distribution(
                base_url, appdist.load(appdist.TEMPLATE)["apple"]["sparkle"]["public_ed_key"]
            )
            name = cfg["windows"]["package_name"]
            renamed = trial_branding(branding, workdir / "trial-branding.yaml")
            with trial_certificate(run, cfg["windows"]["publisher"], workdir) as cert:
                releases = []
                try:
                    for version in TRIAL_VERSIONS:
                        step = workdir / f"build-{version}"
                        step.mkdir()
                        plan = Plan(
                            cfg=cfg,
                            version=appdist.app_version(version),
                            out=out / version,
                            branding=renamed,
                            certificate=cert,
                        )
                        releases.append(release_step(run, plan, step))
                finally:
                    # release_step leaves build/branding/ at the renamed branding.
                    write_native_branding(run, branding)
                checks = [
                    "signtool verify /pa passes for both builds",
                    "the version resource of both builds names the trial app name",
                ]
                try:
                    checks += update_test(run, cfg, releases[0], releases[1], www, base_url)
                finally:
                    remove_package(run, name)
    report = {
        "versions": list(TRIAL_VERSIONS),
        "checks": checks,
        "mechanism": "Add-AppxPackage -AppInstallerFile",
    }
    (out / "trial-windows.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return checks


def main(argv: list[str] | None = None, run: Runner | None = None) -> int:
    """Run `release` or `trial` (see the module docstring); returns the exit code."""
    parser = argparse.ArgumentParser(description="Windows release and trial of the desktop app.")
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("release", help="build, package and sign the MSIX of one version")
    r.add_argument("--version", required=True)
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--distribution", type=Path, default=appdist.TEMPLATE)
    r.add_argument("--branding", type=Path, default=DEFAULT_BRANDING)
    t = sub.add_parser("trial", help="the whole chain with a test publisher")
    t.add_argument("--out", type=Path, required=True)
    t.add_argument("--branding", type=Path, default=DEFAULT_BRANDING)
    args = parser.parse_args(argv)
    runner = run or Runner()
    try:
        if args.command == "release":
            result = release(
                runner,
                distribution=args.distribution,
                version=args.version,
                out=args.out,
                branding=args.branding,
                environ=os.environ,
            )
            files = [result.msix, result.appinstaller, *([result.stable] if result.stable else [])]
            print(f"release-windows: {', '.join(f.name for f in files)} in {args.out}")
        else:
            checks = trial(runner, out=args.out, branding=args.branding)
            print(f"trial-windows: {len(checks)} checks passed")
    except (StepError, appdist.DistributionError) as err:
        return fail(str(err))
    return 0


if __name__ == "__main__":
    sys.exit(main())
