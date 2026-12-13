"""Befehle und Anzeige der Herdr Factory."""

import argparse
import json
from pathlib import Path

import skill_library as library
import budget
from jobs import question_text


def parser():
    p = argparse.ArgumentParser(description="Herdr Factory · lokale Aufträge und Entscheidungen")
    p.add_argument("--state", help="getrennte lokale Kartei")
    p.add_argument("--hauptordner", type=Path, help="gemeinsamer Projektordner")
    p.add_argument("--json", action="store_true", help="maschinenlesbare Ausgabe")
    sub = p.add_subparsers(dest="action", required=True)

    def cmd(name, helptext, *args):
        tool = sub.add_parser(name, help=helptext, description=helptext)
        for arg in args:
            tool.add_argument(arg)
        return tool

    for label, desc, args in (
        ("meta", "Meta im Hauptordner", ()),
        ("orchestrator", "Leitung eines Projekts", ("projekt",)),
    ):
        lead = cmd(label, desc + " · ohne Option Vorschau", *args)
        group = lead.add_mutually_exclusive_group()
        group.add_argument("--bestaetigt", action="store_true", help="kostenpflichtiger Start möglich")
        group.add_argument("--beendet", action="store_true", help="nach Sitzungsende abmelden")
        group.add_argument("--startinfo", action="store_true", help="Nur Zugang und Budget anzeigen")
    for action, desc in [
        ("delegieren", "Aktiven Auftrag an Projektleitung geben"),
        ("melden", "Projektstand an Meta melden"),
    ]:
        cmd(action, desc, "key").add_argument("--bestaetigt", action="store_true", required=True)
    cmd("vorschlaege", "Anfragen aus den Leitungen prüfen")
    cmd("freigeben", "Einen aktuellen Vorschlag bestätigen. Modellkosten möglich", "code")
    cmd("ablehnen", "Vorschlag schließen", "code").add_argument("--grund", help="Rückmeldung für einen ADR-Entwurf")
    adr = cmd("adr", "ADR-Funde und Entscheidungen prüfen")
    action = adr.add_mutually_exclusive_group()
    action.add_argument("--aktiv", action="store_true", help="Verbindliche Regeln mit Geltungsbereich anzeigen")
    action.add_argument("--einreichen", metavar="FUND", help="Gesichteten Fund in die QS geben")
    action.add_argument("--aktualisieren", action="store_true", help="Leitungen mit veraltetem ADR-Stand anzeigen")
    adr.add_argument("--bestaetigt", action="store_true", help="Veraltete Leitungen neu starten. Modellkosten möglich")
    cmd("recherche", "Bestätigte Recherchen und Befunde anzeigen").add_argument("--projekt")
    stats = cmd("statistik", "Status der Factory-Sitzungen in Herdr")
    stats.add_argument("--projekt")
    stats.add_argument("--verlauf", action="store_true", help="Auch abgeschlossene Arbeitersitzungen anzeigen")
    desk = cmd("leitstand", "Arbeiter, Handoffs und verknüpfte Issues im Vordergrund betreuen")
    desk.add_argument("--einmal", action="store_true")
    desk.add_argument("--bestaetigt", action="store_true", help="Meta und Modellbenachrichtigungen zulassen")
    desk.add_argument("--anfordern", action="store_true", help="bei Warnung zusätzlich den Arbeiter um Übergabe bitten")
    for tool in (desk, stats):
        tool.add_argument(
            "--codex-abo", action="store_true", help="bei Codex-Arbeitern Kontingent des aktuellen Kontos abrufen"
        )
    handoff = cmd("handoff", "Technischen Stand lokal sichern", "key")
    handoff.add_argument("--notiz")
    handoff.add_argument("--anfordern", action="store_true")
    handoff.add_argument("--bestaetigt", action="store_true")
    alt = cmd("ersatz", "Alternative Modelle für bestätigte Übernahmen einrichten")
    for name in ("openai", "lokal", "codex"):
        alt.add_argument("--" + name)
    alt.add_argument("--denkstufe", action="append", default=[], metavar="WEG=STUFE",
                     help="Je Ersatzweg rolle, standard, low, medium, high oder xhigh")
    cmd("sichern", "Zentrale Regeln oder eine Projektleitung sichern").add_argument("--projekt")
    journal = cmd("journal", "Journalzweig und lokale Ansicht überprüfen", "projekt")
    journal.add_argument("--wiederherstellen", action="store_true", help="Fehlende Dateien ergänzen")
    cmd("projekte", "Registrierte Profile und Projektleitungen anzeigen")
    cmd("rollen", "Aktuelle Rollen und Modellzuordnung ansehen")
    team = cmd("team", "Fachrollen und Pflichtschritte für neue Aufträge verwalten")
    owner = team.add_mutually_exclusive_group(required=True)
    owner.add_argument("--projekt")
    owner.add_argument("--meta", action="store_true", help="Für alle Projekte")
    team.add_argument("--name", help="Name der Fachrolle, z. B. barrierefreiheit")
    team.add_argument("--rolle", choices=("architekt", "entwickler", "tester", "reviewer"))
    team.add_argument("--skill", action="append", default=[], help="Zentraler Skill, wiederholbar")
    team.add_argument("--pflicht", action="store_true")
    team.add_argument("--entfernen", action="store_true")
    team.add_argument("--bestaetigt", action="store_true")
    cmd("skills", "Zentrale Bibliothek prüfen und anzeigen")
    m = cmd("modelle", "OpenCode-IDs und Codex-Modell zentral setzen")
    m.add_argument("--codex", help="Modell-ID für Prüfung und Codex-Übernahmen")
    m.add_argument("--opus")
    m.add_argument("--sonnet")
    m.add_argument("--denkstufe", action="append", default=[], metavar="ROLLE=STUFE",
                   help="Mehrfach möglich. Stufen " + ", ".join(library.EFFORTS))
    access = cmd("zugang", "Modellweg und monatliches API-Budget prüfen oder mit --bestaetigt setzen")
    goal = access.add_mutually_exclusive_group(required=True)
    goal.add_argument("--projekt")
    goal.add_argument("--meta", action="store_true")
    access.add_argument("--modus", choices=("rollen", "lokal"), help="lokal erzwingt das lokale Ersatzmodell")
    access.add_argument("--profil", help="Nur Kürzel, z. B. STUDIO. Keinen Schlüssel eingeben.")
    label = access.add_mutually_exclusive_group()
    label.add_argument("--budgetname", metavar="NAME", help="Lokaler Anzeigename, z. B. Studio. Ändert kein API-Konto.")
    label.add_argument("--kostenstelle", dest="budgetname", help=argparse.SUPPRESS)
    access.add_argument("--anfragen", help="API-Anfragen im UTC-Monat, 0 sperrt, offen hebt die Grenze auf")
    access.add_argument("--rolle", action="append", default=[], metavar="ROLLE=ANZAHL",
                        help="Zusätzliche Rollengrenze oder ROLLE=offen")
    access.add_argument("--ausgabe", help="Höchstens so viele Ausgabetokens je API-Anfrage oder offen")
    access.add_argument("--bestaetigt", action="store_true")
    pr = cmd("projekt", "Direkten Projektordner registrieren", "name")
    pr.add_argument("--autor", required=True)
    pr.add_argument("--email", required=True)
    pr.add_argument("--github")
    pr.add_argument("--lokal", action="store_true")
    pr.add_argument("--wechsel", action="store_true", help="Profil ohne offene Aufträge umstellen")
    pr.add_argument(
        "--journal-uebernehmen", action="store_true", help="Geprüften Journalzweig bei Erstregistrierung einbinden"
    )
    pr.add_argument("--neu", action="store_true")
    cmd("doctor", "Versionen und Umgebung ohne Kontoprüfung").add_argument("--projekt")
    demo = cmd("demo", "Lokaler Probelauf mit zwei Aufgaben, Test und Übergabe")
    demo.add_argument("--wahl", choices=["1", "2"], default="1")
    demo.add_argument("--interaktiv", action="store_true")
    cmd("scan", "Git-Projekte direkt unter einem Ordner anzeigen", "ordner")
    cmd("check", "Lanes und Rechnerreserven prüfen").add_argument("key", nargs="?")
    cmd("liste", "Alle Aufträge und offenen Fragen")
    n = cmd("neu", "Lokalen Auftrag anlegen", "projekt", "titel")
    gh = cmd("issue", "Offenes GitHub-Issue lesen und als lokalen Auftrag speichern", "projekt", "repo")
    gh.add_argument("nummer", type=int)
    for creator in (n, gh):
        creator.add_argument("--ziel", required=True)
        creator.add_argument("--klaeren", action="store_true", help="Vier Rückfragen vor der ersten Reservierung")
        creator.add_argument(
            "--ressource", action="append", default=[], help="Geteilte Ressource, z. B. simulator, db oder port:8080"
        )
        creator.add_argument("--datei", action="append", required=True, help="genauer Pfad im Projekt, wiederholbar")
    cmd("klaeren", "Ziel, Grenzen, Sonderfälle und Abnahme nacheinander klären", "key")
    env = cmd("umgebung", "Laufzeiten am aktuellen Git-Stand des Projekts prüfen", "projekt")
    env.add_argument("--pruefen", action="store_true", help="Versionsabfrage im geschützten Suchpfad")
    need = cmd("werkzeug", "Fehlende Laufzeit mit Versionsnummer und Grund anfordern", "key", "name", "version")
    need.add_argument("--grund", required=True)
    package = cmd("laufzeit", "Eine angeforderte Laufzeit im Projekt prüfen und gezielt bereitstellen", "key")
    package.add_argument("--sha256", help="Vom vorherigen Aufruf angezeigter Paketfingerabdruck")
    package.add_argument("--bestaetigt", action="store_true", help="Privates Paket prüfen und Werkzeugfrage beantworten")
    cmd("zeige", "Vollständiger Auftrag mit Verlauf", "key")
    cmd("vergleich", "Private HTML-Ansicht von Basis und Arbeitscommit erstellen", "key")
    limit = cmd("zeitlimit", "Gemeinsame Laufzeit aller Arbeitersitzungen eines Auftrags", "key")
    limit.add_argument("--minuten", type=int, help="Gesamtzeit in Minuten. 0 hebt die Grenze auf")
    limit.add_argument("--bestaetigt", action="store_true")
    cmd("start", "Arbeitsplatz reservieren, lokalen Klon vorbereiten", "key")
    queue = cmd("warteschlange", "Reihenfolge und Sperren prüfen")
    queue.add_argument("--bestaetigt", action="store_true", help="Freie Arbeitsplätze reservieren, keine Modellstarts")
    add = cmd("einreihen", "Künftige Reservierung durch den bestätigten Leitstand zulassen", "key")
    add.add_argument("--bestaetigt", action="store_true", required=True)
    cmd("austragen", "Geplante Reservierung zurücknehmen", "key")
    restart = cmd("wiederanlauf", "Unterbrochene Sitzungen und reservierte Aufträge prüfen")
    restart.add_argument("key", nargs="?")
    restart.add_argument("--bestaetigt", action="store_true", help="Beendete Sitzung sichern und freigeben")
    follow = cmd("fortsetzen", "Im bestehenden Gespräch eine Nachricht senden. Modellkosten möglich", "key")
    follow.add_argument("--text", required=True, help="Fachlicher Hinweis zum selben Auftrag")
    follow.add_argument("--bestaetigt", action="store_true", required=True)
    cmd("festhalten", "Geprüfte Dateiauswahl lokal im Arbeitsklon committen", "key", "text")
    preview = cmd("brief", "Auftrag für die nächste Rolle vorab lesen", "key")
    cmd("archivieren", "Auftrag ohne Freigabe stilllegen, Inhalte behalten", "key").add_argument(
        "--bestaetigt", action="store_true", required=True
    )
    cmd("pause", "Arbeitsplatz freigeben, Klon beibehalten", "key")
    q = cmd("frage", "Eine fachliche Entscheidung anfordern", "key", "text")
    q.add_argument("--option", action="append", default=[])
    personal = cmd("persoenlich", "Eigene Rückfrage zum manuellen Weitergeben vorbereiten, ohne Modellstart", "key")
    personal.add_argument("--frage", help="Nur den beabsichtigten Fragetext angeben. Ohne Option offene Frage anzeigen.")
    personal.add_argument("--cli", choices=("claude", "codex"), help="Selbst bediente CLI, ohne automatischen Start")
    personal.add_argument("--bestaetigt", action="store_true", help="Frage im Projekt speichern und Auftrag anhalten")
    cmd("antwort", "Genau eine offene Frage lokal beantworten", "key", "text")
    s = cmd("senden", "Rückfrage explizit als GitHub-Kommentar veröffentlichen", "key", "repo")
    s.add_argument("issue", type=int)
    s.add_argument("--erlaube", action="append", required=True)
    s.add_argument("--bestaetigt", action="store_true", required=True)
    w = cmd("wache", "Verknüpfte GitHub-Fragen im Vordergrund abrufen")
    w.add_argument("--einmal", action="store_true")
    w.add_argument("--intervall", type=int, default=120)
    l = cmd("sitzung", "Neue Herdr-Sitzung öffnen. Codex nur eingeschränkt. Modellkosten möglich", "key")
    for action in (preview, l):
        action.add_argument("--rolle", help="Arbeitsrolle oder im Auftrag festgelegte Fachrolle")
        action.add_argument("--skill", action="append", default=[])
        action.add_argument("--uebernehmen", choices=["codex", "openai", "lokal"],
                            help="Letzte Rolle mit anderer CLI oder anderem Modell fortsetzen")
    l.add_argument("--bestaetigt", action="store_true", required=True)
    l.add_argument("--grund", help="Grund für einen Modellwechsel, ohne Zugangsdaten")
    end = cmd("abmelden", "Nach manuellem Sitzungsende Reservierung lösen", "key")
    end.add_argument("--beendet", action="store_true", required=True)
    end.add_argument("--notiz")
    check = cmd("test", "Vertrauenswürdigen Test in einem frischen Klon starten", "key")
    check.add_argument("befehl", nargs=argparse.REMAINDER)
    u = cmd("urteil", "Externes oder menschliches Prüfurteil festhalten", "key", "sha")
    u.add_argument("--von", required=True)
    u.add_argument("--befund", required=True)
    for level in ("muss", "soll", "hinweis"):
        u.add_argument("--" + level, action="append", default=[], metavar="TEXT", help="Einzelbefund, wiederholbar")
    outcome = u.add_mutually_exclusive_group(required=True)
    outcome.add_argument("--ok", action="store_true")
    outcome.add_argument("--zurueck", action="store_true")
    cmd("abnehmen", "Genau diesen geprüften Commit lokal akzeptieren", "key", "sha")
    cmd("patch", "Abgenommene Änderung in eine neue Patchdatei schreiben", "key", "ziel")
    cmd("export", "Übergebenen Stand mit Historie in einen neuen Ordner sichern", "key", "ziel")
    cmd("import", "Eigene Übergabe gegen lokale Projektbasis einlesen", "quelle", "projekt")
    return p


