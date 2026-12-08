"""
Unit tests for src/auth.py
Validates password hashing, user registration, authentication flow, and RBAC personas.
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import auth
from auth import (
    hash_password,
    authenticate_user,
    register_user,
    get_demo_accounts,
    ROLES,
)


class TestAuth(unittest.TestCase):

    def test_password_hashing(self):
        pw1 = "testpassword123"
        hash1 = hash_password(pw1)
        self.assertEqual(len(hash1), 64)
        self.assertEqual(hash1, hash_password(pw1))
        self.assertNotEqual(hash1, hash_password("differentpassword"))

    def test_demo_accounts_authentication(self):
        demo_users = get_demo_accounts()
        self.assertGreaterEqual(len(demo_users), 3)

        trader = demo_users["Commodities Trader (Trading Desk)"]
        t_ok, t_user, _ = authenticate_user(trader["email"], trader["password"])
        self.assertTrue(t_ok)
        self.assertEqual(t_user["role"], "Commodities Trader")

        agro = demo_users["Agronomist (Crop & Climate Lab)"]
        success, user_info, _ = authenticate_user(agro["email"], agro["password"])
        self.assertTrue(success)
        self.assertEqual(user_info["role"], "Agronomist")
        self.assertIn("Jahnavi", user_info["name"])

        bad_login, bad_info, bad_msg = authenticate_user(agro["email"], "wrong_password_xyz")
        self.assertFalse(bad_login)
        self.assertIsNone(bad_info)
        self.assertIn("Incorrect password", bad_msg)

    def test_user_registration(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_users = Path(tmpdir) / "users.json"
            with patch.object(auth, "USER_DATA_FILE", temp_users):
                new_email = "mentor_eval@infotact.in"
                new_pass = "mentorPass2026"
                success, msg = register_user(
                    name="Infotact Mentor",
                    email=new_email,
                    password=new_pass,
                    role="Farm Manager",
                    organization="Infotact Academic Evaluation",
                )
                self.assertTrue(success or "already exists" in msg)

                auth_ok, auth_user, _ = authenticate_user(new_email, new_pass)
                self.assertTrue(auth_ok)
                self.assertEqual(auth_user["name"], "Infotact Mentor")
                self.assertEqual(auth_user["role"], "Farm Manager")

    def test_role_definitions(self):
        self.assertIn("Agronomist", ROLES)
        self.assertIn("Farm Manager", ROLES)
        self.assertIn("Supply Chain Analyst", ROLES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
