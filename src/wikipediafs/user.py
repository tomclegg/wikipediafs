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
# with this program; if not, write to the Free Software Foundation, Inc.,
# 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.

import urllib.request, urllib.parse, urllib.error, re
from .http import ExtendedHTTPConnection
from .logger import printlog

class User:
    """
    Gets user's cookie string
    """

    def __init__(self,
                 username,
                 password,
                 host,
                 basename,
                 https=False,
                 port=None,
                 domain=None,
                 httpauth_username=None,
                 httpauth_password=None,
                 logger = None,
                 # Not actually needed, just here for compatibility
                 name=None,
                 dirname=None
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
        self.logger = logger

        # url pattern
        self.login_page = "%s?title=Special:Userlogin" % self.basename
        self.login_page += "&action=submit"


if __name__ == "__main__":
    import sys
    import getpass
    import logging

    if len(sys.argv) < 4:
        print("python user.py host urlbase username ")
    else:
        if len(sys.argv) == 4:
            https = False
        else:
            https = True

        logger = logging.getLogger("mydebuglogger")
        logger.setLevel(logging.DEBUG)
        hdlr = logging.StreamHandler()
        hdlr.setLevel(logging.DEBUG)
        formatter = logging.Formatter('%(asctime)s %(levelname)s %(message)s')
        hdlr.setFormatter(formatter)
        logger.addHandler(hdlr)

        params = {
            "host" : sys.argv[1], # e.g. www.mblondel.org
            "basename" : sys.argv[2], # e.g. /mediawiki/index.php
            "https" : https,
            "logger": logger
        }

        password = getpass.getpass()

        user = User(sys.argv[3], password, **params)
