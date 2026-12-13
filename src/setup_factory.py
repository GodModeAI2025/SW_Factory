"""Herdr Factory aus einem entpackten Paket einrichten."""

import shutil
import subprocess
import sys
from pathlib import Path

import ledger

APP = Path(__file__).resolve().parent
INSTALLED = APP.parent.name == ".herdr-factory" and APP.name == "app"
ROOT = APP.parent.parent if INSTALLED else APP.parent
MODULES = (
    "factory",
    "demo",
    "clone_guard",
    "herdr_link",
    "herdr_start",
    "issue_bridge",
    "github_reads",
    "project_profiles",
    "skill_library",
    "transfer",
    "setup_factory",
    "ledger",
    "journal_git",
    "model_bridge",
    "budget",
    "proposals",
    "meter",
    "protocol_lines",
    "session_runner",
    "process_guard",
    "project_journal",
    "capacity",
    "decisions",
    "decision_log",
    "adr_review",
    "adr_scan",
    "prior_art",
    "knowledge",
    "control",
    "jobs",
    "board",
    "interface",
    "supervision",
    "workers",
    "workflow",
    "activity",
    "teams",
    "toolchain",
    "runtime_files",
    "time_limit",
    "diff_view",
    "scheduling",
    "watch",
    "usage",
    "issue_ops",
)


def check_root(target):
    for folder in (target, *target.parents):
        if folder == target and (folder / ".git").exists():
            ledger.managed(folder)
            continue
        if (
            (folder / ".git").exists()
            or (folder / ".git").is_symlink()
            or ((folder / "HEAD").is_file() and (folder / "objects").is_dir() and (folder / "refs").is_dir())
        ):
            raise ValueError("Der Hauptordner muss außerhalb von Git-Repositories liegen.")


def install(target):
    if target.is_symlink():
        raise ValueError("Bitte einen unverlinkten Hauptordner wählen.")
    target = target.resolve()
    check_root(target)
    import capacity
    import budget
    import decisions
    import skill_library as library

    decisions.rules(ROOT)
    capacity.settings(ROOT)
    skills = ROOT / "00-Skills"
    for role in library.MODES:
        phase = "LEITUNG" if role in library.LEADERS else "GETESTET" if role == "reviewer" else "AKTIV"
        library.select([], phase, role, directory=skills)
    for folder in skills.iterdir():
        if folder.is_symlink() or (folder.is_file() and folder.name not in ("rollen.json", ".DS_Store")):
            raise ValueError("Unerwartete Datei oder Link in 00-Skills.")
        if folder.is_dir():
            library.read_skill(skills, folder.name)
    meta = target / ".herdr-factory"
    if target != ROOT:
        if INSTALLED:
            raise ValueError("Für weitere Installationen das entpackte Paket verwenden.")
        for name in (*ledger.ROOT_FILES, "00-Skills", "01-ADRs", ".herdr-factory"):
            if (target / name).exists() or (target / name).is_symlink():
                raise ValueError(f"{name} ist im Ziel bereits vorhanden. Anderen Hauptordner wählen.")
        files = [APP / (module + ".py") for module in MODULES]
        root_files = {name: ROOT / name for name in ledger.ROOT_FILES}
        root_files[".gitignore"] = APP / "arbeitsbereich.gitignore"
        if (
            any(p.is_symlink() or not p.is_file() for p in root_files.values())
            or target.is_relative_to(skills)
            or target.is_relative_to(ROOT / ".herdr-factory")
            or not (skills / "rollen.json").is_file()
            or skills.is_symlink()
            or any(p.is_symlink() for p in skills.rglob("*"))
            or any(p.is_symlink() or not p.is_file() for p in files)
        ):
            raise ValueError("Paket unvollständig, verlinkt oder Ziel innerhalb der Paketverwaltung.")
        target.mkdir(parents=True, exist_ok=True)
        meta.mkdir(mode=0o700)
        app = meta / "app"
        app.mkdir(mode=0o700)
        for src in files:
            shutil.copyfile(src, app / src.name)
        (target / "01-ADRs").mkdir()
        for rule in decisions.shipped(ROOT):
            shutil.copyfile(rule, target / "01-ADRs" / rule.name)
        shutil.copytree(skills, target / "00-Skills", ignore=shutil.ignore_patterns(".DS_Store"))
        for name, source in root_files.items():
            with (target / name).open("xb") as out:
                out.write(source.read_bytes())
        (target / "hf").chmod(0o755)
    for folder in (meta, meta / "projekte", meta / "zustand"):
        if folder.is_symlink():
            raise ValueError("Verlinkte Verwaltungsordner sind unzulässig.")
        folder.mkdir(mode=0o700, exist_ok=True)
    program = Path(".herdr-factory/app") if (meta / "app").is_dir() else Path("src")
    ledger.initialize(target, package_paths(target, program))
    budget.initialize(meta / "zustand", None)
    print(f"Hauptordner eingerichtet unter {target}", flush=True)
    return target / "hf"


