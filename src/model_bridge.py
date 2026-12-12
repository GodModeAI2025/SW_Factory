"""One session, one model, one POST endpoint. No proxy environment or browser redirects."""

import http.client
import json
import os
import re
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import budget
import meter
import protocol_lines
from jobs import require
from skill_library import EFFORTS

LIMIT = 16 * 1024 * 1024


def route(kind, model, ticket=None):
    require(
        kind in ("codex", "opencode") and model,
        "Ein Modell festlegen. Für Codex ./hf modelle --codex mit den OpenCode-IDs verwenden.",
    )
    provider, name = ("openai", model) if kind == "codex" else (model.partition("/")[0], model.partition("/")[2])
    profile = ticket["profil"] if ticket else "STANDARD"
    effort = ticket["effort"] if ticket else "standard"
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:+@-]{0,150}", name), "Unzulässige Modell-ID.")
    if provider in ("local", "lokal", "ollama"):
        require(not ticket or profile is None and effort in EFFORTS and effort != "max", "Abweichender lokaler Zugang.")
        port = os.environ.get("HF_LOKAL_PORT", "")
        require(
            re.fullmatch(r"[1-9][0-9]{3,4}", port) and 1024 <= int(port) <= 65535,
            "Freigegebenen Modellport HF_LOKAL_PORT an 127.0.0.1 setzen.",
        )
        return dict(
            kind=kind, provider=provider, host="127.0.0.1", port=int(port), path="/v1/chat/completions",
            model=name, ticket=ticket,
        )
    require(provider in ("openai", "anthropic"), "Kein freigegebener Modellweg für diesen Anbieter.")
    require(profile and re.fullmatch(budget.PROFILE, profile), "API-Profil fehlt.")
    require(effort in EFFORTS and not (provider == "openai" and effort == "max"),
            "Denkstufe für diesen Zugang nicht verfügbar.")
    key = "HF_" + ("" if profile == "STANDARD" else profile + "_") + provider.upper() + "_API_KEY"
    value = os.environ.get(key, "")
    require(
        re.fullmatch(r"[!-~]{1,2048}", value)
        and not value.startswith(("sk-ant-oat", "sk-ant-sid", "sk-ant-admin"))
        and value != os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"),
        f"Modellzugang fehlt. {key} im Herdr-Startprofil freigeben. API-Kosten möglich.",
    )
    path = "/v1/messages" if provider == "anthropic" else "/v1/responses"
    return dict(kind=kind, provider=provider, host="api." + provider + ".com", port=443, path=path, model=name,
                key=key, ticket=ticket)


def client(dest, env, home, port, channel, cwd):
    base = f"http://127.0.0.1:{port}/{channel}/v1"
    effort = (dest.get("ticket") or {}).get("effort", "standard")
    if dest["kind"] == "codex":
        folder = home / ".codex"
        folder.mkdir(exist_ok=True, mode=0o700)
        env.update(CODEX_HOME=str(folder), HF_MODEL_TICKET="session")
        with (folder / "config.toml").open("x", encoding="utf-8") as file:
            if effort != "standard":
                file.write(f'model_reasoning_effort = "{effort}"\n')
            file.write(f'''model_provider = "hf"
cli_auth_credentials_store = "file"
check_for_update_on_startup = false
web_search = "disabled"
[analytics]
enabled = false
[model_providers.hf]
name = "Herdr Factory"
base_url = "{base}"
env_key = "HF_MODEL_TICKET"
wire_api = "responses"
supports_websockets = false
[projects.{json.dumps(str(cwd), ensure_ascii=False)}]
trust_level = "untrusted"
''')
        return
    provider, model = dest["provider"], dest["model"]
    cfg = dict(options=dict(baseURL=base, apiKey="session"), models={model: {"name": model}})
    if effort != "standard" and "key" in dest:
        option = "effort" if provider == "anthropic" else "reasoningEffort"
        cfg["models"][model]["options"] = {option: effort}
    if "key" not in dest:
        cfg.update(npm="@ai-sdk/openai-compatible", name="Lokales Modell")
    env["OPENCODE_CONFIG_CONTENT"] = json.dumps(
        dict(
            provider={provider: cfg},
            enabled_providers=[provider],
            model=provider + "/" + model,
            small_model=provider + "/" + model,
            autoupdate=False,
            share="disabled",
            permission=dict(external_directory="deny", webfetch="deny", websearch="deny", task="deny"),
        )
    )


def _unique(items):
    result = dict(items)
    require(len(items) == len(result), "Doppelter Schlüssel.")
    return result


def _tools(items):
    require(isinstance(items, list), "Unklare Werkzeuge.")
    for tool in items:
        require(
            isinstance(tool, dict)
            and tool.get("type", "function")
            in ("function", "custom", "local_shell", "namespace", "tool_search", "client"),
            "Kein Serverwerkzeug erlaubt.",
        )
        if "tools" in tool:
            _tools(tool["tools"])


def _local_data(item):
    if isinstance(item, dict):
        require(
            not item.keys()
            & {"file_id", "file_url", "container_id", "vector_store_ids", "server_url", "connector_id", "prompt_id"},
            "Externer Verweis.",
        )
        for k, v in item.items():
            if k in ("url", "image_url") and isinstance(v, str):
                require(v.startswith("data:"), "Externer Inhalt.")
            if k == "type":
                require(
                    v not in ("url", "file", "mcp_call", "mcp_list_tools", "item_reference", "web_search_call"),
                    "Externer Inhalt.",
                )
            _local_data(v)
    if isinstance(item, list):
        for v in item:
            _local_data(v)