def show_role(task):
    print(budget.describe(task) or " · ".join((task["role"], task["kind"], task["resolved"] or "Modell fehlt")))
    if task.get("fachrolle"):
        print("Fachrolle", task["fachrolle"])
    print("Skills   ", ", ".join(task["skills"]))


def display(a, result):
    if a.json or a.action in ("zeige", "adr"):
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif a.action == "recherche":
        import prior_art

        print(prior_art.report(result, a.projekt))
    elif getattr(a, "startinfo", False):
        print(result["start"])
    elif a.action == "zugang":
        name = "Projekt " + result["projekt"] if result["projekt"] else "Meta"
        def limit(key):
            return result[key] if result[key] is not None else "offen"
        print(name, "·", result["modus"], "·", "Budgetname", result["budgetname"] or result["projekt"] or "Meta")
        print("API-Profil", result["profil"], "· Anbieterguthaben", result["anbieter_guthaben"])
        print("API-Anfragen", result["monat"], "UTC · Grenze", limit("anfragen"), "· Rest", limit("rest"))
        print("Ausgabetokens je API-Anfrage ·", limit("ausgabe"))
        for role in sorted(set(result["rollen"]) | set(result["verbraucht"])):
            left = result["rollen_rest"].get(role, result["rest"])
            print(role, "· verwendet", result["verbraucht"].get(role, 0), "· Rest", left if left is not None else "offen")
    elif a.action == "demo":
        print("  Patch       ", result["patch"])
        print("  Kartei      ", result["kartei"])
    elif a.action == "brief":
        show_role(result)
        print(result["prompt"])
    elif a.action == "rollen":
        for role, r in result["rollen"].items():
            model = r["modell"] or "Modell fehlt"
            print(f"{role:14} {r['cli']:10} {model:16} {r.get('denkstufe', 'standard'):9} {', '.join(result['immer'] + r['skills'])}")
        print("OpenCode      ", result["modelle"])
        print("Ersatzmodelle ", result["ersatz"])
        print("Denkstufen    ", result.get("ersatz_denkstufe", {}))
    elif a.action in ("statistik", "leitstand", "projekte", "vorschlaege"):
        import knowledge

        for item in result:
            print(knowledge.describe(item) if "vorlage" in item else " · ".join(f"{k}={v}" for k, v in item.items()))
        if not result:
            print("Keine Einträge.")
    elif isinstance(result, list):
        if not result:
            print("Keine Einträge.")
        for item in result:
            print("  ".join(str(item[k]) for k in item if k != "pending"))
            if item.get("pending"):
                print("  ↳", item["pending"]["key"], question_text(item["pending"]))
    elif "events" in result:
        print(result["id"], "·", result["status"], "·", result["title"])
        if result["clone"]:
            print("Klon    ", result["clone"])
        if result["pending"]:
            print("Frage   ", result["pending"]["key"], question_text(result["pending"]))
        if result["tested"]:
            print("Commit  ", result["tested"]["head"])
        if result["session"]:
            show_role(result["session"])
            print("Pane    ", result["session"]["pane"])
    else:
        for key, value in result.items():
            print(f"{key:14} {value}")
