#!/bin/sh

RM="`which rm` -vrf"
MKDIR="`which mkdir` -p"

USER=$2

PKG="wikipediafs-$1"
TAR_PKG="$PKG.tar.gz"
ZIP_PKG="$PKG.zip"
TMP_DIR="/tmp/$PKG"

# echo "Creating temporary directory..."
# rm $TMP_DIR
# $MKDIR $TMP_DIR
# cp -r * $TMP_DIR
# cd $TMP_DIR

doc: doc/mount.wikipediafs.1.gz doc/mount.wikipediafs.html

doc/mount.wikipediafs.1.gz: doc/mount.wikipediafs.md md2rst.py
	python3 md2rst.py doc/mount.wikipediafs.md doc/mount.wikipediafs.rst
	rst2man doc/mount.wikipediafs.rst doc/mount.wikipediafs.1
	gzip -9 doc/mount.wikipediafs.1
	rm doc/mount.wikipediafs.rst

doc/mount.wikipediafs.html: doc/mount.wikipediafs.md
	markdown-it doc/mount.wikipediafs.md > doc/mount.wikipediafs.html

install: site/*.html site/*.png doc/mount.wikipediafs.html README
	cp README README.txt
	scp site/*.html site/*.png doc/mount.wikipediafs.html README.txt \
		$USER@shell.sourceforge.net:/home/groups/w/wi/wikipediafs/htdocs/
	rm README.txt

clean:
	rm `find . -name "*.pyc" -or -name ".*" -or -name "*~" -or -name "*.orig"`
	rm make_release.sh
	rm site/

bump_version:
	echo "VERSION = '"$1"'" > src/wikipediafs/version.py
	echo $1 > VERSION

wikipediafs.tar.gz:
	rm wikipediafs*.tar.gz
	tar -czf wikipediafs-%(version) wikipediafs-%(version)
