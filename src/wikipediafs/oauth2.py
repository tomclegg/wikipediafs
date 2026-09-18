# -*- coding: utf-8 -*-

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

import base64
import hashlib
import json
import os
import secrets
import threading
import time
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlencode, urlparse, parse_qs

from wikipediafs.logger import LOGGER
from wikipediafs.config import (
    OAUTH2_CLIENT_ID,
    OAUTH2_CLIENT_SECRET,
    OAUTH2_CALLBACK_PORT,
)
import wikipediafs

# MediaWiki exposes the OAuth2 endpoints through the REST API, not through
# api.php: https://www.mediawiki.org/wiki/Extension:OAuth
OAUTH2_REST_PATH = "/w/rest.php/oauth2"


def get_xdg_dirs():
    """Get XDG Base Directory paths"""
    # Use XDG or fall back to standard locations
    xdg_data_home = os.environ.get(
        "XDG_DATA_HOME", os.path.expanduser("~/.local/share")
    )
    xdg_config_home = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))

    return {"data": xdg_data_home, "config": xdg_config_home}


def get_wikipediafs_dirs():
    """Get WikipediaFS-specific XDG directories"""
    xdg = get_xdg_dirs()

    return {
        "data": os.path.join(xdg["data"], "wikipediafs"),
        "config": os.path.join(xdg["config"], "wikipediafs"),
        "legacy": os.path.expanduser("~/.wikipediafs"),
    }


class OAuth2CallbackHandler(BaseHTTPRequestHandler):
    def __init__(self, auth_instance, *args, **kwargs):
        self.auth_instance = auth_instance
        super().__init__(*args, **kwargs)

    def do_GET(self):
        if self.path.startswith("/callback"):
            query = urlparse(self.path).query
            params = parse_qs(query)

            if "code" in params:
                self.auth_instance.auth_code = params["code"][0]
                self.auth_instance.auth_event.set()

                self.send_response(200)
                self.send_header("Content-type", "text/html")
                self.end_headers()
                self.wfile.write(b"""
                <html>
                <head><title>Authorization Successful</title></head>
                <body>
                <h1>Authorization Successful!</h1>
                <p>You can now close this window and return to WikipediaFS.</p>
                </body>
                </html>
                """)
            elif "error" in params:
                self.auth_instance.auth_error = params["error"][0]
                self.auth_instance.auth_event.set()

                self.send_response(400)
                self.send_header("Content-type", "text/html")
                self.end_headers()
                self.wfile.write(
                    b"""
                <html>
                <head><title>Authorization Failed</title></head>
                <body>
                <h1>Authorization Failed</h1>
                <p>Error: """
                    + params["error"][0].encode()
                    + b"""</p>
                <p>You can now close this window.</p>
                </body>
                </html>
                """
                )
            else:
                self.send_response(400)
                self.send_header("Content-type", "text/html")
                self.end_headers()
                self.wfile.write(b"Invalid request")
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        # Suppress default logging
        pass


