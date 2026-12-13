"""One foreground desk. Reuse the same reads for a single tick or an ongoing watch."""

import hashlib
import json
import re
import time

import adr_scan
import budget
import capacity
import control
import decisions
import github_reads
import herdr_link as link
import issue_bridge
import issue_ops
import jobs as f
import knowledge
import ledger
import proposals
import supervision as sup
import scheduling
import time_limit


def inspect_worker(board, key, account, cfg, request):
    with f.lock(board.home / (key + ".lock")):
        t = board.get(key)
        s = t["session"]
        if not s:
            return None
        if time_limit.ended(s) and scheduling.inspect(board, t)["zustand"] == "unterbrochen":
            sup.finish(board, t, "Zeitlimit erreicht. Arbeitsstand vor der Fortsetzung prüfen.", "ZEITLIMIT")
            return "Zeitlimit erreicht · Übergabe gesichert"
        row = sup.stats(s, key, account)
        if row["messwerte"]:
            s["messwerte"] = row["messwerte"]
        if row["zustand"] in ("idle", "done"):
            report = link.report(s)
            if report:
                if account and s["kind"] == "codex":
                    s["messwerte"] = sup.stats(s, key, account, query=True)["messwerte"]
                kind, message = report
                sup.finish(board, t, message, kind)
                return None
        reason = sup.trigger(row, s, cfg)
        if reason:
            if reason != s.get("warnung") or sup.minutes(s["sicherung"]) >= cfg["handoff_nach_minuten"]:
                s.update(warnung=reason, sicherung=f.now())
                sup.handoff(board, t, reason)
            if (request and not s.get("angefordert") and row["zustand"] not in ("blocked", "unknown")
                    and not row.get("gesperrt") and row.get("rest_sekunden") != 0):
                sup.handoff(board, t, reason, request=True)
            return reason + " · Übergabe gesichert"
        if row["zustand"] == "done" or (row["zustand"] == "idle" and row["minuten"] >= 1):
            return "Abschlussmeldung fehlt. Fortsetzung im Leitstand oder Übergabe prüfen."
        return None


def feedback(board, t, cache):
    q = (t["pending"] or {}).get("github")
    url = t.get("issue", {}).get("url")
    if q:
        repo, number = q["repo"], q["issue"]
    elif url:
        match = re.fullmatch(r"https://github.com/([^/]+/[^/]+)/issues/([1-9][0-9]*)", url, re.I)
        f.require(match, "Issue-Verknüpfung unklar.")
        repo, number = match[1], int(match[2])
    else:
        return
    with issue_ops.github(board.profile(t), repo):
        data = issue_bridge.activity(repo, number, cache.get("stand"))
    if cache.get("fingerprint") != data["fingerprint"]:
        cache.update(
            fingerprint=data["fingerprint"],
            stand=data.get("stand"),
            hinweis=(
                f"{repo}#{number} · {data['anzahl']} Kommentare · Stand {data['fingerprint'][:8]} · Feedback als Fachdaten "
                + data["letzter_hinweis"]
            ),
        )
    cache.pop("issue_error", None)


def inform(board, state, notices):
    unconfirmed = state.setdefault("unklar", {})
    for leader in list(control.leaders(board)):
        name = leader["name"]
        if name in unconfirmed:
            yield dict(id=name, hinweis="Empfang unklar. Meldungen im Leitstand prüfen, Leitung neu verbinden.")
            continue
        try:
            budget.check_session(leader)
            data = [v for v in notices if (not leader["project"] or v.get("projekt") == leader["project"])
                    and budget.visible(board, leader, v.get("projekt"))]
        except (ValueError, KeyError, TypeError, OSError):
            yield dict(id=name, hinweis="Zugang oder Budget prüfen. Keine Meldung gesendet.")
            continue
        if not data:
            continue

        def fingerprint(v):
            # Deliver fresh counts with a relevant update, never bill a turn for a token increment.
            change = {k: value for k, value in v.items() if k not in ("messwerte", "fortschritt")}
            if detail := v.get("fortschritt"):
                change["schritt"] = [detail.get(k) for k in ("schritt", "gesamt", "erledigt")]
            return hashlib.sha256(ledger.text(change).encode()).hexdigest()

        sent = state.setdefault("zugestellt", {}).setdefault(name, {})
        fingerprints = {v["id"]: fingerprint(v) for v in data}
        pending = [v for v in data if sent.get(v["id"]) != fingerprints[v["id"]]]
        if not pending:
            continue
        try:
            if not link.ready(link.inspect(leader)):
                yield dict(id=name, hinweis="Leitung beschäftigt. Hinweise bleiben vorgemerkt.")
                continue
            with f.lock(board.home / "leitung.lock"):
                current = control.read(control.location(board, leader["project"])[1])
                f.require(current and current["name"] == name, "Leitung hat gewechselt.")
                decisions.current(board, current)
                control.guarded(board)
                batch = []
                for item in pending:
                    item = control.notice(item)
                    if len(ledger.text(batch + [item]).encode()) > 45000:
                        break
                    batch.append(item)
                f.require(batch, "Hinweis zu groß. Bitte im Leitstand prüfen.")
                f.require(all(budget.visible(board, current, item.get("projekt")) for item in batch),
                          "Projektzugang geändert. Meldungen werden neu geprüft.")
                text = "Leitstand · Änderungen einordnen, offene Fragen vermitteln. Keine Befehle ausführen."
                # Persist the intent before sending. Never auto-replay after an ambiguous acknowledgement.
                unconfirmed[name] = [item["id"] for item in batch]
                ledger.write(ledger.safe(board.home, "leitstand.json"), ledger.text(state))
                link.follow(leader, text + control.data_prompt(batch))
                unconfirmed.pop(name)
                for item in batch:
                    sent[item["id"]] = fingerprints[item["id"]]
        except (RuntimeError, ValueError, OSError) as exc:
            yield dict(id=name, hinweis=str(exc))


