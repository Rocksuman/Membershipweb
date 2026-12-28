import unittest
from security import create_session, valid_session, csrf_token, check_credentials
from views import e, public_page

class SecurityTests(unittest.TestCase):
    def test_session(self):
        token = create_session("test-secret")
        self.assertTrue(valid_session("test-secret", token))
        self.assertFalse(valid_session("other", token))
        self.assertFalse(valid_session("test-secret", token + "bad"))
        self.assertFalse(valid_session("test-secret", create_session("test-secret", -1)))
    def test_csrf(self):
        self.assertNotEqual(csrf_token("secret", "a"), csrf_token("secret", "b"))
    def test_login(self):
        self.assertTrue(check_credentials("admin","test","admin","test"))
        self.assertFalse(check_credentials("admin","bad","admin","test"))
    def test_escape(self):
        self.assertEqual(e("<script>"), "&lt;script&gt;")
        page={"name":"<script>", "slug":"test", "description":"<b>test</b>","plans":[{"label":"Basic","price":45,"duration":"1 month"}]}
        rendered=public_page(page)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertNotIn("<script>", rendered)
        self.assertIn("₹45", rendered)
if __name__ == "__main__":
    unittest.main()
