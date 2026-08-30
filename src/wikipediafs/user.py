# WikipediaFS
# Copyright (C) 2005 - 2007 Mathieu Blondel
# Copyright (C) 2016 - 2025 Matěj Cepl
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License along
# with this program; if not, write to the Free Software Foundation, Inc.,
# 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.

from wikipediafs.logger import printlog
from wikipediafs.oauth2 import OAuth2Authenticator


class User:
    """
    Gets user's cookie string
    """

    def __init__(
        self,
        username,
        password,
        host,
        basename,
        https=False,
        port=None,
        domain=None,
        httpauth_username=None,
        httpauth_password=None,
        consumer_token=None,
        consumer_secret=None,
        access_token=None,
        access_secret=None,
        logger=None,
        # Not actually needed, just here for compatibility
        name=None,
        dirname=None,
    ):
        self.username = username
        self.password = password
        self.host = host
        self.basename = basename
        self.https = https
        self.port = port
        self.domain = domain
        self.httpauth_username = httpauth_username
        self.httpauth_password = httpauth_password
        self.consumer_token = consumer_token
        self.consumer_secret = consumer_secret
        self.access_token = access_token
        self.access_secret = access_secret
        self.logger = logger

        # OAuth2 tokens
        self.oauth2_tokens = None
        self.oauth2_authenticator = None

        # MediaWiki subpages are represented by explicitly created virtual
        # directories. Article files use the .mw suffix to distinguish them
        # from those directories.
        self.directories = {"/"}

        # url pattern
        self.login_page = "%s?title=Special:Userlogin" % self.basename
        self.login_page += "&action=submit"

    def authenticate_oauth2(self):
        """
        Perform OAuth2 authentication
        Returns True if authentication succeeds, False otherwise
        """
        try:
            from wikipediafs.oauth2 import OAuth2Authenticator

            # Initialize OAuth2 authenticator
            self.oauth2_authenticator = OAuth2Authenticator(
                self.host, self.basename, self.logger
            )

            # Perform authentication
            self.oauth2_tokens = self.oauth2_authenticator.authenticate()

            if self.oauth2_tokens:
                self.logger.info("OAuth2 authentication successful")
                return True
            else:
                self.logger.error("OAuth2 authentication failed")
                return False

        except ImportError as e:
            self.logger.error(f"OAuth2 authentication not available: {e}")
            return False
        except Exception as e:
            self.logger.error(f"OAuth2 authentication error: {e}")
            return False

    def has_oauth2_credentials(self):
        """Check if OAuth2 credentials are available"""
        return self.oauth2_tokens is not None and "access_token" in self.oauth2_tokens

    def get_oauth2_access_token(self):
        """Get the OAuth2 access token"""
        if self.has_oauth2_credentials():
            return self.oauth2_tokens["access_token"]
        return None

    def contents(self, path):
        """Return virtual subdirectories previously created below path."""
        prefix = path.rstrip("/") + "/"
        children = set()
        for directory in self.directories:
            if directory.startswith(prefix):
                child = directory[len(prefix) :].split("/", 1)[0]
                if child:
                    children.add(child)
        return sorted(children)

    def is_directory(self, path):
        """Check whether path is a known virtual directory."""
        return (path.rstrip("/") or "/") in self.directories

    def is_file(self, path):
        """Check whether path names a MediaWiki source file."""
        return path.endswith(".mw") and not self.is_directory(path)

    def mkdir(self, path):
        """Create a virtual directory used to represent a subpage prefix."""
        self.directories.add(path.rstrip("/"))
        return True

    def rmdir(self, path):
        """Remove an empty virtual directory."""
        path = path.rstrip("/")
        prefix = path + "/"
        if any(directory.startswith(prefix) for directory in self.directories):
            return False
        self.directories.discard(path)
        return True

    def mode(self, path):
        """Return file/directory mode/permissions"""
        if self.is_directory(path):
            return 0o755
        else:
            return 0o644

    def size(self, path):
        """Return file size"""
        if self.is_file(path):
            # Create article and get its content to determine size
            article = self._create_article_for_path(path)
            content = article.get()
            return len(content.encode("utf-8")) if content else 0
        return 0

    def mtime(self, path):
        """Return modification time"""
        return 0  # Placeholder

    def read_file(self, path):
        """Read file content"""
        if self.is_file(path):
            article = self._create_article_for_path(path)
            return article.get()
        return None

    def write_to(self, path, content):
        """Write content to file"""
        if self.is_file(path):
            article = self._create_article_for_path(path)
            return article.set(content)
        return False

    def _create_article_for_path(self, path):
        """Create Article object for the given path"""
        import wikipediafs.article as article_module

        # Extract article name from path
        article_name = path.lstrip("/")
        if article_name.endswith(".mw"):
            article_name = article_name[:-3]

        # Create article with all necessary parameters
        article = article_module.Article(
            name=article_name,
            host=self.host,
            basename=self.basename,
            https=self.https,
            port=self.port,
            httpauth_username=self.httpauth_username,
            httpauth_password=self.httpauth_password,
            consumer_token=self.consumer_token,
            consumer_secret=self.consumer_secret,
            access_token=self.access_token,
            access_secret=self.access_secret,
            cache_time=30,  # Default cache time
            logger=self.logger,
            dirname=None,
            domain=self.domain,
            username=self.username,
            password=self.password,
        )

        # Set this User object for OAuth2 support
        article.set_user(self)

        return article
