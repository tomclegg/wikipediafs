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

import re, os, time
import urllib.parse
import mwclient

import wikipediafs

class Article:
    """
    Gets and sets an article.
    """

    def __init__(
                 self,
                 name,
                 host,
                 basename,
                 https=False,
                 port=None,
                 httpauth_username=None,
                 httpauth_password=None,
                 consumer_token=None,
                 consumer_secret=None,
                 access_token=None,
                 access_secret=None,
                 cache_time = 30,
                 # logger is passed as an argument so that Article remains
                 # an independant class
                 logger = None,
                 # Not actually needed, just here for compatibility
                 dirname=None,
                 domain=None,
                 username=None,
                 password=None,
                 ):

        # Mediawiki replaces spaces with underscores
        # because an URL cannot contain spaces
        self.name = name.replace(" ", "_")
        self.host = host
        self.basename = basename
        self.https = https
        self.port = port
        self.httpauth_username = httpauth_username
        self.httpauth_password = httpauth_password
        self.consumer_token = consumer_token
        self.consumer_secret = consumer_secret
        self.access_token = access_token
        self.access_secret = access_secret
        self.cache_time = cache_time
        self.logger = logger
        self.__site = None

        self.content = ""
        self.textarea = False
        self.wpEdittime = 0
        self.wpStarttime = 0
        self.wpEditToken = None
        self.last_get = 0

        # url patterns
        title = urllib.parse.urlencode({"title" : self.name})

        self.edit_page = "%s?%s&action=edit" % \
                            (self.basename, title)
                            # basename must include a leading /

        self.submit_page = "%s?%s&action=submit" % \
                            (self.basename, title)

    def start_input(self,attrs):
        """
        Called when an input is entered.
        """
        # To set an article, we need to now its wpEdittime first.

        if len(attrs) == 3 and attrs[2][1] == "wpEdittime":
            self.wpEdittime = attrs[1][1]
        elif len(attrs) == 3 and attrs[2][1] == "wpEditToken":
            self.wpEditToken = attrs[1][1]
        elif len(attrs) == 3 and attrs[2][1] == "wpStarttime":
            self.wpStarttime = attrs[1][1]

    @property
    def site(self):
        if self.__site is None:
            user_agent = f'wikipediafs/{wikipediafs.__version__} ({wikipediafs.__maintainer__})'
            if self.consumer_token and self.consumer_secret and self.access_token and self.access_secret:
                self.__site = mwclient.Site(
                    self.host,
                    clients_useragent=user_agent,
                    consumer_token=self.consumer_token,
                    consumer_secret=self.consumer_secret,
                    access_token=self.access_token,
                    access_secret=self.access_secret
                )
            else:
                self.__site = mwclient.Site(self.host, clients_useragent=user_agent)
                if self.httpauth_username and self.httpauth_password:
                    self.__site.clientlogin(username=self.httpauth_username, password=self.httpauth_password)

        return self.__site

    def get(self):
        """
        Gets the wiki content (not the whole html page).
        """

        # Do not get article if cache is still ok
        if int(time.time()) - self.last_get > self.cache_time:
            page = self.site.pages[self.edit_page]
            self.logger.info("HTTP GET %s" % page)

            self.last_get = int(time.time())

            self.content = page.text()

            self.logger.debug("post-GET wpStarttime: '%s', wpEdittime: '%s', time diff: %d\n", self.wpEdittime, self.wpStarttime, int(time.time()) - self.last_get)
        else:
            if self.logger:
                self.logger.debug("Get %s from cache" % self.name)

        # This allows to quickly now from the fs is the article is empty
        self.is_empty = len(self.content.strip()) == 0
        
        return self.content


    def set(self, text):
        if text == self.content:
            return True # useless to continue further...

        # FIXME I don’t know how to get summary/commit message, when we are not interactive
        # Looking for a [[Summary:*]]
        regexp = r'((\[\[)((s|S)ummary:)(.*)(\]\])(( )*\n)?)'
        summary = re.search(regexp, text)
        if summary is not None:
            wpSummary = summary.group(5)
            text = text.replace(summary.group(1), '')
        else:
            wpSummary = " "

        page = self.site.pages[self.edit_page]
        response = page.edit(text, wpSummary)

        # forces the article to be get next time
        # (wpEdittime and wpStarttime need to be updated)
        self.last_get = 0

        # This allows to quickly now from the fs is the article is empty
        if len(self.content.strip()) == 0:
            self.is_empty = True
        else:
            self.is_empty = False

        # Did the write actually succeed?
        if response['result'] == 'Success':
            return True
        else:
            self.logger.debug("article.set: Returning false.\n")
            return False
