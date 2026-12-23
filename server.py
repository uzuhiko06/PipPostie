"""Local PipPostie server. Run from the extracted distribution."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import threading
import time
import webbrowser
from collections import deque
from contextlib import closing
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import pippostie

BASE = Path(__file__).resolve().parent
DATA = Path(os.getenv("PIPPOSTIE_HOME", str(Path.home()/".pippostie")))
ORIGIN = os.getenv("PIPPOSTIE_ORIGIN","http://127.0.0.1:17844").rstrip("/")
SECURE = ORIGIN.startswith("https://")
if not SECURE and ORIGIN != "http://127.0.0.1:17844":
    raise ValueError("Remote origins require HTTPS.")
FILES = {"index.html":"text/html; charset=utf-8","app.js":"text/javascript","globals.css":"text/css",
         "icon192.png":"image/png","icon512.png":"image/png","pip.webp":"image/webp",
         "box.webp":"image/webp","favicon.svg":"image/svg+xml","geist.woff2":"font/woff2",
         "manifest.webmanifest":"application/manifest+json"}
lock = threading.Lock()
attempts = deque()
def millis():
    return int(time.time()*1000)

def database():
    db=sqlite3.connect(DATA/"workspace.sqlite3",timeout=8)
    db.row_factory=sqlite3.Row
    return db

def initialize():
    DATA.mkdir(mode=0o700,parents=True,exist_ok=True)
    with closing(database()) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id TEXT PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE, salt BLOB, verifier BLOB,
            profile TEXT, updated INTEGER DEFAULT 0, trial INTEGER DEFAULT 0, paid INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS sessions(
            sid TEXT PRIMARY KEY, uid TEXT NOT NULL, expires INTEGER NOT NULL);
        """)

def derive(password,salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=2**17,r=8,p=1,dklen=32,maxmem=256*1024*1024)

def validate(p):
    return (type(p) is dict and set(p)<=set("shop language tone rules interest ai phrases minutes".split())
            and type(p.get("shop")) is str and len(p["shop"])<=60
            and type(p.get("rules")) is str and len(p["rules"])<=1000
            and p.get("tone") in ("Empathetic","Professional","Concise")
            and p.get("language") in ("English","Hindi","Telugu")
            and type(p.get("interest")) is bool and type(p.get("ai")) is bool
            and type(p.get("minutes",60)) is int and 5<=p.get("minutes",60)<=1440
            and type(p.get("phrases",{})) is dict and all(
                k in pippostie.TOPICS and type(v) is str and len(v)<=180
                for k,v in p.get("phrases",{}).items()))

