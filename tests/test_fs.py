from wikipediafs.cli import WikipediaFuse
from wikipediafs.fs import FuseOSError, WikipediaFSOperations
import unittest
import stat
import errno
import os

try:
    import fuse

    FUSE_AVAILABLE = True
except ImportError:
    FUSE_AVAILABLE = False


class Hello:
    def __init__(self):
        self.hello_file_content = "Hello world, MetaDir powa !"
        self.write_count = 0

    def contents(self, path):
        if path == "/":
            return ["hello_dir", "hello_file"]
        else:
            return []

    def is_directory(self, path):
        if path == "/hello_dir" or path == "/":
            return True
        else:
            return False

    def is_file(self, path):
        if path == "/hello_file":
            return True
        else:
            return False

    def size(self, path):
        if path == "/hello_file":
            return len(self.hello_file_content)
        else:
            return 0

    def mode(self, path):
        return 0o755

    def mtime(self, path):
        return 0

    def read_file(self, path):
        if path == "/hello_file":
            return self.hello_file_content
        else:
            return None

    def write_to(self, path, txt):
        if path == "/hello_file":
            self.hello_file_content = txt
            self.write_count += 1
        return True


@unittest.skipUnless(FUSE_AVAILABLE, "fuse module not available")
class TestFS(unittest.TestCase):
    def test_fs(self):
        fs = WikipediaFSOperations()
        fs.set_root(Hello())

        self.assertEqual(fs.getattr("/")["st_mode"], stat.S_IFDIR | 0o755)
        self.assertEqual(len(fs.readdir("/", 0)), 4)
        self.assertEqual(fs.getattr("/hello_file")["st_mode"], stat.S_IFREG | 0o755)

        fh = fs.open("/hello_file", os.O_RDONLY)
        self.assertEqual(
            fs.getattr("/hello_file")["st_size"],
            len(b"Hello world, MetaDir powa !"),
        )
        self.assertEqual(
            fs.read("/hello_file", 100, 0, fh), b"Hello world, MetaDir powa !"
        )
        fs.release("/hello_file", fh)

        fh = fs.open("/hello_file", os.O_WRONLY)
        fs.write("/hello_file", b"New string", 0, fh)
        fs.fsync("/hello_file", False, fh)
        fs.flush("/hello_file", fh)
        fs.release("/hello_file", fh)
        self.assertEqual(fs.get_dir("/hello_file").write_count, 1)

        fh = fs.open("/hello_file", os.O_RDONLY)
        self.assertEqual(
            fs.read("/hello_file", 100, 0, fh), b"New stringd, MetaDir powa !"
        )
        fs.release("/hello_file", fh)

        with self.assertRaises(FuseOSError) as cm:
            fs.mkdir("/new_dir", 0o755)
        self.assertEqual(cm.exception.errno, errno.EACCES)

    def test_python_fuse_create_signature(self):
        operations = WikipediaFSOperations()
        operations.set_root(Hello())
        fuse_app = WikipediaFuse(operations)

        self.assertEqual(fuse_app.create("/new_file", 0o644, 0), 0)
        self.assertIn("/new_file", operations.files)
