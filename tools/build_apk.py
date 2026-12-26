"""Build and sign the standalone Anilingo Android APK from the local PWA assets."""

from __future__ import annotations

import os
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANDROID_DIR = ROOT / "android"
BUILD_DIR = ANDROID_DIR / "build"
DIST_DIR = ROOT / "dist"
WEB_FILES = [
    "index.html",
    "styles.css",
    "app.js",
    "lessons.js",
    "player.js",
    "credits.html",
    "credits.js",
    "manifest.webmanifest",
]


def find_sdk() -> Path:
    for env in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        val = os.getenv(env)
        if val and Path(val).exists():
            return Path(val)
    local_sdk = Path.home() / "AppData" / "Local" / "Android" / "Sdk"
    if local_sdk.exists():
        return local_sdk
    raise FileNotFoundError("Android SDK not found. Set ANDROID_HOME or install Android SDK.")


def highest_dir(parent: Path, prefix: str = "") -> Path:
    candidates = [p for p in parent.iterdir() if p.is_dir() and p.name.startswith(prefix)]
    if not candidates:
        raise FileNotFoundError(f"No matching directory in {parent}")
    candidates.sort(key=lambda p: [int(x) if x.isdigit() else x for x in p.name.replace("-", ".").split(".")])
    return candidates[-1]


def find_keytool() -> str:
    which = shutil.which("keytool")
    if which:
        return which
    java_root = Path(r"C:\Program Files\Java")
    if java_root.exists():
        matches = sorted(java_root.glob("*/bin/keytool.exe"))
        if matches:
            return str(matches[-1])
    raise FileNotFoundError("keytool executable not found.")


def run(cmd: list[str]) -> None:
    print(">", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def main() -> Path:
    sdk = find_sdk()
    build_tools = highest_dir(sdk / "build-tools")
    platform_dir = highest_dir(sdk / "platforms", "android-")
    android_jar = platform_dir / "android.jar"
    if not android_jar.exists():
        raise FileNotFoundError(f"Missing {android_jar}")

    aapt2 = str(build_tools / ("aapt2.exe" if os.name == "nt" else "aapt2"))
    d8 = str(build_tools / ("d8.bat" if os.name == "nt" else "d8"))
    zipalign = str(build_tools / ("zipalign.exe" if os.name == "nt" else "zipalign"))
    apksigner = str(build_tools / ("apksigner.bat" if os.name == "nt" else "apksigner"))

    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    BUILD_DIR.mkdir(parents=True)
    DIST_DIR.mkdir(exist_ok=True)

    # 1. Stage resources and launcher icons
    res_stage = BUILD_DIR / "res"
    shutil.copytree(ANDROID_DIR / "res", res_stage)
    (res_stage / "mipmap-xxhdpi").mkdir(parents=True, exist_ok=True)
    (res_stage / "mipmap-xxxhdpi").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "assets" / "icon-192.png", res_stage / "mipmap-xxhdpi" / "ic_launcher.png")
    shutil.copy2(ROOT / "assets" / "icon-512.png", res_stage / "mipmap-xxxhdpi" / "ic_launcher.png")

    # 2. Stage PWA files into assets/www/ (without sw.js so APK asset server serves directly)
    apk_assets = BUILD_DIR / "apk_assets"
    www_dir = apk_assets / "www"
    www_dir.mkdir(parents=True)
    for fname in WEB_FILES:
        shutil.copy2(ROOT / fname, www_dir / fname)
    shutil.copytree(ROOT / "assets", www_dir / "assets")

    # 3. Compile resources & link base APK
    compiled_res = BUILD_DIR / "res.zip"
    run([aapt2, "compile", "--dir", str(res_stage), "-o", str(compiled_res)])

    gen_java = BUILD_DIR / "gen"
    gen_java.mkdir()
    unaligned_apk = BUILD_DIR / "unaligned.apk"
    run([
        aapt2, "link",
        "-I", str(android_jar),
        "--manifest", str(ANDROID_DIR / "AndroidManifest.xml"),
        "-A", str(apk_assets),
        "-0", ".mp4",
        "-0", ".webp",
        "--auto-add-overlay",
        "--java", str(gen_java),
        "-o", str(unaligned_apk),
        str(compiled_res),
    ])

    # 4. Compile Java & DEX
    classes_dir = BUILD_DIR / "classes"
    classes_dir.mkdir()
    java_sources = [str(p) for p in (ANDROID_DIR / "src").rglob("*.java")]
    java_sources.extend(str(p) for p in gen_java.rglob("*.java"))
    run([
        "javac",
        "--release", "17",
        "-classpath", str(android_jar),
        "-d", str(classes_dir),
        *java_sources,
    ])

    dex_dir = BUILD_DIR / "dex"
    dex_dir.mkdir()
    class_files = [str(p) for p in classes_dir.rglob("*.class")]
    run([d8, "--min-api", "24", "--lib", str(android_jar), "--output", str(dex_dir), *class_files])

    # 5. Add classes.dex to APK & zipalign
    with zipfile.ZipFile(unaligned_apk, "a", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(dex_dir / "classes.dex", "classes.dex")

    aligned_apk = BUILD_DIR / "aligned.apk"
    run([zipalign, "-p", "-f", "4", str(unaligned_apk), str(aligned_apk)])

    # 6. Sign APK (env overrides for release signing, otherwise standard debug keystore)
    env_ks = os.getenv("ANILINGO_KEYSTORE", "").strip()
    std_debug_ks = Path.home() / ".android" / "debug.keystore"
    if env_ks:
        keystore = Path(env_ks)
        if not keystore.exists():
            raise FileNotFoundError(f"Configured ANILINGO_KEYSTORE not found: {keystore}")
        ks_pass = os.getenv("ANILINGO_KEYSTORE_PASS", "")
        key_pass = os.getenv("ANILINGO_KEY_PASS", ks_pass)
        alias = os.getenv("ANILINGO_KEY_ALIAS", "")
        if not ks_pass or not alias:
            raise ValueError("ANILINGO_KEYSTORE_PASS and ANILINGO_KEY_ALIAS are required with ANILINGO_KEYSTORE.")
    elif std_debug_ks.exists():
        keystore = std_debug_ks
        ks_pass, key_pass, alias = "android", "android", "androiddebugkey"
    else:
        keystore = ROOT / "data" / "anilingo-debug.keystore"
        ks_pass, key_pass, alias = "anilingo", "anilingo", "anilingo"
        keystore.parent.mkdir(parents=True, exist_ok=True)
        if not keystore.exists():
            run([
                find_keytool(), "-genkeypair",
                "-keystore", str(keystore),
                "-storepass", ks_pass,
                "-keypass", key_pass,
                "-alias", alias,
                "-keyalg", "RSA",
                "-keysize", "2048",
                "-validity", "10000",
                "-dname", "CN=Anilingo,O=Anilingo,C=US",
            ])

    out_apk = DIST_DIR / "Anilingo.apk"
    run([
        apksigner, "sign",
        "--ks", str(keystore),
        "--ks-key-alias", alias,
        "--ks-pass", f"pass:{ks_pass}",
        "--key-pass", f"pass:{key_pass}",
        "--out", str(out_apk),
        str(aligned_apk),
    ])
    run([apksigner, "verify", str(out_apk)])
    print(f"Built signed APK: {out_apk} ({out_apk.stat().st_size // 1024} KB)")
    return out_apk


if __name__ == "__main__":
    main()
