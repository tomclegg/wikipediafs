import unittest

from wikipediafs.user import User


class TestUser(unittest.TestCase):
    def test_user_creation(self):
        user = User(
            username="testuser",
            password="testpassword",
            host="en.wikipedia.org",
            basename="/w/index.php",
        )
        self.assertEqual(user.username, "testuser")
        self.assertEqual(user.password, "testpassword")
        self.assertEqual(user.host, "en.wikipedia.org")
        self.assertEqual(user.basename, "/w/index.php")
        self.assertEqual(
            user.login_page, "/w/index.php?title=Special:Userlogin&action=submit"
        )

    def test_virtual_subpage_directory(self):
        user = User(
            username=None,
            password=None,
            host="cs.wikisource.org",
            basename="/w/index.php",
        )

        directory = "/Ottův_slovník_naučný"
        article = directory + "/Plutarchos.mw"

        self.assertFalse(user.is_directory(directory))
        self.assertTrue(user.mkdir(directory))
        self.assertTrue(user.is_directory(directory))
        self.assertTrue(user.is_file(article))
        self.assertEqual(user.contents("/"), ["Ottův_slovník_naučný"])
        self.assertEqual(
            user._create_article_for_path(article).name,
            "Ottův_slovník_naučný/Plutarchos",
        )


if __name__ == "__main__":
    unittest.main()
