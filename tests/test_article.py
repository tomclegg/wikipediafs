import random
import sys
import unittest
from unittest.mock import patch, MagicMock
from wikipediafs.user import User
from wikipediafs.logger import LOGGER
from wikipediafs.article import Article


class TestArticle(unittest.TestCase):
    def setUp(self):
        self.params = {
            "host": "en.wikipedia.org",
            "basename": "/w/index.php",
            "https": None,
            "logger": LOGGER,
            "username": "testuser",
            "password": "testpassword",
        }
        title = "Test"

    def test_createUse(self):
        self.user = User(
            self.params["username"],
            self.params["password"],
            self.params["host"],
            self.params["basename"],
        )

    @patch("mwclient.Site")
    def test_createArticle(self, MockSite):
        mock_site = MagicMock()
        mock_page = MagicMock()
        mock_page.text.return_value = "This is a test article."
        mock_site.pages = {"title": mock_page}
        MockSite.return_value = mock_site

        self.user = User(
            self.params["username"],
            self.params["password"],
            self.params["host"],
            self.params["basename"],
        )
        title = "title"
        destructive = False
        art = Article(title, **self.params)
        self.assertEqual(art.get(), "This is a test article.")
        mock_site.login.assert_called_once_with(
            username="testuser",
            password="testpassword",
            domain=None,
        )

        if destructive:
            art.set("Test ! (%s)" % str(random.random()))
