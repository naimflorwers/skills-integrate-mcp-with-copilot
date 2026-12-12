import json
import tempfile
import unittest
from http.cookies import SimpleCookie
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, Response
from starlette.requests import Request

from src import app as app_module
from src import teacher_auth
from src.teacher_auth import (
    SESSION_COOKIE_NAME,
    create_session_token,
    make_password_record,
    read_session_username,
)


class TeacherAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.teacher_file = Path(self.temp_dir.name) / "teachers.json"
        account = {
            "username": "coach",
            **make_password_record("a-long-test-password"),
        }
        self.teacher_file.write_text(
            json.dumps({"teachers": [account]}), encoding="utf-8"
        )
        self.file_patch = patch.object(teacher_auth, "TEACHERS_FILE", self.teacher_file)
        self.file_patch.start()
        self.original_participants = app_module.activities["Chess Club"]["participants"][:]

    def tearDown(self):
        app_module.activities["Chess Club"]["participants"][:] = self.original_participants
        self.file_patch.stop()
        self.temp_dir.cleanup()

    def request_with_cookie(self, token: str | None = None) -> Request:
        headers = []
        if token:
            headers.append(
                (b"cookie", f"{SESSION_COOKIE_NAME}={token}".encode("ascii"))
            )
        return Request({"type": "http", "headers": headers})

    def test_registration_changes_require_teacher_session(self):
        with self.assertRaises(HTTPException) as signup_error:
            app_module.signup_for_activity(
                "Chess Club", "student@mergington.edu", self.request_with_cookie()
            )
        self.assertEqual(signup_error.exception.status_code, 401)

        with self.assertRaises(HTTPException) as unregister_error:
            app_module.unregister_from_activity(
                "Chess Club", "michael@mergington.edu", self.request_with_cookie()
            )
        self.assertEqual(unregister_error.exception.status_code, 401)

    def test_activity_listing_remains_public(self):
        self.assertIn("Chess Club", app_module.get_activities())

    def test_teacher_login_allows_registration_and_unregistration(self):
        response = Response()
        app_module.login_teacher(
            app_module.TeacherLogin(
                username="coach", password="a-long-test-password"
            ),
            response,
        )
        cookie = SimpleCookie()
        cookie.load(response.headers["set-cookie"])
        token = cookie[SESSION_COOKIE_NAME].value
        request = self.request_with_cookie(token)

        self.assertEqual(app_module._current_teacher(request), "coach")
        app_module.signup_for_activity(
            "Chess Club", "student@mergington.edu", request
        )
        self.assertIn(
            "student@mergington.edu",
            app_module.activities["Chess Club"]["participants"],
        )
        app_module.unregister_from_activity(
            "Chess Club", "student@mergington.edu", request
        )
        self.assertNotIn(
            "student@mergington.edu",
            app_module.activities["Chess Club"]["participants"],
        )

    def test_removed_teacher_cannot_use_an_existing_session(self):
        request = self.request_with_cookie(create_session_token("coach"))
        self.teacher_file.write_text(json.dumps({"teachers": []}), encoding="utf-8")

        with self.assertRaises(HTTPException) as error:
            app_module.signup_for_activity(
                "Chess Club", "student@mergington.edu", request
            )
        self.assertEqual(error.exception.status_code, 401)

    def test_invalid_password_does_not_create_session(self):
        response = Response()
        with self.assertRaises(HTTPException) as error:
            app_module.login_teacher(
                app_module.TeacherLogin(username="coach", password="wrong-password"),
                response,
            )
        self.assertEqual(error.exception.status_code, 401)
        self.assertNotIn("set-cookie", response.headers)

    def test_session_signature_rejects_tampering(self):
        token = create_session_token("coach")
        payload, signature = token.split(".", 1)
        tampered = f"{payload}.{signature[:-1]}x"
        self.assertIsNone(read_session_username(tampered))


if __name__ == "__main__":
    unittest.main()
