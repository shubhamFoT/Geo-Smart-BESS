"""Small JSON request budget, including requests without Content-Length."""
from fastapi import HTTPException
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders

MAX_BODY = 65536


def validation_detail(exc):
    # Raw inputs may be non-serializable (NaN) or contain private site data.
    return " / ".join(".".join(map(str, err["loc"])) + " " + err["msg"]
                      for err in exc.errors()[:5])[:600]


async def invalid_request(request, exc):
    return JSONResponse({"detail": validation_detail(exc)}, status_code=422)


class RequestLimits:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        remaining = MAX_BODY

        async def limited():
            nonlocal remaining
            message = await receive()
            remaining -= len(message.get("body", b""))
            if remaining < 0:
                raise HTTPException(413, "Request exceeds 64 KiB")
            return message

        async def respond(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "no-referrer"
                if scope["path"].split("/", 2)[1] == "jobs":
                    headers["Cache-Control"] = "no-store"
            await send(message)

        await self.app(scope, limited, respond)
