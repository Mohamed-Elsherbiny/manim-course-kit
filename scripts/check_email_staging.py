"""Run only on the dedicated disposable CI Supabase stack and its private Mailpit."""

import json
import os
import re
import secrets
import subprocess
import time
from http.client import HTTPConnection
from unittest.mock import patch

from course_kit.classroom import email_codes
from course_kit.classroom.email_codes import EmailCodes, LoginError
from course_kit.classroom.service import Classroom, Database, Identity


def mailbox(path):
    conn = HTTPConnection("127.0.0.1", 54324, timeout=5)
    try:
        conn.request("GET", "/api/v1/" + path)
        result = conn.getresponse()
        assert result.status == 200, "Mailpit unavailable"
        return json.loads(result.read())
    finally:
        conn.close()


def receive(address):
    for _ in range(30):
        for msg in mailbox("messages")["messages"]:
            if msg["To"][0]["Address"] == address and msg["Subject"] == "Kit test":
                mail = mailbox("message/" + msg["ID"])
                match = re.search(r"Kit code (\d{6,10})", (mail.get("HTML") or "") + " " + (mail.get("Text") or ""))
                if not match:
                    raise RuntimeError("Unexpected local mail template")
                return match.group(1)
        time.sleep(1)
    raise RuntimeError("Local SMTP delivery timeout")


def check():
    if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("KIT_TEMP_STACK") != "yes":
        raise RuntimeError("Only run inside the disposable CI job")
    cfg = json.loads(subprocess.check_output(["supabase", "status", "-o", "json"], stderr=subprocess.DEVNULL))
    assert cfg["API_URL"] == "http://127.0.0.1:54321"
    provider = EmailCodes("a" * 20, "sb_publishable_test")

    class Local(HTTPConnection):
        def __init__(self, host, timeout):
            assert host == provider.project + ".supabase.co"
            super().__init__("127.0.0.1", 54321, timeout=timeout)

        def request(self, method, path, body, headers):
            headers["apikey"] = cfg["ANON_KEY"]
            return super().request(method, path, body, headers)

    with patch.object(email_codes, "HTTPSConnection", Local), patch.object(email_codes.st, "session_state", {}):
        actors = []
        for name in ("teacher", "student", "expiry"):
            email = name + "@example.org"
            user = provider.request("signup", dict(email=email, password=secrets.token_urlsafe(24) + "aA5!"))
            uid = user["user"]["id"]
            provider.request("otp", dict(email=email, create_user=False))
            code = receive(email)
            if name == "expiry":
                time.sleep(63)
                try:
                    provider.request("verify", dict(email=email, token=code, type="email"))
                except LoginError:
                    print("Expired email code rejected")
                    break
                raise RuntimeError("Expired code accepted")
            result = provider.request("verify", dict(email=email, token=code, type="email"))
            email_codes.st.session_state["_email_session"] = (provider.issuer, result["access_token"])
            viewer = provider.viewer()
            assert viewer == Identity(provider.issuer, uid)
            actors.append(viewer)
            provider.logout()
            assert provider.viewer() is None
        teacher, student = actors
        room = Classroom(Database("unused"), "one", frozenset({teacher}))
        assert room.role(teacher) == "instructor" and room.role(student) == "learner"
        assert room.role(Identity("other", teacher.subject)) == "learner"
        assert Classroom(room.database, "two").role(teacher) == "learner"
        assert room.role(None) == "anonymous"
        print("Supabase delivery, confirmed subject, logout and reviewer isolation passed")


if __name__ == "__main__":
    check()
