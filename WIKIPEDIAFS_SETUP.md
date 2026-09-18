# WikipediaFS setup

This document covers a local setup for WikipediaFS on a Linux system using
`python-fuse` and `libfuse`.

## Requirements

- Python 3
- `libfuse` 2.x, tested with 2.9.9
- `python-fuse`, tested with version 1.0.9
- `mwclient`
- A loaded FUSE kernel module and access to `/dev/fuse`

On openSUSE, install the system packages with:

```bash
sudo zypper install fuse python3-fuse python3-mwclient
```

Package names can differ between distributions. The Python module supplied by
`python-fuse` is imported as `fuse`.

Check the Python dependencies with:

```bash
python3 -c 'import fuse, mwclient; print("dependencies are available")'
```

If the filesystem test is skipped, check that the `fuse` module is available
in the same Python environment used to run the tests.

## Configuration

WikipediaFS reads its configuration from:

```text
~/.config/wikipediafs/config.xml
```

Create the directory and copy a configuration file there:

```bash
mkdir -p ~/.config/wikipediafs
cp /path/to/config.xml ~/.config/wikipediafs/config.xml
chmod 600 ~/.config/wikipediafs/config.xml
```

A minimal read-only site entry looks like this:

```xml
<site>
    <dirname>wikipedia-en</dirname>
    <host>en.wikipedia.org</host>
    <basename>/w/index.php</basename>
    <https />
</site>
```

For a private wiki, replace `host` and `basename` with the values used by that
wiki. Do not commit a configuration file containing passwords, OAuth client
secrets, access tokens, or other private credentials.

For editing, configure authentication using credentials supported by the
installation. Keep those credentials in the user-owned configuration file and
make sure its permissions are restrictive:

```xml
<site>
    <dirname>wikisource-cs</dirname>
    <host>cs.wikisource.org</host>
    <basename>/w/index.php</basename>
    <username>YOUR_USERNAME</username>
    <password>YOUR_PASSWORD</password>
</site>
```

OAuth2 credentials are configured by the application and should be supplied
through a private local configuration mechanism if that setup is changed. Do
not paste client secrets or access tokens into source files, documentation,
bug reports, or logs.

## Mounting a site

Create a mount point and mount the configured site. The final path component
must match the site's `dirname` value:

```bash
mkdir -p ~/mnt/wikipediafs
wikipediafs ~/mnt/wikipediafs/wikisource-cs
```

The filesystem exposes articles as files with a `.mw` suffix. Create virtual
directories before accessing a MediaWiki title containing `/`:

```bash
mkdir -p ~/mnt/wikipediafs/wikisource-cs/Ottův_slovník_naučný
less ~/mnt/wikipediafs/wikisource-cs/Ottův_slovník_naučný/Benešovici.mw
```

The `.mw` suffix distinguishes an article from a virtual directory and is not
part of the MediaWiki article title.

Use a text editor to write changes when the configured account has edit
permissions:

```bash
vim ~/mnt/wikipediafs/wikisource-cs/Ottův_slovník_naučný/Benešovici.mw
```

Unmount the filesystem with:

```bash
fusermount -u ~/mnt/wikipediafs/wikisource-cs
```

Use `fusermount3` instead when that is the command provided by the system.

## Running tests

Install the development dependencies, including `pytest`, then run only the
repository test directory:

```bash
python3 -m pytest -q tests
```

The standalone `test_*.py` files in the project root, if present, are manual
network diagnostic scripts and should not be included in the normal test run.

## Troubleshooting

- **`No module named fuse`:** install `python3-fuse` and verify that the test
  and application use the same Python interpreter.
- **`/dev/fuse` is missing:** load the kernel module with `sudo modprobe fuse`
  and check the system's FUSE permissions.
- **The site is not found:** ensure the mount directory's final component
  exactly matches `dirname` in `config.xml`.
- **Authentication fails:** check the wiki hostname, account permissions, and
  credentials in the private configuration file. Avoid putting authentication
  data in logs while diagnosing the problem.
