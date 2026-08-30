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
import sys
from sys import exit

try:
    from fuse import Fuse, FuseError
except ImportError:
    print("The Python bindings for fuse do not seem to be installed.")
    print("Please install fuse-python 0.2 or later.")
    exit(1)

# When WFS is mounted with fstab, HOME is not defined...
# We have to deal with this since we need HOME for the config and the log.
if "HOME" not in os.environ:
    if len(sys.argv) > 1:
        last = len(sys.argv) - 1
        mountoptions = sys.argv[last]
        arr = []
        home = None
        for o in mountoptions.split(","):
            if o.startswith("home="):
                spl = o.split("=")
                if len(spl) == 2:
                    home = spl[1]
            elif o not in ("noauto", "user", "auto", "nouser"):
                arr.append(o)
        sys.argv[last] = ','.join(arr)

        if home:
            os.environ["HOME"] = home
        elif "USER" in os.environ:
            if os.environ["USER"] == "root":
                os.environ["HOME"] = "/root/"
            else:
                os.environ["HOME"] = "/home/%s/" % os.environ["USER"]

from wikipediafs.fs import WikipediaFSOperations
from wikipediafs.config import Config
from wikipediafs.user import User
from wikipediafs.logger import LOGGER
from wikipediafs import __version__ as VERSION

def main():
    if len(sys.argv) < 2:
        print('Usage: %s <mountpoint>' % sys.argv[0])
        exit(1)

    mountpoint = sys.argv[1]

    # Convert mountpoint to absolute path to handle relative paths correctly
    if not os.path.isabs(mountpoint):
        mountpoint = os.path.abspath(mountpoint)

    dirname = os.path.basename(mountpoint)

    config = Config()

    LOGGER.debug("Mountpoint: %s, Dirname: %s" % (mountpoint, dirname))

    if dirname not in config.sites:
        LOGGER.error("Site '%s' not found in configuration file." % dirname)
        LOGGER.error("Available sites: %s" % ', '.join(config.sites.keys()))
        exit(1)

    site = config.sites[dirname]

    root = User(
        username=site.get('username'),
        password=site.get('password'),
        host=site.get('host'),
        basename=site.get('basename'),
        https=site.get('https'),
        port=site.get('port'),
        domain=site.get('domain'),
        httpauth_username=site.get('httpauth_username'),
        httpauth_password=site.get('httpauth_password'),
        consumer_token=site.get('consumer_token'),
        consumer_secret=site.get('consumer_secret'),
        access_token=site.get('access_token'),
        access_secret=site.get('access_secret'),
        logger=LOGGER
    )

    # Try OAuth2 authentication if no OAuth1 credentials are configured
    if (not site.get('consumer_token') or not site.get('access_token')):
        LOGGER.info("No OAuth1 credentials found, attempting OAuth2 authentication...")
        if not root.authenticate_oauth2():
            LOGGER.error("OAuth2 authentication failed. You may need to configure OAuth1 credentials manually.")
            exit(1)
        else:
            LOGGER.info("OAuth2 authentication successful!")

    operations = WikipediaFSOperations()
    operations.set_root(root)

    Fuse(operations, mountpoint, foreground=True, nothreads=True)

if __name__ == '__main__':
    try:
        main()
    except FuseError as detail:
        print(detail)
