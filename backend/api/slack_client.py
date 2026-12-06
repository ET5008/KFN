"""Read-only Slack API client. No SDK, write methods, file downloads, or raw text storage."""
from __future__ import annotations

import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

WORKSPACE = "T04GZ4EBU2X"
CHANNEL_NAME = "pictures"
USER_ID = re.compile(r"^[UW][A-Z0-9]{2,31}$")
MENTION = re.compile(r"<@([UW][A-Z0-9]+)(?:\|[^>]+)?>")
TIMESTAMP = re.compile(r"^\d{1,16}\.\d{1,6}$")


class SlackError(Exception):
    pass


class RetryLater(SlackError):
    def __init__(self, delay: float, code="rate_limited"):
        self.delay = delay
        super().__init__(code)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward Authorization to a redirect target.


def timestamp(value):
    if not isinstance(value, str) or not TIMESTAMP.fullmatch(value):
        raise ValueError("Invalid Slack timestamp")
    return value


def _mentions(value):
    if isinstance(value, dict):
        if value.get("type") == "user" and USER_ID.fullmatch(str(value.get("user_id", ""))):
            yield value["user_id"]
        # Rich text mentions count; image alt text and URL text do not.
        if value.get("type") in ("mrkdwn", "text"):
            yield from MENTION.findall(value.get("text", ""))
        for key, item in value.items():
            if key not in ("text", "alt_text", "url", "image_url"):
                yield from _mentions(item)
    elif isinstance(value, list):
        for item in value:
            yield from _mentions(item)


def normalize_message(message):
    """One encounter per message, regardless of image count. Ignore bots and implicit mentions."""
    ts = timestamp(message.get("ts"))
    author = message.get("user", "")
    mentions = set(MENTION.findall(message.get("text", "")))
    mentions.update(_mentions(message.get("blocks", [])))
    for attachment in message.get("attachments", []):
        for field in ("text", "pretext"):
            mentions.update(MENTION.findall(attachment.get(field, "")))
    images = []
    for file in message.get("files", []):
        if str(file.get("mimetype", "")).startswith("image/") or file.get("filetype") in ("png", "jpg", "jpeg", "gif", "webp", "heic"):
            images.append({key: file[key] for key in ("id", "mimetype", "filetype", "size", "original_w", "original_h") if key in file})
    for index, attachment in enumerate(message.get("attachments", [])):
        if attachment.get("image_url"):
            images.append({"kind": "attachment", "index": index, **{key: attachment[key] for key in ("image_width", "image_height") if key in attachment}})

    def block_images(value):
        if isinstance(value, dict):
            if value.get("type") == "image" and (value.get("image_url") or value.get("slack_file")):
                images.append({"kind": "block"})
            for item in value.values():
                block_images(item)
        elif isinstance(value, list):
            for item in value:
                block_images(item)
    block_images(message.get("blocks", []))
    if not USER_ID.fullmatch(author) or message.get("bot_id"):
        images = []
    return {
        "ts": ts, "author_id": author if USER_ID.fullmatch(author) else "",
        "mentioned_ids": sorted(mentions - {author}), "images": images,
        "thread_ts": message.get("thread_ts", ""),
        "edited_ts": message.get("edited", {}).get("ts", ""),
    }


def validate_post(post):
    """Validate the metadata wire format, including data arriving from an external worker."""
    timestamp(post.get("ts"))
    if not USER_ID.fullmatch(post.get("author_id", "")) and post.get("images"):
        raise ValueError("Image posts require a human author ID")
    if not isinstance(post.get("mentioned_ids"), list) or not all(USER_ID.fullmatch(str(x)) for x in post["mentioned_ids"]):
        raise ValueError("Invalid mentioned IDs")
    if not isinstance(post.get("images"), list) or len(post["images"]) > 1000:
        raise ValueError("Invalid images")
    allowed = {"id", "mimetype", "filetype", "size", "original_w", "original_h", "kind", "index", "image_width", "image_height"}
    if any(not isinstance(image, dict) or set(image) - allowed for image in post["images"]):
        raise ValueError("Only image metadata is accepted")
    for key in ("thread_ts", "edited_ts"):
        if post.get(key):
            timestamp(post[key])
    return {key: post.get(key, "") for key in ("ts", "author_id", "mentioned_ids", "images", "thread_ts", "edited_ts")}


