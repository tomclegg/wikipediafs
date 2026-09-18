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
import os, os.path
from wikipediafs.config import Config, get_xdg_config_dir, get_legacy_config_dir


# Get XDG state directory for logs
def get_xdg_state_dir():
    """Get XDG state directory for WikipediaFS"""
    xdg_state_home = os.environ.get(
        "XDG_STATE_HOME", os.path.expanduser("~/.local/state")
    )
    return os.path.join(xdg_state_home, "wikipediafs")


# Try XDG state location first, then fallback to legacy config dir for logs
xdg_state_file = os.path.join(get_xdg_state_dir(), "wikipediafs.log")
legacy_log_file = os.path.join(get_legacy_config_dir(), "wikipediafs.log")

# Determine which log file to use
if os.path.exists(xdg_state_file):
    conf_dir = get_xdg_state_dir()
    file = xdg_state_file
elif os.path.exists(legacy_log_file):
    conf_dir = get_legacy_config_dir()
    file = legacy_log_file
else:
    # Use XDG state location by default
    conf_dir = get_xdg_state_dir()
    file = xdg_state_file

# Create log directory if needed
if not os.path.exists(conf_dir):
    os.makedirs(conf_dir, 0o700)

LOGGER = logging.getLogger("wikipediafs")
hdlr = logging.FileHandler(file)
formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
hdlr.setFormatter(formatter)
LOGGER.addHandler(hdlr)

config = Config()

LOGGER.info("config.debug_mode = %s", config.debug_mode)
if config.debug_mode:
    LOGGER.setLevel(logging.DEBUG)
else:
    LOGGER.setLevel(logging.INFO)

# LOGGER.debug('A debug message')
# LOGGER.info('Some information')
# LOGGER.warning('A shot across the bows')
# LOGGER.error('error...')


def printlog(loggerobj, logtype, logmsg):
    if loggerobj:
        getattr(loggerobj, logtype)(logmsg)
