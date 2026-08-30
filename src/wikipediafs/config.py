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

import os
from xml.dom import minidom

# OAuth2 client credentials for WikipediaFS
OAUTH2_CLIENT_ID = "cd31c363fab926c42bf08d02fd248f12"
OAUTH2_CLIENT_SECRET = "c11b5338ff86113ec19f9f13e11fcbf9dbed1186"
OAUTH2_CALLBACK_PORT = 10080


def get_xdg_config_dir():
    """Get XDG config directory for WikipediaFS"""
    xdg_config_home = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    return os.path.join(xdg_config_home, "wikipediafs")


def get_legacy_config_dir():
    """Get legacy config directory"""
    return os.path.expanduser("~/.wikipediafs")


def get_xdg_state_dir():
    """Get XDG state directory for WikipediaFS"""
    xdg_state_home = os.environ.get(
        "XDG_STATE_HOME", os.path.expanduser("~/.local/state")
    )
    return os.path.join(xdg_state_home, "wikipediafs")


class Config:
    """
    Converts the XML configuration file into a Python structure.
    Creates the configuration files if needed.
    """

    DEFAULT = """\
<?xml version="1.0" encoding="UTF-8"?>
<wfs-config>
    <general>
        <!-- Cache time in seconds -->
        <article-cache-time>30</article-cache-time>
        <login-cache-time>7200</login-cache-time>
    </general>
    <sites>
        <!--
        Minimalist site entry sample:
        <site>
            <dirname>wikipedia-fr</dirname>
            <host>fr.wikipedia.org</host>
            <basename>/w/index.php</basename>
        </site>
        And another one with all possible options:
        <site>
            <dirname>wikipedia-fr</dirname>
            <host>fr.wikipedia.org</host>
            <port>443</port>
            <basename>/w/index.php</basename>
            <username>Username</username>
            <password>Password</password>
            <https />
            <httpauth_username>Username</httpauth_username>
            <httpauth_password>Password</httpauth_password>
            <cookie_str>cookie_name=cookie_value</cookie_str>
            <consumer_token>your_consumer_token_here</consumer_token>
            <consumer_secret>your_consumer_secret_here</consumer_secret>
            <access_token>your_access_token_here</access_token>
            <access_secret>your_access_secret_here</access_secret>
            <domain>DOMAIN (if using LDAP/AD Authentication extension)</domain>
        </site>
        -->
        <!-- Example Wikipedia site configuration -->
        <site>
            <dirname>wikipedia-en</dirname>
            <host>en.wikipedia.org</host>
            <basename>/w/index.php</basename>
        </site>
    </sites>
</wfs-config>
        """

    def __init__(self, config_str=False):
        """
        The XML config string can be passed as a parameter mainly for
        test purpose.
        """

        # Try XDG location first, then fallback to legacy
        xdg_config_file = os.path.join(get_xdg_config_dir(), "config.xml")
        legacy_config_file = os.path.join(get_legacy_config_dir(), "config.xml")

        # Determine which config file to use
        if os.path.exists(xdg_config_file):
            self.conf_file = xdg_config_file
            self.config_dir = get_xdg_config_dir()
        elif os.path.exists(legacy_config_file):
            self.conf_file = legacy_config_file
            self.config_dir = get_legacy_config_dir()
        else:
            # Use XDG location by default
            self.conf_file = xdg_config_file
            self.config_dir = get_xdg_config_dir()

        self.__initConfigDir()

        # Check if we need to migrate from legacy location
        if not os.path.exists(self.conf_file) and os.path.exists(legacy_config_file):
            # Migrate config file from legacy location
            import shutil

            os.makedirs(self.config_dir, exist_ok=True)
            shutil.move(legacy_config_file, self.conf_file)
            print(f"Migrated config from {legacy_config_file} to {self.conf_file}")

        # Loads the config from a file or from a string
        if not config_str:
            self.__config = minidom.parse(self.conf_file).documentElement
        else:
            self.__config = minidom.parseString(config_str).documentElement

        self.__setCacheTimes()

        self.__setDebug()

        self.__setSites()

    def __initConfigDir(self):
        # Creates config directory if needed
        if not os.path.exists(self.config_dir):
            os.mkdir(self.config_dir, 0o700)

        # Creates default configuration file if needed
        if not os.path.exists(self.conf_file):
            file = open(self.conf_file, "w", 0o700)
            file.write(Config.DEFAULT)
            file.close()

    def __setSites(self):
        self.sites = {}
        sites = self.__config.getElementsByTagName("site")
        for site in sites:
            dic = {}
            for ele in (
                "dirname",
                "host",
                "basename",
                "username",
                "password",
                "https",
                "port",
                "domain",
                "httpauth_username",
                "httpauth_password",
                "cookie_str",
                "consumer_token",
                "consumer_secret",
                "access_token",
                "access_secret",
            ):
                node = site.getElementsByTagName(ele)
                if node.length == 1:
                    if node[0].firstChild:
                        dic[ele] = node[0].firstChild.nodeValue
                    else:
                        dic[ele] = True  # for elements like <https />
                else:
                    dic[ele] = None

            # Convert dirname to bytes for dictionary key
            dirname_bytes = dic["dirname"].encode("utf-8") if dic["dirname"] else None

            # Convert all string values to bytes, but keep non-string values as-is
            dic_bytes = {}
            for key, value in dic.items():
                if isinstance(value, str):
                    dic_bytes[key] = value.encode("utf-8")
                else:
                    dic_bytes[key] = value

            self.sites[dirname_bytes] = dic_bytes

    def __setCacheTimes(self):
        element = self.__config.getElementsByTagName("article-cache-time")
        if element.length == 0:
            self.cache_time = 30
        else:
            self.cache_time = int(str(element[0].firstChild.nodeValue))
        element = self.__config.getElementsByTagName("login-cache-time")
        if element.length == 0:
            self.login_cache_time = 7200
        else:
            self.login_cache_time = int(str(element[0].firstChild.nodeValue))

    def __setDebug(self):
        element = self.__config.getElementsByTagName("debug")
        if element.length == 0:
            self.debug_mode = False
        else:
            self.debug_mode = True