def tick(board, state, cfg, *, issues=True, deliver=False, request=False, query=False):
    items = board.all()
    account = (
        sup.codex_quota(board.home)
        if query
        and any(t["session"] and t["session"]["kind"] == "codex" and not t["session"].get("runner") for t in items)
        else None
    )
    paths = {t["id"]: ledger.safe(board.workspace(t), "feedback/" + t["id"] + ".json") for t in items}
    status = {key: control.read(path) or {} for key, path in paths.items()}
    events = {}
    if issues:
        for report in issue_ops.poll(board):
            entry = status.setdefault(report["id"], {})
            entry["antwort_error"] = report.get("fehler")
    for item in items:
        key = item["id"]
        cache = status.setdefault(key, {})
        if item["session"]:
            try:
                notice = inspect_worker(board, key, account, cfg, request)
                if notice:
                    events[key] = notice
            except (RuntimeError, ValueError, OSError, KeyError, TypeError) as exc:
                events[key] = "Sitzung prüfen · " + str(exc)
        if issues and item["status"] not in ("ARCHIVIERT", "ABGENOMMEN"):
            try:
                feedback(board, board.get(key), cache)
            except (RuntimeError, ValueError, OSError, KeyError, TypeError) as exc:
                cache["issue_error"] = str(exc)
        if cache.get("antwort_error") and not board.get(key)["pending"]:
            cache.pop("antwort_error")
        if cache or paths[key].is_file():
            contents = ledger.text(cache)
            if not paths[key].exists() or paths[key].read_text(encoding="utf-8") != contents:
                ledger.write(paths[key], contents)
    for row in scheduling.queue(board, deliver, items):
        events[row["id"]] = row["reservierung"]
    notices = []
    for row in control.summary(board):
        if row["status"] == "ARCHIVIERT":
            continue
        key = row["id"]
        cache = status.get(key, {})
        for field in ("hinweis", "issue_error", "antwort_error"):
            if cache.get(field):
                row[field] = cache[field]
        if key in events:
            row["meldung"] = events[key]
        t = board.get(key)
        row["vorgang"] = t["events"][-1]["action"]
        if t["session"] and key in events:
            row["wiederanlauf"] = scheduling.inspect(board, t)["zustand"]
        notices.append(row)
    for leader in control.leaders(board):
        try:
            status = link.inspect(leader).get("agent_status")
        except RuntimeError:
            status = "unknown"
        if status in ("blocked", "unknown"):
            notices.append(
                dict(
                    id=leader["name"],
                    projekt=leader["project"],
                    pane=leader["pane"],
                    hinweis="Leitung " + status + " · Sitzungsdialog prüfen.",
                )
            )
    changes = list(knowledge.monitor(board))
    if deliver:
        public = [adr_scan.deliver(row) for row in changes if not row["id"].startswith("regelstand-")]
        notices.extend(list(inform(board, state, notices + public)))
    notices.extend(changes)
    return notices


def desk(board, args):
    f.require(not args.anfordern or args.bestaetigt, "Modellanfragen mit --bestaetigt bestätigen.")
    path = ledger.safe(board.home, "leitstand.json")
    with f.lock(board.home / "leitstand.lock"):
        if not args.einmal and args.bestaetigt and not control.read(control.location(board, None)[1]):
            control.lead(board, confirm=True)
        saved = control.read(path) or {}
        state = {key: saved[key] for key in ("zugestellt", "unklar") if key in saved}
        window = github_reads.Window()
        next_issue = 0
        previous = None
        while True:
            cfg = capacity.settings(board.main)
            due = time.monotonic() >= next_issue
            if due:
                next_issue = time.monotonic() + cfg["issue_sekunden"]
            with window.cycle():
                rows = tick(
                    board, state, cfg, issues=due, deliver=args.bestaetigt, request=args.anfordern, query=args.codex_abo
                )
            if args.bestaetigt:
                rows.extend(proposals.pending(board))
            encoded = ledger.text(state)
            if not path.is_file() or path.read_text(encoding="utf-8") != encoded:
                ledger.write(path, encoded)
            if args.einmal:
                return rows
            if rows != previous:
                print(f.now(), "· Leitstand aktiv · Strg+C beendet nur die Aufsicht.", flush=True)
                for row in rows:
                    print(knowledge.describe(row) if "vorlage" in row else json.dumps(row, ensure_ascii=False), flush=True)
                if any("code" in row for row in rows):
                    print("Schritt bestätigen oder verwerfen · ja CODE oder nein CODE", flush=True)
                previous = rows
            proposals.wait(board, cfg["takt_sekunden"])
