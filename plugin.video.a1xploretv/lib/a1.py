# -*- coding: utf-8 -*-
"""A1 Xplore TV REST + GraphQL client."""
import json
import socket
import time

import requests

from .i18n import localized
from . import operators
from .util import log, read_query

SESSION_ERROR = "0x02000000"
CONCURRENCY_ERROR = "0x02000704"

DEVICE_NOT_FOUND = ("errClDevNotFound", "errHoushNotEnabled")
TOKEN_ERRORS = ("errExpiredSecToken", "errSecTokenCustom")

# Old releases wrote this static name. Treat it as "use the automatic name".
LEGACY_DEVICE_NAME = "Kodi A1 PVR"


def _local_ip():
    """Best-effort non-loopback IPv4 address of this machine."""
    candidates = []
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            # No packet is sent; this only selects the outgoing interface.
            sock.connect(("8.8.8.8", 80))
            candidates.append(sock.getsockname()[0])
        finally:
            sock.close()
    except OSError:
        pass
    try:
        candidates.append(socket.gethostbyname(socket.gethostname()))
    except OSError:
        pass
    for address in candidates:
        if address and not address.startswith("127."):
            return address
    return ""


def default_device_name():
    """Return ``KodiPVR (<hostname>)``, falling back to the local IP."""
    try:
        hostname = socket.gethostname().strip()
    except OSError:
        hostname = ""
    if hostname and hostname.lower() not in ("localhost", "localhost.localdomain"):
        return "KodiPVR (%s)" % hostname[:60]
    address = _local_ip()
    if address:
        return "KodiPVR (%s)" % address
    return "KodiPVR"


class A1Error(Exception):
    def __init__(self, message, code=None, debug=None):
        super(A1Error, self).__init__(message)
        self.code = code
        self.debug = debug


