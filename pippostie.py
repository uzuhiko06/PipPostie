"""PipPostie local drafting helper. Python 3.10+. No third-party packages."""
import json
from collections import deque
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from time import monotonic

ORIGIN = "https://pippostie-reply-studio.classyscone512.chatgpt.site"
HOST = "127.0.0.1"
PORT = 17843
TOPICS = {
    "Late delivery", "Damaged item", "Double charge", "Missing delivery",
    "Wrong item", "Billing", "Pending refund", "Return or exchange",
    "Cancellation", "Account access", "Service", "Safety", "Other concern",
    "Refund request",
}
FLAGS = {"photo", "ref", "refund", "angry"}
starts = deque()
gate = Lock()


def valid(data):
    return (
        type(data) is dict
        and set(data) == FLAGS | {"topics", "tone", "language"}
        and all(type(data[k]) is bool for k in FLAGS)
        and type(data["topics"]) is list
        and 1 <= len(data["topics"]) <= len(TOPICS)
        and all(type(t) is str and t in TOPICS for t in data["topics"])
        and data["language"] in ("English", "Hindi", "Telugu")
        and data["tone"] in ("Professional", "Empathetic", "Concise")
    )


def instructions(data):
    if not valid(data):
        raise ValueError("Expected predefined fields only")
    return (
        "Write just one short opening sentence in " + data["language"] +
        " for a customer support reply. Tone: " + data["tone"] +
        ". Apologize for these reported problems: " + ", ".join(data["topics"]) +
        ". Output ONLY the apology. Do not add greetings, names, solutions, causes,"
        " offers, responsibility claims, actions or promises. Maximum 35 words."
        + (" Acknowledge their frustration." if data["angry"] else "")
    )


def installed():
    conn = HTTPConnection(HOST, 11434, timeout=4)
    try:
        conn.request("GET", "/api/tags")
        models = json.loads(conn.getresponse().read(1048576))["models"]
        return any(m.get("name") == "qwen2.5:1.5b" for m in models)
    finally:
        conn.close()


def infer(data):
    request = {"model": "qwen2.5:1.5b", "stream": False,
               "messages": [{"role": "user", "content": instructions(data)}],
               "options": {"temperature": 0.35, "num_predict": 120, "num_ctx": 2048}}
    conn = HTTPConnection(HOST, 11434, timeout=40)
    try:
        conn.request("POST", "/api/chat", json.dumps(request),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Ollama unavailable")
        text = json.loads(response.read(65536))["message"]["content"].strip()
        if not 25 <= len(text) <= 3500:
            raise ValueError("Invalid draft length")
        return text
    finally:
        conn.close()


def draft(data):
    if not valid(data):
        return 400, {}
    if not gate.acquire(blocking=False):
        return 429, {}
    try:
        now = monotonic()
        while starts and starts[0] <= now - 60:
            starts.popleft()
        if len(starts) >= 6:
            return 429, {}
        starts.append(now)
        return 200, {"reply": infer(data)}
    except Exception:
        return 503, {}
    finally:
        gate.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def allowed(self):
        return (self.headers.get("Origin") == ORIGIN
                and self.headers.get("Host") == f"{HOST}:{PORT}"
                and self.path in ("/draft", "/model"))

    def respond(self, status, payload):
        self.send_response(status)
        if self.allowed():
            self.send_header("Access-Control-Allow-Origin", ORIGIN)
            self.send_header("Access-Control-Allow-Methods", "GET, POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode())

    def do_OPTIONS(self):
        self.respond(200 if self.allowed() else 403, {})

    def do_GET(self):
        if not self.allowed() or self.path != "/model":
            return self.respond(403, {})
        try:
            self.respond(200, {"ready": installed()})
        except Exception:
            self.respond(503, {})

    def do_POST(self):
        if self.path != "/draft" or not self.allowed() or self.headers.get("Content-Type") != "application/json":
            return self.respond(403, {})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2048:
                return self.respond(400, {})
            self.connection.settimeout(5)
            data = json.loads(self.rfile.read(length))
        except (ValueError, OSError):
            return self.respond(400, {})
        self.respond(*draft(data))


if __name__ == "__main__":
    print("PipPostie local helper running for " + ORIGIN + ". Press Ctrl+C to stop.")
    with ThreadingHTTPServer((HOST, PORT), Handler) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