class OAuth2Authenticator:
    def __init__(self, host, basename, logger=None):
        self.host = host
        self.basename = basename
        self.logger = logger or LOGGER

        self.auth_code = None
        self.auth_error = None
        self.auth_event = threading.Event()
        self.server = None
        self.server_thread = None

        # Store tokens in XDG-compliant location with fallback
        dirs = get_wikipediafs_dirs()
        self.tokens_file = os.path.join(dirs["data"], "tokens.json")

        # Migration will be handled in get_tokens_from_file()

        # Generate PKCE verifier and challenge
        self.code_verifier = (
            base64.urlsafe_b64encode(secrets.token_bytes(32))
            .rstrip(b"=")
            .decode("ascii")
        )
        self.code_challenge = (
            base64.urlsafe_b64encode(
                hashlib.sha256(self.code_verifier.encode("ascii")).digest()
            )
            .rstrip(b"=")
            .decode("ascii")
        )

        # Generate state parameter for security
        self.state = secrets.token_urlsafe(16)

    def get_tokens_from_file(self):
        """Load tokens from local storage file"""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.tokens_file), exist_ok=True)

            # Check for migration first
            dirs = get_wikipediafs_dirs()
            legacy_file = os.path.join(dirs["legacy"], "tokens.json")

            if os.path.exists(legacy_file):
                # Migrate from legacy location
                os.makedirs(os.path.dirname(self.tokens_file), exist_ok=True)
                import shutil

                # Load and merge data
                legacy_data = {}
                current_data = {}

                if os.path.exists(legacy_file):
                    with open(legacy_file, "r") as f:
                        legacy_data = json.load(f)

                if os.path.exists(self.tokens_file):
                    with open(self.tokens_file, "r") as f:
                        current_data = json.load(f)

                # Merge data
                current_data.update(legacy_data)

                # Save merged data
                with open(self.tokens_file, "w") as f:
                    json.dump(current_data, f, indent=2)

                # Remove legacy file
                os.remove(legacy_file)

                self.logger.info(
                    f"Migrated tokens from {legacy_file} to {self.tokens_file}"
                )

            # Now load tokens normally
            if os.path.exists(self.tokens_file):
                with open(self.tokens_file, "r") as f:
                    tokens_data = json.load(f)
                    # Return tokens for this host
                    return tokens_data.get(self.host, None)
        except Exception as e:
            self.logger.error(f"Error reading tokens file: {e}")
        return None

    def save_tokens_to_file(self, tokens):
        """Save tokens to the local storage file"""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.tokens_file), exist_ok=True)

            # Load existing tokens
            tokens_data = {}
            if os.path.exists(self.tokens_file):
                with open(self.tokens_file, "r") as f:
                    tokens_data = json.load(f)

            # Update tokens for this host
            tokens_data[self.host] = {
                **tokens,
                "expires_at": time.time() + tokens.get("expires_in", 3600),
            }

            # Save back to file
            with open(self.tokens_file, "w") as f:
                json.dump(tokens_data, f, indent=2)

        except Exception as e:
            self.logger.error(f"Error saving tokens file: {e}")

    def start_callback_server(self):
        """Start the HTTP server to handle OAuth2 callback"""

        class HandlerFactory:
            def __init__(self, auth_instance):
                self.auth_instance = auth_instance

            def __call__(self, *args, **kwargs):
                return OAuth2CallbackHandler(self.auth_instance, *args, **kwargs)

        try:
            self.server = HTTPServer(
                ("localhost", OAUTH2_CALLBACK_PORT), HandlerFactory(self)
            )
            self.logger.info(f"HTTPServer created on port {OAUTH2_CALLBACK_PORT}")

            server = self.server  # Capture for closure

            def serve_forever():
                try:
                    self.logger.info("Starting server.serve_forever()...")
                    server.serve_forever()
                    self.logger.info("server.serve_forever() returned normally")
                except Exception as e:
                    self.logger.error(f"Server error in serve_forever: {e}")
                    import traceback

                    self.logger.error(f"Traceback: {traceback.format_exc()}")

            self.logger.info("Creating server thread...")
            self.server_thread = threading.Thread(target=serve_forever)
            self.server_thread.daemon = True
            self.server_thread.start()
            self.logger.info(
                f"Server thread started, daemon={self.server_thread.daemon}"
            )

            # Give server a moment to start
            import time

            time.sleep(0.5)
            self.logger.info("Server startup completed, checking if still alive...")
            if self.server_thread.is_alive():
                self.logger.info("Server thread is alive")
            else:
                self.logger.error("Server thread is NOT alive!")

        except Exception as e:
            self.logger.error(f"Failed to start HTTP server: {e}")
            import traceback

            self.logger.error(f"Traceback: {traceback.format_exc()}")
            raise

        self.logger.info(
            f"OAuth2 callback server started on http://localhost:{OAUTH2_CALLBACK_PORT}"
        )

    def stop_callback_server(self):
        """Stop the HTTP server"""
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            if self.server_thread:
                self.server_thread.join(timeout=1)
            self.logger.info("OAuth2 callback server stopped")

    def get_authorization_url(self):
        """Generate the OAuth2 authorization URL"""
        params = {
            "response_type": "code",
            "client_id": OAUTH2_CLIENT_ID,
            "redirect_uri": f"http://localhost:{OAUTH2_CALLBACK_PORT}/callback",
            "scope": "read write",
            "state": self.state,
            "code_challenge": self.code_challenge,
            "code_challenge_method": "S256",
        }

        # For Wikimedia, this is https://en.wikipedia.org/w/rest.php/oauth2/authorize
        base_url = f"https://{self.host}{OAUTH2_REST_PATH}/authorize"
        return f"{base_url}?{urlencode(params)}"

    def exchange_code_for_tokens(self, code):
        """Exchange authorization code for access and refresh tokens"""
        import urllib.request
        import urllib.parse

        data = {
            "grant_type": "authorization_code",
            "client_id": OAUTH2_CLIENT_ID,
            "client_secret": OAUTH2_CLIENT_SECRET,
            "code": code,
            "redirect_uri": f"http://localhost:{OAUTH2_CALLBACK_PORT}/callback",
            "code_verifier": self.code_verifier,
        }

        token_url = f"https://{self.host}{OAUTH2_REST_PATH}/access_token"

        try:
            post_data = urllib.parse.urlencode(data).encode("utf-8")
            req = urllib.request.Request(token_url, data=post_data)
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
            req.add_header("User-Agent", f"wikipediafs/{wikipediafs.__version__}")

            with urllib.request.urlopen(req) as response:
                if response.getcode() == 200:
                    response_text = response.read().decode("utf-8")
                    token_data = json.loads(response_text)
                    return {
                        "access_token": token_data.get("access_token"),
                        "refresh_token": token_data.get("refresh_token"),
                        "expires_in": token_data.get("expires_in"),
                        "token_type": token_data.get("token_type", "Bearer"),
                    }
                else:
                    self.logger.error(
                        f"Token exchange failed: HTTP {response.getcode()}"
                    )
                    return None

        except Exception as e:
            self.logger.error(f"Error during token exchange: {e}")
            import urllib.error

            if isinstance(e, urllib.error.HTTPError):
                self.logger.error(f"HTTP Status: {e.code}")
            return None

    def refresh_access_token(self, refresh_token):
        """Refresh an expired access token"""
        import urllib.request
        import urllib.parse

        data = {
            "grant_type": "refresh_token",
            "client_id": OAUTH2_CLIENT_ID,
            "client_secret": OAUTH2_CLIENT_SECRET,
            "refresh_token": refresh_token,
        }

        token_url = f"https://{self.host}{OAUTH2_REST_PATH}/access_token"

        try:
            post_data = urllib.parse.urlencode(data).encode("utf-8")
            req = urllib.request.Request(token_url, data=post_data)
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
            req.add_header("User-Agent", f"wikipediafs/{wikipediafs.__version__}")

            with urllib.request.urlopen(req) as response:
                if response.getcode() == 200:
                    response_text = response.read().decode("utf-8")
                    token_data = json.loads(response_text)
                    return {
                        "access_token": token_data.get("access_token"),
                        "refresh_token": token_data.get("refresh_token", refresh_token),
                        "expires_in": token_data.get("expires_in"),
                        "token_type": token_data.get("token_type", "Bearer"),
                    }
                else:
                    self.logger.error(
                        f"Token refresh failed: HTTP {response.getcode()}"
                    )
                    return None

        except Exception as e:
            self.logger.error(f"Error during token exchange: {e}")
            import urllib.error

            if isinstance(e, urllib.error.HTTPError):
                self.logger.error(f"HTTP Status: {e.code}")
            else:
                self.logger.error(f"Non-HTTP error: {type(e).__name__}: {e}")
            return None

    def authenticate(self):
        """
        Perform the complete OAuth2 authentication flow
        Returns the access token information or None if authentication fails
        """
        try:
            # Try to load existing tokens first
            tokens = self.get_tokens_from_file()

            if tokens:
                # Check if token is still valid
                expires_at = tokens.get("expires_at", 0)
                if expires_at > time.time() + 300:  # 5 minute buffer
                    self.logger.info("Using existing valid OAuth2 tokens")
                    return tokens

                # Token is expired, try to refresh
                refresh_token = tokens.get("refresh_token")
                if refresh_token:
                    self.logger.info("Refreshing expired OAuth2 tokens...")
                    new_tokens = self.refresh_access_token(refresh_token)
                    if new_tokens:
                        self.save_tokens_to_file(new_tokens)
                        return new_tokens
                    else:
                        self.logger.warning(
                            "Token refresh failed, re-authenticating..."
                        )

            # No valid tokens, perform new authentication
            self.logger.info("Starting new OAuth2 authentication...")

            # Start the callback server
            self.start_callback_server()

            # Generate authorization URL
            auth_url = self.get_authorization_url()

            # Open browser for user authorization
            self.logger.info("Opening browser for OAuth2 authorization...")
            self.logger.info(f"Host: {self.host}")
            self.logger.info(f"Client ID: {OAUTH2_CLIENT_ID}")
            self.logger.info(
                f"Redirect URI: http://localhost:{OAUTH2_CALLBACK_PORT}/callback"
            )
            self.logger.info(
                f"If browser doesn't open automatically, visit: {auth_url}"
            )
            webbrowser.open(auth_url)

            # Wait for the callback
            self.logger.info("Waiting for authorization callback...")
            if self.auth_event.wait(timeout=300):  # 5 minute timeout
                if self.auth_error:
                    self.logger.error(f"Authorization failed: {self.auth_error}")
                    return None

                if self.auth_code:
                    self.logger.info(
                        "Authorization code received, exchanging for tokens..."
                    )
                    tokens = self.exchange_code_for_tokens(self.auth_code)

                    if tokens:
                        self.save_tokens_to_file(tokens)
                        self.logger.info("Authentication successful!")
                        return tokens
                    else:
                        self.logger.error(
                            "Failed to exchange authorization code for tokens"
                        )
                        return None
            else:
                self.logger.error("Authorization timeout")
                return None

        except Exception as e:
            self.logger.error(f"Authentication error: {e}")
            return None
        finally:
            self.stop_callback_server()

    def get_mwclient_site(self):
        """
        Get an authenticated mwclient Site object
        This method returns None since mwclient doesn't support OAuth2 natively yet
        """
        # For now, mwclient doesn't support OAuth2 natively
        # Users should use the tokens from authenticate() method
        # and implement their own API calls
        return None