class A1Client:
    def __init__(self, settings, state):
        self.settings = settings
        self.state = state
        self.operator = operators.get_operator(settings)
        self.operator_config = operators.OPERATORS[self.operator]
        self.session = requests.Session()
        service = self.operator_config.get("service", "go")
        ua_setting = "user_agent_tv" if service == "tv" else "user_agent_go"
        headers = {"Accept": "application/json"}
        headers.update(operators.user_agent_headers(
            self.operator, self.settings.get(ua_setting)
        ))
        self.session.headers.update(headers)
        self._load_cookies()

    # ------------------------------------------------------------------ auth

    def _headers(self):
        return {
            "SDSEVO_USER_ID": str(self.state.get("user_id", "")),
            "SDSEVO_DEVICE_ID": str(self.state.get("device_id", "")),
            "SDSEVO_SESSION_ID": str(self.state.get("session_id", "")),
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _save_cookies(self):
        """Persist A1 cookies so the service process can send the heartbeat.

        The heartbeat endpoint requires the cookies set by Login and playChannel
        (``webfw-1-auth`` and ``BearerToken``). The plugin logs in and plays in
        another process, so they have to travel through the operator state file.
        """
        stored = self.state.get("auth_cookies")
        cookies = dict(stored) if isinstance(stored, dict) else {}
        for cookie in self.session.cookies:
            if (cookie.domain or "").lstrip(".").endswith(self.operator_config["cookie_suffix"]):
                cookies[cookie.name] = cookie.value
        if cookies and cookies != stored:
            self.state.set("auth_cookies", cookies)

    def _load_cookies(self):
        cookies = self.state.get("auth_cookies")
        if not isinstance(cookies, dict):
            return
        for name, value in cookies.items():
            self.session.cookies.set(
                str(name), str(value),
                domain=self.operator_config["cookie_domain"], path="/",
            )

    def _has_login_cookie(self):
        cookies = self.state.get("auth_cookies")
        if not isinstance(cookies, dict):
            return False
        # playChannel adds BearerToken; Login adds the auth cookie. A state
        # file first written by an older release only has the token fields.
        return any(name != "BearerToken" for name in cookies)

    def _rest(self, action, params, method="POST"):
        self._load_cookies()
        url = self.operator_config["auth_base"] + "/" + action
        headers = {"Content-Type": "application/json"}
        if method == "GET":
            response = self.session.get(url, params=params, headers=headers, timeout=30)
        else:
            response = self.session.post(url, params=params, data=b"", headers=headers, timeout=30)
        try:
            payload = response.json()
        except ValueError:
            raise A1Error("A1 returned a non-JSON response (%s)" % response.status_code)
        if isinstance(payload, dict) and payload.get("error_code"):
            raise A1Error(
                payload.get("message") or payload.get("error_code"),
                payload.get("error_code"),
                payload.get("category"),
            )
        return payload

    def login(self, device_id):
        params = {
            "devId": device_id,
            "user": self.settings.get("username"),
            "pwd": self.settings.get("password"),
            "rqT": "true",
        }
        if self.operator_config.get("login_refresh"):
            params["refr"] = "true"
        payload = self._rest("Login", params)
        timeout = int(time.time()) + int(payload.get("exp_period") or 1800000) // 1000
        self.state.update({
            "user_id": str(payload.get("user_id")),
            "session_id": payload.get("token"),
            "timeout": timeout,
        })
        if payload.get("device_id"):
            self.state.set("device_id", payload["device_id"])
        self._save_cookies()
        log("logged in as user %s, device %s" % (self.state.get("user_id"), self.state.get("device_id")))
        return payload

    def _register_device(self):
        name = (self.settings.get("device_name") or "").strip()
        if not name or name == LEGACY_DEVICE_NAME:
            name = default_device_name()
        log("registering new A1 device %s as %s" % (self.state.get("device_id"), name))
        params = {
            "devId": "",
            "user": self.settings.get("username"),
            "pwd": self.settings.get("password"),
            "rqT": "true",
        }
        if self.operator_config.get("login_refresh"):
            params["refr"] = "false"
        registration = self._rest("Login", params)
        self.state.update({
            "user_id": str(registration.get("user_id")),
            "session_id": registration.get("token"),
            "timeout": int(time.time()) + 1800,
        })
        device_id = self.state.get("device_id")
        query = read_query("createDevice.graphql")
        result = self._gql_raw(query, {"input": {
            "clientGeneratedDeviceId": device_id,
            "deviceType": operators.device_type(
                self.operator, self.settings.get("device_type")
            ),
            "name": name,
        }})
        created = (result.get("data") or {}).get("createDevice") or {}
        if not created.get("success"):
            raise A1Error(localized(30301))
        try:
            self._gql_raw(read_query("logout.graphql"), None)
        except A1Error:
            pass
        self.state.clear_session()
        self.login(device_id)

    def ensure_session(self):
        username = self.settings.get("username")
        password = self.settings.get("password")
        if not username or not password:
            raise A1Error(localized(30300))

        device_id = self.state.get("device_id")
        if not device_id:
            device_id = operators.new_device_id(self.operator)
            self.state.set("device_id", device_id)

        if self.state.get("session_id") and self.state.get("user_id"):
            timeout = int(self.state.get("timeout") or 0)
            if timeout > int(time.time()):
                if self._has_login_cookie():
                    return
                # The heartbeat runs in the service process and needs the
                # Login cookie, not just the SDS token.
                log("A1 login cookies are missing; logging in again")
            else:
                try:
                    self.keep_alive()
                    if self._has_login_cookie():
                        return
                    log("A1 login cookies are missing; logging in again")
                except A1Error as exc:
                    log("session refresh failed: %s" % exc)
                    self.state.clear_session()

        try:
            self.login(device_id)
        except A1Error as exc:
            if exc.code in DEVICE_NOT_FOUND or exc.code in TOKEN_ERRORS:
                self._register_device()
            else:
                raise

    def keep_alive(self):
        if not self.state.get("session_id"):
            raise A1Error("No session")
        result = self._gql_raw(read_query("keepAlive.graphql"), None)
        timeout = ((result.get("data") or {}).get("keepSessionAlive") or {}).get("sessionTimeout")
        if not timeout:
            raise A1Error("A1 did not return a session timeout")
        self.state.set("timeout", int(time.time()) + int(timeout))
        self._save_cookies()
        log("session keep-alive: %ss" % timeout)

    # --------------------------------------------------------------- graphql

    def _gql_raw(self, query, variables=None):
        # The service process is long-lived; pick up cookies another process
        # obtained from Login or playChannel before every request.
        self._load_cookies()
        headers = self._headers()
        body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
        response = self.session.post(
            self.operator_config["graphql_url"], data=body, headers=headers, timeout=90
        )
        try:
            payload = response.json()
        except ValueError:
            raise A1Error("A1 GraphQL returned a non-JSON response (%s)" % response.status_code)
        errors = payload.get("errors") or []
        if errors:
            first = errors[0]
            raise A1Error(
                first.get("message") or "A1 GraphQL error",
                first.get("errorCode"),
                first.get("debugMessage"),
            )
        return payload

    def graphql(self, query, variables=None, retry=True):
        self.ensure_session()
        try:
            return self._gql_raw(query, variables)
        except A1Error as exc:
            if retry and exc.code == SESSION_ERROR:
                log("A1 session rejected; logging in again")
                self.state.clear_session()
                self.ensure_session()
                return self._gql_raw(query, variables)
            raise

    # --------------------------------------------------------------- content

    def get_profile_id(self):
        profile_id = self.state.get("profile_id")
        if profile_id:
            return str(profile_id)
        query = read_query("getSetupSteps.graphql")
        result = self.graphql(query)
        items = (((result.get("data") or {}).get("me") or {}).get("household") or {}).get("profiles", {}).get("items") or []
        if not items:
            raise A1Error(localized(30304))
        profile_id = str(items[0]["id"])
        self.state.set("profile_id", profile_id)
        log("using A1 profile %s" % profile_id)
        return profile_id

    def get_channel_list_id(self):
        channel_list_id = self.state.get("channel_list_id")
        if channel_list_id:
            return str(channel_list_id)
        try:
            if self.operator_config.get("profile_channel_list"):
                profile_id = self.get_profile_id()
                result = self.graphql(
                    read_query("getInitialChannelList.graphql"),
                    {"profileId": profile_id},
                )
            else:
                result = self.graphql(read_query("getInitialChannelLists.graphql"))
            channel_list_id = ((result.get("data") or {}).get("initialChannelList") or {}).get("id")
        except A1Error as exc:
            log("initialChannelList failed: %s" % exc)
            channel_list_id = None
        fallback = self.operator_config.get("channel_list_fallback")
        if not channel_list_id and not fallback:
            raise A1Error(localized(30305))
        channel_list_id = str(channel_list_id or fallback)
        self.state.set("channel_list_id", channel_list_id)
        return channel_list_id

    def _logo_flavour(self):
        """White logos for dark skins (default) or A1's black originals."""
        return "INVERTED" if self.settings.get_bool("logo_white", True) else "NORMAL"

    def get_channels(self):
        channel_list_id = self.get_channel_list_id()
        query = read_query("channelList.graphql")
        channels = []
        after = None
        for _ in range(20):
            variables = {
                "channelListId": channel_list_id,
                "first": 1000,
                "after": after,
                "logoWidth": 180,
                "logoHeight": 80,
                "logoFlavour": self._logo_flavour(),
            }
            result = self.graphql(query, variables)
            connection = (((result.get("data") or {}).get("channelList") or {}).get("channels") or {})
            for edge in connection.get("edges") or []:
                node = edge.get("node")
                if node:
                    channels.append(node)
            page = connection.get("pageInfo") or {}
            if not page.get("hasNextPage") or not page.get("endCursor"):
                break
            after = page["endCursor"]
        log("A1 returned %d channels" % len(channels))
        return channels

    def get_guide(self, channel_id, start_date, days):
        query = read_query("channelGuide.graphql")
        variables = {
            "channelId": str(channel_id),
            "channelLogoFlavour": self._logo_flavour(),
            "channelLogoHeight": 80,
            "channelLogoWidth": 280,
            "startDate": start_date.isoformat().replace("+00:00", "Z"),
            "thumbnailHeight": 280,
            "timeslotDurations": [86400] * int(days),
            "shortDescriptionMaxLength": 500,
            "backgroundHeight": 780,
            "backgroundWidth": 1920,
        }
        result = self.graphql(query, variables)
        channel = (result.get("data") or {}).get("channel") or {}
        events = []
        seen = set()
        blocks = channel.get("events") or []
        if isinstance(blocks, dict):
            blocks = [blocks]
        for block in blocks:
            if not isinstance(block, dict):
                continue
            for item in block.get("items") or []:
                event_id = str(item.get("id") or "")
                if event_id and event_id not in seen:
                    seen.add(event_id)
                    events.append(item)
        return channel, events

    # -------------------------------------------------------------- playback

    def _stop_previous(self):
        """Stop the stored playback session (best effort) and return its id."""
        if not self.settings.get_bool("stop_previous_session", True):
            return None
        session_id = self.state.get("playback_session_id")
        if not session_id:
            return None
        self.stop_playback(session_id)
        return str(session_id)

    def _play(self, query_name, payload, retry=True, previous=None):
        self.ensure_session()
        query = read_query(query_name)
        try:
            result = self._gql_raw(query, payload)
        except A1Error as exc:
            if retry and exc.code == SESSION_ERROR:
                self.state.clear_session()
                self.ensure_session()
                return self._play(query_name, payload, retry=False, previous=previous)
            if retry and exc.code == CONCURRENCY_ERROR:
                if previous:
                    log("A1 concurrent session limit hit; stopping previous session")
                    self.stop_playback(previous)
                    return self._play(query_name, payload, retry=False, previous=None)
                log("A1 concurrent session limit hit; no stored session to release")
            raise
        return result

    def play_channel(self, channel_id):
        previous = self._stop_previous()
        result = self._play("playChannel.graphql", {
            "input": {"channelId": str(channel_id), "replaceSessionId": None}
        }, previous=previous)
        info = (((result.get("data") or {}).get("playChannel") or {}).get("playbackInfo"))
        if not info:
            raise A1Error(localized(30302) % channel_id)
        self._remember_playback(info, "live", channel_id)
        return info

    def catchup_event(self, event_id):
        previous = self._stop_previous()
        payload = {
            "input": {"eventId": str(event_id), "replaceSessionId": None}
        }
        try:
            result = self._play("catchupEvent.graphql", payload, previous=previous)
            info = ((result.get("data") or {}).get("catchupEvent") or {}).get("playbackInfo")
        except A1Error as exc:
            if not self.operator_config.get("restart_fallback"):
                raise
            log("catchupEvent failed (%s); trying restartEvent" % exc)
            result = self._play("restartEvent.graphql", payload)
            info = ((result.get("data") or {}).get("restartEvent") or {}).get("playbackInfo")
        if not info:
            raise A1Error(localized(30303) % event_id)
        self._remember_playback(info, "catchup", event_id)
        return info

    def _remember_playback(self, info, kind, item_id=None):
        heartbeat = info.get("heartbeat") or {}
        start_offset = 0
        if kind == "catchup":
            start_offset = int(((info.get("event") or {}).get("startOverTVBeforeTime")) or 0)
        self.state.update({
            "playback_session_id": info.get("sessionId"),
            "playback_heartbeat_url": heartbeat.get("url"),
            "playback_heartbeat_interval": int(heartbeat.get("interval") or 240),
            "playback_heartbeat_include_auth": bool(heartbeat.get("includeAuthHeaders")),
            "playback_started": int(time.time()),
            "playback_last_heartbeat": 0,
            "playback_heartbeat_failures": 0,
            "playback_kind": kind,
            "playback_start_offset": start_offset,
        })
        self._save_cookies()
        log("started %s playback session %s for %s" % (kind, info.get("sessionId"), item_id))

    def stop_playback(self, session_id=None):
        session_id = session_id or self.state.get("playback_session_id")
        if not session_id:
            return
        try:
            result = self.graphql(read_query("stopPlayback.graphql"), {"input": {"sessionId": str(session_id)}})
            stopped = ((result.get("data") or {}).get("stopPlayback") or {}).get("success")
            if stopped is False:
                log("stopPlayback reported failure for session %s" % session_id)
            else:
                log("stopped playback session %s" % session_id)
        except A1Error as exc:
            log("stopPlayback failed (ignored): %s" % exc)
        finally:
            if str(session_id) == str(self.state.get("playback_session_id")):
                self.state.clear_playback()

    def heartbeat(self):
        url = self.state.get("playback_heartbeat_url")
        if not url:
            return False
        self._load_cookies()
        try:
            response = self.session.get(url, headers=self._headers(), timeout=20)
            ok = response.status_code < 400
            if ok:
                self.state.set("playback_last_heartbeat", int(time.time()))
            return ok
        except Exception as exc:
            log("heartbeat failed: %s" % exc)
            return False

    def license_url(self):
        device_id = str(self.state.get("device_id") or "")
        return operators.format_license_url(self.operator, device_id)

    def logout(self):
        try:
            self.graphql(read_query("logout.graphql"))
        except A1Error as exc:
            log("logout failed: %s" % exc)
        self.state.clear_session()
