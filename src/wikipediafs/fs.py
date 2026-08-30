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
import stat
import errno
import time
from io import BytesIO

try:
    from fuse import Operations, FuseOSError
except ImportError:
    # Make it possible to run tests without fuse
    class Operations(object):
        pass

    class FuseOSError(OSError):
        def __init__(self, errno):
            super().__init__(errno, os.strerror(errno))


from wikipediafs.logger import LOGGER


class WikipediaFSOperations(Operations):
    """
    This class implements the FUSE operations for WikipediaFS.
    """

    READ = 0
    WRITE = 1

    def __init__(self):
        self.dirs = {}
        self.open_mode = None
        self.files = {}
        self.dirty_files = set()
        self.fd = 0

    def set_dir(self, path, directory):
        self.dirs[path] = directory

    def set_root(self, directory):
        self.set_dir("/", directory)

    def get_dir(self, path):
        # Selects fs object on which we will call is_file, is_directory,
        # contents, etc
        dirname = os.path.dirname(path)

        if path == "/" and "/" not in self.dirs:
            raise FuseOSError(errno.ENOENT)
        elif dirname in self.dirs:
            return self.dirs[dirname]
        else:
            return self.get_dir(dirname)

    def get_file_buf(self, path):
        if path not in self.files:
            self.files[path] = BytesIO()
        return self.files[path]

    def remove_file_buf(self, path):
        if path in self.files:
            self.files.pop(path)
        self.dirty_files.discard(path)

    def has_file_buf(self, path):
        return path in self.files

    def is_valid_file(self, path):
        name = os.path.basename(path)
        if len(name) > 0:
            if name.startswith("."):  # hidden file
                return False
            elif name.endswith(".swp"):  # vi swap file
                return False
            elif name.endswith("~"):  # swap file too
                return False
            elif (
                name.startswith("#") or name.startswith("s.") or name.startswith("p.")
            ):  # emacs
                return False
            else:
                return True
        else:
            return True

    def getattr(self, path, fh=None):
        LOGGER.debug("getattr %s" % path)

        d = self.get_dir(path)
        st = dict(st_uid=os.getuid(), st_gid=os.getgid())

        if path in self.files:
            st["st_mode"] = stat.S_IFREG | 0o666
            st["st_nlink"] = 1
            st["st_size"] = len(self.files[path].getvalue())
        elif not self.is_valid_file(path):
            raise FuseOSError(errno.ENOENT)
        elif d.is_directory(path):
            st["st_mode"] = stat.S_IFDIR | d.mode(path)
            st["st_nlink"] = 2
        elif d.is_file(path):
            st["st_mode"] = stat.S_IFREG | d.mode(path)
            st["st_nlink"] = 1
            st["st_size"] = d.size(path)
            st["st_mtime"] = d.mtime(path)
        else:
            raise FuseOSError(errno.ENOENT)
        return st

    def readdir(self, path, fh):
        LOGGER.debug("readdir %s" % path)

        if path == "/":
            d = self.get_dir(path)
        else:
            d = self.get_dir(path + "/")

        dirs = d.contents(path)

        if dirs is None:
            dirs = []

        return [".", ".."] + [r for r in dirs]

    def mknod(self, path, mode, dev):
        LOGGER.debug("mknod %s %d %s" % (path, mode, dev))
        return 0

    def create(self, path, mode):
        LOGGER.debug("create %s %d" % (path, mode))

        if self.is_valid_file(path):
            d = self.get_dir(path)
            if hasattr(d, "is_valid_file") and not d.is_valid_file(path):
                raise FuseOSError(errno.EACCES)
        else:
            raise FuseOSError(errno.EACCES)

        self.get_file_buf(path)
        self.fd += 1
        return self.fd

    def truncate(self, path, length, fh=None):
        LOGGER.debug("truncate %s %d" % (path, length))

        buf = self.get_file_buf(path)

        if self.is_valid_file(path):
            d = self.get_dir(path)
            text = d.read_file(path)
            buf.write(text.encode("utf-8"))

        buf.truncate(length)
        self.dirty_files.add(path)

    def open(self, path, flags):
        LOGGER.debug("open %s %d" % (path, flags))

        if path not in self.files:
            if self.is_valid_file(path):
                buf = self.get_file_buf(path)
                d = self.get_dir(path)
                text = d.read_file(path)
                buf.write(text.encode("utf-8"))
        self.fd += 1
        return self.fd

    def read(self, path, size, offset, fh):
        LOGGER.debug("read %s %d %d" % (path, size, offset))

        self.open_mode = self.READ

        buf = self.get_file_buf(path)

        buf.seek(offset)
        return buf.read(size)

    def write(self, path, data, offset, fh):
        LOGGER.debug("write %s [...] %d" % (path, offset))

        self.open_mode = self.WRITE

        buf = self.get_file_buf(path)

        if isinstance(data, str):
            data = data.encode("utf-8")
        buf.seek(offset)
        buf.write(data)
        self.dirty_files.add(path)
        return len(data)

    def fsync(self, path, datasync, fh):
        LOGGER.info("Fsync %s %s" % (path, datasync))
        return self.flush(path, fh)

    def _commit(self, path):
        if path not in self.dirty_files or not self.is_valid_file(path):
            return

        # A single close can call fsync, flush, and release. Mark the buffer
        # clean before submitting it so a failed edit is not retried by every
        # callback in that sequence.
        self.dirty_files.discard(path)
        buf = self.get_file_buf(path)
        directory = self.get_dir(path)
        success = directory.write_to(path, buf.getvalue().decode("utf-8"))
        if not success:
            raise FuseOSError(errno.EIO)

    def flush(self, path, fh):
        LOGGER.debug("flush %s" % path)
        self._commit(path)
        return 0

    def release(self, path, fh):
        LOGGER.debug("release %s" % path)
        self._commit(path)

        if self.is_valid_file(path):
            self.remove_file_buf(path)

        self.open_mode = None
        return 0

    def mkdir(self, path, mode):
        LOGGER.debug("mkdir %s %x" % (path, mode))
        d = self.get_dir(path)

        if not hasattr(d, "mkdir"):
            raise FuseOSError(errno.EACCES)
        else:
            res = d.mkdir(path)
            if not res:
                raise FuseOSError(errno.EACCES)
        return 0

    def unlink(self, path):
        LOGGER.debug("unlink %s" % path)
        d = self.get_dir(path)

        self.remove_file_buf(path)

        if self.is_valid_file(path):
            if not hasattr(d, "unlink"):
                raise FuseOSError(errno.EACCES)
            else:
                res = d.unlink(path)
                if not res:
                    raise FuseOSError(errno.EACCES)
        return 0

    def rmdir(self, path):
        LOGGER.debug("rmdir %s" % path)
        d = self.get_dir(path)

        if not hasattr(d, "rmdir"):
            raise FuseOSError(errno.EACCES)
        else:
            res = d.rmdir(path)
            if not res:
                raise FuseOSError(errno.EACCES)
        return 0

    def rename(self, old, new):
        LOGGER.debug("rename %s %s" % (old, new))
        d = self.get_dir(old)

        if self.is_valid_file(old) and d.is_file(old):
            if not self.is_valid_file(new):
                buf = self.get_file_buf(new)
                buf.write(d.read_file(old).encode("utf-8"))
            else:
                pass
        elif not self.is_valid_file(old):
            if self.is_valid_file(new) and d.is_file(new):
                buf = self.get_file_buf(old)
                ret = d.write_to(new, buf.getvalue().decode("utf-8"))
                self.open_mode = None
                self.remove_file_buf(old)
                if not ret:
                    raise FuseOSError(errno.EIO)
            else:
                pass
        return 0

    def utime(self, path, times):
        LOGGER.debug("utime %s %s" % (path, times))
        d = self.get_dir(path)

        if not hasattr(d, "utime"):
            raise FuseOSError(errno.ENOSYS)
        else:
            return d.utime(path, times)

    def chmod(self, path, mode):
        LOGGER.debug("chmod %s %s" % (path, mode))
        return 0

    def chown(self, path, uid, gid):
        LOGGER.debug("chown %s %s %s" % (path, uid, gid))
        return 0
