import unittest
from wikipediafs.config import Config


class TestConfig(unittest.TestCase):
    def setUp(self):
        self.CONFIG = Config()
        self.config_test = """<?xml version="1.0" encoding="UTF-8"?>
    <wfs-config>
        <general>
            <!-- Cache time in seconds -->
            <article-cache-time>30</article-cache-time>
            <login-cache-time>7200</login-cache-time>
            <debug />
        </general>
        <sites>
            <site>
                <dirname>wikipedia-fr</dirname>
                <host>fr.wikipedia.org</host>
                <basename>/w/index.php</basename>
                <username>Username</username>
                <password>Password</password>
            </site>
            <site>
                <dirname>wikipedia-en</dirname>
                <host>en.wikipedia.org</host>
                <basename>/w/index.php</basename>
            </site>
        </sites>
    </wfs-config>
        """

    def test_config_parse(self):
        config = Config(self.config_test)
        self.assertEqual(config.cache_time, 30)
        self.assertEqual(config.debug_mode, True)
        self.maxDiff = None
        self.assertEqual(
            config.sites,
            {
                "wikipedia-en": {
                    "access_secret": None,
                    "access_token": None,
                    "basename": "/w/index.php",
                    "consumer_secret": None,
                    "consumer_token": None,
                    "cookie_str": None,
                    "dirname": "wikipedia-en",
                    "domain": None,
                    "host": "en.wikipedia.org",
                    "httpauth_password": None,
                    "httpauth_username": None,
                    "https": None,
                    "password": None,
                    "port": None,
                    "username": None,
                },
                "wikipedia-fr": {
                    "access_secret": None,
                    "access_token": None,
                    "basename": "/w/index.php",
                    "consumer_secret": None,
                    "consumer_token": None,
                    "cookie_str": None,
                    "dirname": "wikipedia-fr",
                    "domain": None,
                    "host": "fr.wikipedia.org",
                    "httpauth_password": None,
                    "httpauth_username": None,
                    "https": None,
                    "password": "Password",
                    "port": None,
                    "username": "Username",
                },
            },
        )