class SlackClient:
    METHODS = frozenset({"auth.test", "conversations.list", "conversations.info", "conversations.history", "conversations.replies", "users.info"})

    def __init__(self, token=None, *, opener=None, clock=time.monotonic):
        self.token = token or os.environ.get("SLACK_USER_TOKEN", "")
        if not self.token.startswith("xoxp-"):
            raise SlackError("SLACK_USER_TOKEN must be a user OAuth token (xoxp-)")
        self.opener = opener or build_opener(NoRedirect())
        self.clock = clock
        self.last_call = {}
        self.channel_id = None

    def call(self, method, **params):
        if method not in self.METHODS:
            raise SlackError("Slack write methods are forbidden")
        if "channel" in params and params["channel"] != self.channel_id:
            raise SlackError("Channel is outside the authorized pictures channel")
        # Pace each method; 429 Retry-After is authoritative and persists in sync state.
        interval = float(os.environ.get("SLACK_API_MIN_INTERVAL", "1.2"))
        remaining = self.last_call.get(method, -1e9) + max(interval, 1.0) - self.clock()
        if remaining > 0:
            raise RetryLater(remaining, "pacing")
        self.last_call[method] = self.clock()
        request = Request("https://slack.com/api/" + method + "?" + urlencode(params), headers={"Authorization": "Bearer " + self.token, "Accept": "application/json"}, method="GET")
        try:
            with self.opener.open(request, timeout=30) as response:
                data = json.load(response)
        except HTTPError as error:
            if error.code == 429:
                raise RetryLater(max(1, float(error.headers.get("Retry-After", "60")))) from None
            if error.code >= 500:
                raise RetryLater(30, "slack_unavailable") from None
            raise SlackError("Slack HTTP " + str(error.code)) from None
        except (URLError, TimeoutError, OSError, json.JSONDecodeError):
            raise RetryLater(30, "slack_unreachable") from None
        if not data.get("ok"):
            code = data.get("error", "slack_error")
            if code == "missing_scope":
                needed = str(data.get("needed", ""))
                if re.fullmatch(r"[a-z_:,]+", needed):
                    raise SlackError("missing_scope for " + method + ": " + needed)
            if code in ("ratelimited", "internal_error", "fatal_error", "service_unavailable"):
                raise RetryLater(60, code)
            # Do not expose response bodies, request URLs or credentials.
            raise SlackError(code if re.fullmatch(r"[a-z_]+", str(code)) else "slack_error")
        return data

    def connect(self):
        auth = self.call("auth.test")
        if auth.get("team_id") != WORKSPACE or auth.get("bot_id"):
            raise SlackError("User token must belong to workspace " + WORKSPACE)
        for channel_type in ("public_channel", "private_channel"):
            cursor = ""
            while True:
                try:
                    data = self.call("conversations.list", types=channel_type, exclude_archived="false", limit=200, cursor=cursor)
                except RetryLater as retry:
                    time.sleep(min(retry.delay, 60))
                    continue
                matches = [c for c in data.get("channels", []) if c.get("name") == CHANNEL_NAME]
                if matches:
                    self.channel_id = matches[0]["id"]
                    self.verify_channel()
                    return {"workspace_id": WORKSPACE, "channel_id": self.channel_id, "channel_name": CHANNEL_NAME}
                cursor = data.get("response_metadata", {}).get("next_cursor", "")
                if not cursor:
                    break
        raise SlackError("Authorized pictures channel was not found; no channel will be joined")

    def verify_channel(self):
        channel = self.call("conversations.info", channel=self.channel_id)["channel"]
        if channel.get("name") != CHANNEL_NAME or channel.get("is_im") or channel.get("is_mpim"):
            raise SlackError("Authorized channel no longer matches pictures")

    def fetch_profile(self, user_id):
        if not isinstance(user_id, str) or not USER_ID.fullmatch(user_id):
            raise SlackError("invalid_user_id")
        user = self.call("users.info", user=user_id)["user"]
        if user.get("id") != user_id:
            raise SlackError("profile_id_mismatch")
        profile = user.get("profile") or {}
        # Keep names only. Emails, avatars, presence and other profile fields are discarded.
        real_name = profile.get("real_name") or user.get("real_name") or ""
        display_name = profile.get("display_name") or user.get("name") or ""
        return {"user_id": user_id, "real_name": str(real_name).strip()[:255],
                "display_name": str(display_name).strip()[:255]}

    def fetch_page(self, progress):
        method = "conversations.replies" if progress["phase"] == "replies" else "conversations.history"
        params = {"channel": self.channel_id, "limit": 100, "latest": progress["boundary"], "inclusive": "true", "cursor": progress["cursor"]}
        if progress.get("oldest") and method == "conversations.history":
            params["oldest"] = progress["oldest"]
        if method == "conversations.replies":
            params["ts"] = progress["threads"][progress["thread_index"]]
        try:
            data = self.call(method, **params)
        except SlackError as error:
            if method == "conversations.replies" and str(error) in ("thread_not_found", "message_not_found"):
                # Parent removed during pagination: absent in this snapshot, not a permission failure.
                return {"posts": [], "cursor": "", "threads": []}
            raise
        messages = data.get("messages", [])
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if data.get("has_more") and not cursor:
            raise SlackError("Incomplete Slack page: missing cursor")
        return {
            "posts": [normalize_message(m) for m in messages], "cursor": cursor,
            "threads": [timestamp(m["ts"]) for m in messages if m.get("reply_count", 0) > 0],
        }