class App(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def respond(self,code,data,kind="application/json",cookie=None):
        payload=data if type(data) is bytes else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(payload)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'")
        if cookie is not None:
            self.send_header("Set-Cookie",f"pip_sid={cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age={28800 if cookie else 0}"+("; Secure" if SECURE else ""))
        self.end_headers()
        self.wfile.write(payload)

    def authenticate(self,db,p,create):
        name,pw=p.get("name"),p.get("password")
        if type(name) is not str or not re.fullmatch("[A-Za-z0-9._-]{3,32}",name) or type(pw) is not str or not 12<=len(pw)<=128:
            return self.respond(400,{"error":"Use a 3–32 character username and a password of 12–128 characters."})
        with lock:
            now=millis()
            while attempts and attempts[0]<now-60000:
                attempts.popleft()
            if len(attempts)>=12:
                return self.respond(429,{"error":"Pause for a minute before trying again."})
            attempts.append(now)
            row=db.execute("SELECT * FROM users WHERE name=?",(name,)).fetchone()
            salt=secrets.token_bytes(16) if create or not row else row["salt"]
            value=derive(pw,salt)
            uid=secrets.token_hex(16)
            if create:
                if row:
                    return self.respond(409,{"error":"Choose another username."})
                db.execute("INSERT INTO users(id,name,salt,verifier) VALUES(?,?,?,?)",(uid,name,salt,value))
            elif not row or not hmac.compare_digest(value,row["verifier"]):
                return self.respond(401,{"error":"Check your username and password."})
            else:
                uid,name=row["id"],row["name"]
            token=secrets.token_urlsafe(32)
            db.execute("DELETE FROM sessions WHERE expires<?",(now,))
            db.execute("INSERT INTO sessions VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),uid,now+28800000))
            db.commit()
        self.respond(200,{"id":uid,"name":name},cookie=token)

    def route(self):
        self.connection.settimeout(8)
        if self.headers.get("Host")!=urlsplit(ORIGIN).netloc:
            return self.respond(403,{})
        post=self.command=="POST"
        path=urlsplit(self.path).path
        if not post and (path=="/" or path[1:] in FILES):
            filename="index.html" if path=="/" else path[1:]
            return self.respond(200,(BASE/"ui"/filename).read_bytes(),FILES[filename])
        p={}
        if post:
            if self.headers.get("Origin")!=ORIGIN or self.headers.get_content_type()!="application/json":
                return self.respond(403,{})
            size=int(self.headers.get("Content-Length",0))
            if not 0<size<=20000:
                return self.respond(400,{})
            p=json.loads(self.rfile.read(size))
            if type(p) is not dict:
                return self.respond(400,{})
        jar=SimpleCookie(self.headers.get("Cookie",""))
        token=jar["pip_sid"].value if "pip_sid" in jar else ""
        sid=hashlib.sha256(token.encode()).hexdigest()
        with closing(database()) as db:
            if post and path in ("/api/register","/api/login"):
                return self.authenticate(db,p,path=="/api/register")
            if post and path=="/api/logout":
                db.execute("DELETE FROM sessions WHERE sid=?",(sid,))
                db.commit()
                return self.respond(200,{},cookie="")
            user=db.execute("SELECT u.* FROM users u JOIN sessions s ON u.id=s.uid WHERE s.sid=? AND s.expires>?",(sid,millis())).fetchone()
            if not user:
                return self.respond(401,{})
            uid=user["id"]
            if path=="/api/session" and not post:
                return self.respond(200,{"name":user["name"],"id":uid})
            if path=="/api/profile":
                if post:
                    profile=p.get("profile")
                    if not validate(profile) or type(p.get("updated")) is not int:
                        return self.respond(400,{})
                    now=max(millis(),user["updated"]+1)
                    count=db.execute("UPDATE users SET profile=?,updated=? WHERE id=? AND updated=?",
                        (json.dumps(profile),now,uid,p["updated"])).rowcount
                    db.commit()
                    return self.respond(200 if count else 409,{"updated":now})
                return self.respond(200,{"profile":json.loads(user["profile"]),"updated":user["updated"]} if user["profile"] else None)
            if path=="/api/plan":
                if post:
                    db.execute("UPDATE users SET trial=? WHERE id=? AND trial=0 AND paid<=?",(millis()+14*86400000,uid,millis()))
                    db.commit()
                row=db.execute("SELECT trial,paid FROM users WHERE id=?",(uid,)).fetchone()
                return self.respond(200,{"trialEnd":row["trial"],"paidUntil":row["paid"],"now":millis()})
            if path=="/api/model" and not post:
                return self.respond(200,{"ready":pippostie.installed()})
            if path=="/api/draft" and post:
                return self.respond(*pippostie.draft(p))
        return self.respond(404,{})

    def do_GET(self):
        try:
            self.route()
        except (ValueError,TypeError,RecursionError):
            self.respond(400,{})
        except Exception:
            self.respond(503,{"error":"Service unavailable. Please try again."})
    do_POST=do_GET

if __name__=="__main__":
    initialize()
    if len(sys.argv)==4 and sys.argv[1]=="grant-pro":
        days=int(sys.argv[3])
        if not 1<=days<=365: raise SystemExit("Choose 1 to 365 days.")
        with closing(database()) as db:
            count=db.execute("UPDATE users SET paid=max(paid,?)+? WHERE name=?",(millis(),days*86400000,sys.argv[2])).rowcount
            db.commit()
            print("Pro access extended." if count else "Account not found.")
        raise SystemExit()
    with ThreadingHTTPServer(("127.0.0.1",17844),App) as server:
        print("PipPostie is ready at "+ORIGIN+". Keep this window open. Press Ctrl+C to stop.")
        if not SECURE and "--no-browser" not in sys.argv:
            webbrowser.open(ORIGIN)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
