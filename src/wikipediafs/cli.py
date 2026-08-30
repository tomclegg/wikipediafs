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

import logging
import os
import shutil
import signal
import subprocess
import sys
import threading
from sys import exit

try:
    import fuse
    from fuse import Fuse, FuseError
    fuse.fuse_python_api = (0, 2)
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
        sys.argv[last] = ",".join(arr)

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


class WikipediaFuse(Fuse):
    """Adapt fusepy-style operations to the python-fuse 1.x API."""

    _adapted_operations = {
        "create",
        "flush",
        "fsync",
        "getattr",
        "open",
        "read",
        "readdir",
        "release",
        "write",
    }

    def __init__(self, operations):
        super().__init__()
        self.operations = operations
        for operation_name in self._attrs:
            if (
                operation_name not in self._adapted_operations
                and hasattr(operations, operation_name)
            ):
                operation = getattr(operations, operation_name)
                setattr(self, operation_name, self._normalize_paths(operation))

    @staticmethod
    def _path(path):
        if isinstance(path, bytes):
            return path.decode("utf-8")
        return path

    @classmethod
    def _normalize_paths(cls, operation):
        def normalized(*args, **kwargs):
            args = tuple(cls._path(arg) for arg in args)
            return operation(*args, **kwargs)

        return normalized

    def getattr(self, path):
        values = self.operations.getattr(self._path(path))
        return fuse.Stat(**values)

    def readdir(self, path, offset):
        names = self.operations.readdir(self._path(path), offset)
        return [fuse.Direntry(self._path(name)) for name in names]

    def open(self, path, flags):
        self.operations.open(self._path(path), flags)
        return 0

    def create(self, path, mode, *args):
        self.operations.create(self._path(path), mode)
        return 0

    def read(self, path, size, offset):
        return self.operations.read(self._path(path), size, offset, None)

    def write(self, path, data, offset):
        return self.operations.write(self._path(path), data, offset, None)

    def flush(self, path):
        return self.operations.flush(self._path(path), None)

    def release(self, path, flags):
        return self.operations.release(self._path(path), None)

    def fsync(self, path, datasync):
        return self.operations.fsync(self._path(path), datasync, None)


def main():
    if len(sys.argv) < 2:
        print("Usage: %s <mountpoint>" % sys.argv[0])
        exit(1)

    mountpoint = sys.argv[1]

    # Convert mountpoint to absolute path to handle relative paths correctly
    if not os.path.isabs(mountpoint):
        mountpoint = os.path.abspath(mountpoint)

    dirname = os.path.basename(mountpoint)

    config = Config()

    if config.debug_mode and not any(
        getattr(handler, "wikipediafs_console", False) for handler in LOGGER.handlers
    ):
        console_handler = logging.StreamHandler()
        console_handler.wikipediafs_console = True
        console_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        )
        LOGGER.addHandler(console_handler)

    LOGGER.debug("Mountpoint: %s, Dirname: %s" % (mountpoint, dirname))

    if dirname not in config.sites:
        LOGGER.error("Site '%s' not found in configuration file." % dirname)
        LOGGER.error("Available sites: %s" % ", ".join(config.sites))
        exit(1)

    site_config = config.sites[dirname]

    root = User(
        username=site_config.get("username"),
        password=site_config.get("password"),
        host=site_config.get("host"),
        basename=site_config.get("basename"),
        https=bool(site_config.get("https")),
        port=site_config.get("port"),
        domain=site_config.get("domain"),
        httpauth_username=site_config.get("httpauth_username"),
        httpauth_password=site_config.get("httpauth_password"),
        consumer_token=site_config.get("consumer_token"),
        consumer_secret=site_config.get("consumer_secret"),
        access_token=site_config.get("access_token"),
        access_secret=site_config.get("access_secret"),
        logger=LOGGER,
    )

    # Try OAuth2 authentication only if no username/password
    if not site_config.get("username"):
        LOGGER.info("No username/password found, attempting OAuth2 authentication...")
        if not root.authenticate_oauth2():
            LOGGER.error(
                "OAuth2 authentication failed. You may need to configure OAuth1 credentials manually."
            )
            exit(1)
    else:
        LOGGER.info("Using username/password authentication")

    operations = WikipediaFSOperations()
    operations.set_root(root)

    # python-fuse 1.x expects filesystem callbacks on the Fuse instance and
    # parses mount options separately from construction.
    fuse_app = WikipediaFuse(operations)
    fuse_app.multithreaded = False
    fuse_app.parse([mountpoint, "-f"])

    interrupt_set = {signal.SIGINT}
    previous_signal_mask = signal.pthread_sigmask(signal.SIG_BLOCK, interrupt_set)

    def wait_for_interrupt():
        signal.sigwait(interrupt_set)
        for lazy in (False, True):
            option = "-uz" if lazy else "-u"
            for command in ("fusermount", "fusermount3"):
                executable = shutil.which(command)
                if executable is None:
                    continue
                try:
                    result = subprocess.run(
                        [executable, option, mountpoint],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                        timeout=2,
                    )
                except subprocess.TimeoutExpired:
                    continue
                if result.returncode == 0:
                    os._exit(130)
        os._exit(130)

    interrupt_thread = threading.Thread(target=wait_for_interrupt, daemon=True)
    interrupt_thread.start()
    try:
        fuse_app.main()
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous_signal_mask)


if __name__ == "__main__":
    try:
        main()
    except FuseError as detail:
        print(detail)