def check_body(dest, raw):
    require(0 < len(raw) <= LIMIT, "Anfragegröße.")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    require(isinstance(data, dict) and data.get("model") == dest["model"], "Falsches Modell.")
    require(
        not data.keys()
        & {
            "conversation",
            "previous_response_id",
            "mcp_servers",
            "prompt",
            "web_search_options",
            "container",
            "plugins",
            "connectors",
            "skills",
        },
        "Externe Funktion.",
    )
    require(data.get("store", False) is False and data.get("background", False) is False, "Keine Speicherung.")
    if dest["provider"] == "openai":
        data["store"] = False
    ticket = dest.get("ticket")
    if ticket and "key" not in dest and ticket["effort"] != "standard":
        data["reasoning_effort"] = ticket["effort"]
    if ticket and "key" in dest:
        anthropic = dest["provider"] == "anthropic"
        if ticket["effort"] != "standard":
            settings = data.setdefault("output_config" if anthropic else "reasoning", {})
            require(isinstance(settings, dict), "Ungültige Modelloptionen.")
            settings["effort"] = ticket["effort"]
        if cap := ticket["output"]:
            key = "max_tokens" if anthropic else "max_output_tokens"
            requested = data.get(key, cap)
            require(type(requested) is int and requested > 0, "Ungültiges Ausgabelimit.")
            data[key] = min(requested, cap)
    _tools(data.get("tools", []))
    _local_data(data.get("input", []))
    _local_data(data.get("messages", []))
    return json.dumps(data, allow_nan=False).encode()


def upstream(dest, body):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Accept-Encoding": "identity",
    }
    if "key" in dest:
        secret = os.environ[dest["key"]]
        if dest["provider"] == "anthropic":
            headers.update({"x-api-key": secret, "anthropic-version": "2023-06-01"})
        else:
            headers["Authorization"] = "Bearer " + secret
        conn = http.client.HTTPSConnection(dest["host"], dest["port"], timeout=240)
    else:
        conn = http.client.HTTPConnection("127.0.0.1", dest["port"], timeout=240)
    try:
        conn.request("POST", dest["path"], body, headers)
        return conn, conn.getresponse()
    except Exception:
        conn.close()
        raise


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, *args, **kwargs):
        self.close_connection = True
        self.send_response_only(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        dest = self.server.dest
        self.connection.settimeout(30)
        try:
            require(
                self.path == "/" + self.server.channel + dest["path"]
                and self.headers.get_all("Host") == ["127.0.0.1:" + str(self.server.server_port)]
                and not self.headers.get_all("Origin")
                and not self.headers.get_all("Transfer-Encoding")
                and not self.headers.get_all("Content-Encoding")
                and len(self.headers.get_all("Content-Length", [])) == 1
                and self.headers.get_content_type() == "application/json",
                "Nicht erlaubt.",
            )
            size = int(self.headers["Content-Length"])
            require(0 < size <= LIMIT, "Ungültige Größe.")
            raw = self.rfile.read(size)
            require(len(raw) == size, "Unvollständige Anfrage.")
            body = check_body(dest, raw)
        except (ValueError, TypeError, OverflowError, RecursionError, KeyError, OSError):
            return self.send_error(403)
        conn = None
        resp = None
        capture = protocol_lines.Capture(*self.server.protocol) if self.server.protocol else None
        measure = meter.Part(self.server.counter, capture)
        started = False
        if self.server.counter and self.server.counter.blocked.is_set():
            return self.send_error(402)
        if dest.get("ticket"):
            try:
                budget.check(dest["ticket"], reserve=True)
            except (OSError, ValueError, TypeError, KeyError, RecursionError):
                return self.send_error(402)
        try:
            conn, resp = upstream(dest, body)
            if resp.status != 200:
                if self.server.counter and meter.billing_stop(dest["provider"], resp):
                    self.server.counter.blocked.set()
                return self.send_error(resp.status if 400 <= resp.status < 600 else 502)
            mime = resp.headers.get_content_type()
            if mime not in ("text/event-stream", "application/json"):
                return self.send_error(502)
            self.send_response_only(200)
            self.send_header("Content-Type", mime)
            self.send_header("Connection", "close")
            self.end_headers()
            started = True
            while part := resp.read1(65536):
                measure.feed(part)
                self.wfile.write(part)
        except (OSError, ValueError, KeyError, http.client.HTTPException):
            if not started:
                self.send_error(502)
        finally:
            self.close_connection = True
            if conn:
                conn.close()
            if resp is not None:
                measure.end(resp.status, getattr(resp, "headers", {}))


class Server(ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self, dest, folder=None, report_channel=None):
        self.protocol = (folder, report_channel) if folder and report_channel else None
        self.counter = meter.Counter(folder) if folder else None
        self.dest = dest
        self.channel = secrets.token_hex(24)
        super().__init__(("127.0.0.1", 0), Handler)

    def handle_error(self, *_):
        # Never put request fragments or secrets into a pane.
        pass
