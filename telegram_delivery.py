"""Send a selected open-license eBook to the requesting user's own Telegram chat.

Only archive.org HTTPS downloads are fetched, redirects are followed only within
archive.org, private/loopback addresses are refused, and size is capped.
"""
import ipaddress
import socket
from urllib.parse import urlparse

import requests

from delivery_service import MAX_BYTES, dispatch

MAX_REDIRECTS = 3


def _allowed_host(host):
    return bool(host) and (host == "archive.org" or host.endswith(".archive.org"))


def _public_address(host):
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return False
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if address.is_private or address.is_loopback or address.is_link_local or address.is_reserved:
            return False
    return True


def vetted_downloader(url, destination, max_bytes, *, client=requests):
    """Download an archive.org file with host, redirect, address and size policies."""
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        parsed = urlparse(current)
        if parsed.scheme != "https" or not _allowed_host(parsed.hostname) or not _public_address(parsed.hostname):
            raise PermissionError("Download host not allowed")
        response = client.get(current, stream=True, allow_redirects=False, timeout=(5, 60))
        try:
            if response.status_code in (301, 302, 303, 307, 308):
                current = requests.compat.urljoin(current, response.headers.get("Location", ""))
                continue
            response.raise_for_status()
            total = 0
            with open(destination, "wb") as handle:
                for chunk in response.iter_content(chunk_size=65536):
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError("Document too large")
                    handle.write(chunk)
            return
        finally:
            response.close()
    raise ValueError("Too many redirects")


def send_to_own_chat(book, chat_id, *, sender_confirmed, downloader=None, client=requests):
    """Send one verified book to the user's own Telegram chat. Raises on policy failure."""
    return dispatch(book, "telegram",
                    downloader=downloader or vetted_downloader,
                    recipient_verified=True, sender_confirmed=sender_confirmed,
                    telegram_chat=chat_id, telegram_client=client)
