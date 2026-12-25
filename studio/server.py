"""The small web server behind the window. It listens on this computer only and answers only to requests that know the secret of this start."""

import base64
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import actions, config, mdl, scene, warning_signs
from . import content as content_module
from .fields import StudioError
from .project import Project

LARGEST = 5_000_000  # bytes in one request
UI = Path(__file__).resolve().parent / "ui"
KINDS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}

# The page has one script inside itself, the list of module names. Only this one is allowed to run.
IMPORT_MAP_HASH = base64.b64encode(hashlib.sha256(re.search(rb'<script type="importmap">(.*?)</script>', (UI / "index.html").read_bytes(), re.S)[1]).digest()).decode()


def _content(project):
    p = Project(project) if project else None
    return content_module.Content(p and p.source, p.data["game"] if p else "")


def _mesh(q):
    c = _content(q["project"])
    m, groups = c.mesh(q["model"], q["pose"], json.loads(q["bodygroups"]))
    return {"groups": [{"material": number, "points": mdl.pack(points), "normals": mdl.pack(normals), "places": mdl.pack(places), "index": mdl.pack(index)}
                       for number, (points, normals, places, index) in groups.items()], "materials": c.model_materials(m, int(q["skin"]))}


def _scene(q):
    p = Project(q["project"])
    return scene.build(_content(q["project"]), p.item(q["item"]), q["view"])


def _revision(q):
    d = Project(q["project"]).data
    return {"revision": d["revision"], "last_change": d.get("last_change")}


def _open_folder(q):
    folder = Path(q["folder"]).resolve()
    if config.projects_folder().resolve() not in folder.parents or not folder.is_dir():
        raise StudioError("only folders of your projects can be opened")
    if sys.platform == "win32":
        os.startfile(f"{folder}\\")  # without the \ at the end, Windows would start a free_gun.bat that lies next to the folder free_gun
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(folder)])
    return {}


def agent_command():
    """How an AI program starts studio_mcp.py on this computer: (python, file)."""
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe":
        python = python.with_name("python.exe")
    return str(python), str(config.PROGRAM / "studio_mcp.py")


def _agent_settings():
    python, script = agent_command()
    return json.dumps({"mcpServers": {"gmod-studio-plus": {"command": python, "args": [script]}}}, indent=2)


def write_agent_file():
    """Claude finds the tools by this file when somebody opens the program's folder in it."""
    file, text = config.PROGRAM / ".mcp.json", _agent_settings() + "\n"
    if not file.is_file() or file.read_text(encoding="utf-8") != text:
        file.write_text(text, encoding="utf-8")


def _agent_setup(q):
    python, script = agent_command()
    return {"folder": str(config.PROGRAM), "json": _agent_settings(), "command": f'claude mcp add --scope user gmod-studio-plus "{python}" "{script}"'}


def _let_ai_explain(q):
    """Only for the button in the window, so that an agent cannot press it itself."""
    warning_signs.hand_over(q["folder"])
    return {}


DATA = {"let_ai_explain": _let_ai_explain, "mesh": _mesh, "scene": _scene, "revision": _revision, "open_folder": _open_folder, "agent_setup": _agent_setup,
        "material": lambda q: _content(q["project"]).material(q["name"])}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "GModStudioPlus"

    def do_GET(self):
        self._answer(self._get)

    def do_POST(self):
        self._answer(self._post)

    def _answer(self, function):
        try:
            self.body = self._read()
            if self.headers.get("Host", "") not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"):
                return self._send(403, "text/plain", b"wrong address")  # a web page that pretends to be this computer
            return function()
        except StudioError as e:
            self._json({"error": str(e)}, 400)
        except mdl.ModelError as e:
            self._json({"error": str(e)}, 400)
        except (KeyError, json.JSONDecodeError) as e:
            self._json({"error": f"incomplete request: {e}"}, 400)
        except ConnectionError:
            pass
        except Exception as e:  # the window must show that something is wrong instead of hanging
            self.log_error("%r", e)
            self._json({"error": f"unexpected problem: {type(e).__name__}: {e}"}, 500)

    def _read(self):
        """What was sent, or None if it is too much. This comes before every answer, because an answer can get lost for somebody who is still sending."""
        length = self.headers.get("Content-Length", "")
        left = int(length) if length.isdecimal() else 0
        if left <= LARGEST:
            return self.rfile.read(left)
        while left > 0 and (piece := self.rfile.read(min(left, LARGEST))):
            left -= len(piece)
        return None

    def _allowed(self):
        ok = secrets.compare_digest(self.headers.get("X-Studio-Secret", ""), self.server.secret)
        self.server.asked = self.server.asked or ok
        return ok

    def _get(self):
        url = urlsplit(self.path)
        if url.path.startswith("/api/"):
            if not self._allowed():
                return self._send(403, "text/plain", b"no access")
            q = {k: v[0] for k, v in parse_qs(url.query, keep_blank_values=True).items()}
            name = url.path[5:]
            if name == "texture":
                data = _content(q["project"]).texture_png(q["path"])
                return self._send(200, "image/png", data) if data else self._json({"error": "no such texture"}, 404)
            if name in DATA:
                return self._json(DATA[name](q))
            return self._json({"error": "unknown request"}, 404)
        file = (UI / (url.path.lstrip("/") or "index.html")).resolve()
        if UI not in file.parents or file.suffix not in KINDS or not file.is_file():
            return self._send(404, "text/plain", b"not found")
        self._send(200, KINDS[file.suffix], file.read_bytes())

    def _post(self):
        if not self._allowed() or self.path not in ("/api/call", "/api/stop"):
            return self._send(403, "text/plain", b"no access")
        if self.path == "/api/stop":
            self._json({"result": True})
            return self.server.stop.set()
        if self.body is None:
            return self._json({"error": "this request is too large"}, 413)
        request = json.loads(self.body)
        self.server.busy.add(self)
        try:
            result = actions.run(request["action"], request.get("arguments", {}), "you")
        finally:
            self.server.busy.discard(self)
        if isinstance(result, bytes):
            return self._send(200, "image/png", result)
        self._json({"result": result})

    def _json(self, data, status=200):
        self._send(status, "application/json", json.dumps(data, allow_nan=False).encode("ascii"))

    def _send(self, status, kind, data):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", f"default-src 'none'; script-src 'self' 'unsafe-eval' 'sha256-{IMPORT_MAP_HASH}'; style-src 'self' 'unsafe-inline'; "
                         "img-src 'self' blob: data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)
        if status >= 400:
            self.close_connection = True

    def log_message(self, text, *values):
        if self.server.loud:
            super().log_message(text, *values)

    def log_error(self, text, *values):
        if sys.stderr:
            print("problem:", text % values, file=sys.stderr)


def finish(server, seconds=600):
    """Before the program ends: wait for what it is still doing, so that for example half of an imported add-on does not stay behind."""
    end = time.monotonic() + seconds
    while server.busy and time.monotonic() < end:
        time.sleep(0.05)


def start(port=0, loud=False):
    """Start in the background. Returns (server, address to open). server.stop is set when the page asks to end the program, server.asked when it asks for anything."""
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads, server.busy = True, set()
    server.secret, server.loud, server.stop, server.asked = secrets.token_urlsafe(24), loud, threading.Event(), False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/#{server.secret}"
