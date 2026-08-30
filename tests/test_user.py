import unittest

from wikipediafs.user import User

class TestUser(unittest.TestCase):
    def test_user_creation(self):
        user = User(
            username="testuser",
            password="testpassword",
            host="en.wikipedia.org",
            basename="/w/index.php"
        )
        self.assertEqual(user.username, "testuser")
        self.assertEqual(user.password, "testpassword")
        self.assertEqual(user.host, "en.wikipedia.org")
        self.assertEqual(user.basename, "/w/index.php")
        self.assertEqual(user.login_page,
                         "/w/index.php?title=Special:Userlogin&action=submit")

if __name__ == '__main__':
    unittest.main()
