from pymongo import MongoClient
from jinja2 import Template
from urllib.parse import parse_qs

client = MongoClient("mongodb://localhost:27017/")
db = client["gestor"]
users = db["users"]
tasks = db["tasks"]

sessions = {}

def render(file, context={}):
    with open("templates/" + file, "r", encoding="utf-8") as f:
        return Template(f.read()).render(**context)

def app(scope, receive, send):
    assert scope["type"] == "http"

    path = scope["path"]
    method = scope["method"]

    cookies = dict([
        c.split("=") for c in scope.get("headers", [])
        if c[0].decode() == "cookie"
    ]) if scope.get("headers") else {}

    user = sessions.get(cookies.get(b"cookie", b"").decode())

    async def get_data():
        body = b""
        while True:
            event = await receive()
            body += event.get("body", b"")
            if not event.get("more_body"):
                break
        return parse_qs(body.decode())

    async def send_html(html, status=200):
        await send({
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"text/html")]
        })
        await send({
            "type": "http.response.body",
            "body": html.encode()
        })

    async def redirect(location):
        await send({
            "type": "http.response.start",
            "status": 302,
            "headers": [(b"location", location.encode())]
        })
        await send({"type": "http.response.body", "body": b""})

    # ---------------- GET ----------------

    if method == "GET":

        if path == "/":
            if not user:
                return await redirect("/login")

            data = list(tasks.find({"user": user}))
            return await send_html(render("index.html", {"tasks": data}))

        if path == "/login":
            return await send_html(render("login.html"))

        if path == "/register":
            return await send_html(render("register.html"))

        if path == "/add":
            return await send_html(render("add.html"))

    # ---------------- POST ----------------

    if method == "POST":
        form = await get_data()

        if path == "/login":
            u = users.find_one({
                "username": form["username"][0],
                "password": form["password"][0]
            })

            if u:
                sessions["session"] = u["username"]
                return await redirect("/")
            return await redirect("/login")

        if path == "/register":
            users.insert_one({
                "username": form["username"][0],
                "password": form["password"][0]
            })
            return await redirect("/login")

        if path == "/add":
            tasks.insert_one({
                "title": form["title"][0],
                "description": form["description"][0],
                "user": sessions.get("session")
            })
            return await redirect("/")