def package_paths(target, program=Path("src")):
    to_track = [*ledger.ROOT_FILES, *(program / (m + ".py") for m in MODULES)]
    to_track += [
        p.relative_to(target)
        for p in (target / "00-Skills").rglob("*")
        if p.is_file() and p.name != ".DS_Store" and not p.name.startswith(".")
    ]
    import decisions

    to_track += [p.relative_to(target) for p in decisions.shipped(target)]
    if program == Path("src"):
        to_track += [
            Path(name)
            for name in (
                "docs/index.html",
                "docs/style.css",
                "docs/beispiel.js",
                "docs/film.js",
                "docs/ablauf.js",
                "docs/ablauf.css",
                "src/README.md",
                "src/arbeitsbereich.gitignore",
                "tests/_paths.py",
                "tests/measure.py",
                ".github/workflows/docs.yml",
                "docs/.nojekyll",
                "docs/README.md",
                "docs/ARCHITEKTUR.md",
                "docs/assets/factory.svg",
                "docs/assets/logo.svg",
                "docs/assets/cover.svg",
                "docs/assets/herdr-factory.jpg",
                "docs/assets/herdr-factory.mp4",
                "docs/architektur.js",
                "docs/struktur.css",
                "docs/daten.js",
                "docs/architektur/archify.zip",
                "docs/architektur/index.html",
                "docs/architektur/factory.svg",
                "docs/architektur/factory.json",
                "tools/docs.py",
                "tools/release.py",
                "tools/archify.py",
                "tools/archify-de/basis.json",
                "tools/archify-de/ansicht.json",
                "tools/archify-de/navigation.json",
                "README.md",
                "docs/KONZEPT.md",
                "docs/ARBEITSABLAUF.md",
                "docs/ENTSCHEIDUNGEN.md",
                "docs/TRANSFER.md",
                "docs/GITHUB.md",
                "docs/PRUEFUNG.md",
                "docs/QUELLEN.md",
                "docs/ZUGAENGE.md",
                "Einrichten.command",
                "Demo starten.command",
            )
            if (target / name).is_file()
        ]
        to_track += [p.relative_to(target) for p in (target / "tests").glob("test_*.py")]
    return to_track


def dialog():
    print("Herdr Factory · Leere Eingabe übernimmt die Vorgabe oder überspringt den Abschnitt.")
    path = input(f"Hauptordner [{ROOT}] > ").strip()
    hf = install(Path(path).expanduser() if path else ROOT)
    print("Mit opencode models findest du die IDs deines Anbieters. Keine Zugangsdaten eingeben.")
    opus = input("OpenCode-ID für Opus im Format Anbieter/Modell [später] > ").strip()
    if opus:
        sonnet = input("OpenCode-ID für Sonnet im Format Anbieter/Modell > ").strip()
        codex = input("Codex-Modell für die Responses-API [später] > ").strip()
        subprocess.run(
            [hf, "modelle", "--opus", opus, "--sonnet", sonnet, *(["--codex", codex] if codex else [])], check=True
        )
    print(
        "Registrierung erstellt im gewählten Projekt factory/, den lokalen Zweig factory/stand und eine Git-Ausnahme."
    )
    while name := input("Direkter Projektordner [fertig] > ").strip():
        kind = input("1 mit origin, 2 lokal vorhanden, 3 neu lokal anlegen [1] > ").strip() or "1"
        if kind not in ("1", "2", "3"):
            raise ValueError("Für die Projektart 1, 2 oder 3 wählen.")
        author = input("Git-Autor > ").strip()
        email = input("Git-E-Mail > ").strip()
        args = [hf, "projekt", name, "--autor", author, "--email", email]
        if kind == "1":
            login = input("GitHub-Login ohne @ [keine GitHub-Anbindung] > ").strip()
            if login:
                args.extend(["--github", login])
        else:
            args.append("--lokal")
            if kind == "3":
                args.append("--neu")
        subprocess.run(args, check=True)


if __name__ == "__main__":
    try:
        if len(sys.argv) == 1:
            dialog()
        elif len(sys.argv) == 2:
            install(Path(sys.argv[1]).expanduser())
        else:
            sys.exit("Verwendung: ./hf einrichten [Hauptordner]")
    except subprocess.CalledProcessError:
        sys.exit("Dieser Schritt ist fehlgeschlagen. Frühere Schritte bleiben erhalten.")
    except (KeyboardInterrupt, EOFError):
        sys.exit("Einrichtung beendet. Frühere Schritte bleiben erhalten.")
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(f"Einrichtung angehalten · {exc}")
