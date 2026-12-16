"""Lightweight stdlib-only PDF fetcher for arXiv IDs, arXiv URLs, and direct PDF URLs."""

from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_TIMEOUT = 30.0
MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024  # 100 MiB safety cap
USER_AGENT = "easy-paper/6.0 (+https://github.com/lehu20001216-cpu/easy-paper)"

# New-style arXiv IDs (YYMM.NNNNN[vN]) and old-style IDs (archive/YYMMNNN[vN])
_ARXIV_NEW_RE = re.compile(r"^(?:arxiv:)?(\d{4}\.\d{4,5}(?:v\d+)?)$", re.IGNORECASE)
_ARXIV_OLD_RE = re.compile(
    r"^(?:arxiv:)?([a-z\-]+(?:\.[a-z\-]+)?/\d{7}(?:v\d+)?)$",
    re.IGNORECASE,
)
_ARXIV_URL_RE = re.compile(
    r"^https?://(?:www\.|export\.)?arxiv\.org/(?:abs|pdf|html)/([^?#]+?)(?:\.pdf)?/?(?:[?#].*)?$",
    re.IGNORECASE,
)
_URL_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://")
_ALLOWED_SCHEMES = frozenset({"http", "https"})


class FetchError(RuntimeError):
    """Raised when a remote PDF source cannot be normalized, fetched, or verified."""


class _StrictHTTPRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects whose resolved target scheme is not strictly http or https."""

    @staticmethod
    def _validate_redirect_url(target_url: str) -> None:
        scheme = urllib.parse.urlparse(target_url).scheme.lower()
        if scheme not in _ALLOWED_SCHEMES:
            raise ValueError(
                f"Redirect to unsupported URL scheme {scheme!r} is not allowed: {target_url!r}"
            )

    def http_error_302(self, req, fp, code, msg, headers):
        newurl = headers.get("location") or headers.get("uri")
        if newurl:
            resolved = urllib.parse.urljoin(req.full_url, newurl.strip())
            self._validate_redirect_url(resolved)
        return super().http_error_302(req, fp, code, msg, headers)

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self._validate_redirect_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_URL_OPENER = urllib.request.build_opener(_StrictHTTPRedirectHandler)


def _sanitize_filename(name: str, fallback: str = "source.pdf") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._\-]+", "_", name).strip("._")
    if not cleaned:
        cleaned = fallback
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:120]


def is_remote_source(source: str) -> bool:
    """Return True if *source* looks like an arXiv ID, arXiv URL, or remote URL."""
    text = source.strip()
    if not text:
        return False
    if _URL_SCHEME_RE.match(text):
        return True
    if _ARXIV_NEW_RE.match(text) or _ARXIV_OLD_RE.match(text):
        return True
    return False


def normalize_source_url(source: str) -> tuple[str, str]:
    """Normalize an arXiv ID, arXiv URL, or HTTP(S) PDF URL to ``(url, filename)``.

    Raises:
        FetchError: if the source has an unsupported scheme or invalid format.
    """
    text = source.strip()
    if not text:
        raise FetchError("Empty remote PDF source.")

    m_url = _ARXIV_URL_RE.match(text)
    if m_url:
        arxiv_id = m_url.group(1).strip("/")
        safe_id = arxiv_id.replace("/", "_")
        return f"https://arxiv.org/pdf/{arxiv_id}.pdf", _sanitize_filename(f"arxiv-{safe_id}.pdf")

    m_new = _ARXIV_NEW_RE.match(text)
    if m_new:
        arxiv_id = m_new.group(1)
        return f"https://arxiv.org/pdf/{arxiv_id}.pdf", _sanitize_filename(f"arxiv-{arxiv_id}.pdf")

    m_old = _ARXIV_OLD_RE.match(text)
    if m_old:
        arxiv_id = m_old.group(1)
        safe_id = arxiv_id.replace("/", "_")
        return f"https://arxiv.org/pdf/{arxiv_id}.pdf", _sanitize_filename(f"arxiv-{safe_id}.pdf")

    parsed = urllib.parse.urlparse(text)
    if parsed.scheme.lower() not in ("http", "https"):
        raise FetchError(
            f"Unsupported remote URL scheme {parsed.scheme!r} in {source!r}; "
            "expected http://, https://, or an arXiv ID."
        )
    if not parsed.netloc:
        raise FetchError(f"Invalid remote URL (missing host): {source!r}")

    tail = Path(urllib.parse.unquote(parsed.path)).name
    filename = _sanitize_filename(tail) if tail else "source.pdf"
    return text, filename


def download_pdf(
    source: str,
    dest_dir: str | Path,
    timeout: float = DEFAULT_TIMEOUT,
) -> Path:
    """Download a remote PDF (arXiv ID/URL or direct HTTP(S) URL) and verify ``%PDF-`` magic bytes."""
    url, filename = normalize_source_url(source)
    dest_root = Path(dest_dir)
    dest_root.mkdir(parents=True, exist_ok=True)
    target = dest_root / filename

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/pdf,*/*;q=0.8",
        },
    )
    try:
        with _URL_OPENER.open(request, timeout=timeout) as resp:
            chunks: list[bytes] = []
            total = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_DOWNLOAD_BYTES:
                    raise FetchError(
                        f"Remote response from {url} exceeded {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MiB limit."
                    )
                chunks.append(chunk)
            payload = b"".join(chunks)
    except FetchError:
        raise
    except ValueError as exc:
        raise FetchError(f"Blocked unsafe redirect downloading {url}: {exc}") from exc
    except urllib.error.HTTPError as exc:
        raise FetchError(f"HTTP {exc.code} downloading {url}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise FetchError(f"Network error downloading {url}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise FetchError(f"Timed out after {timeout}s downloading {url}") from exc
    except OSError as exc:
        raise FetchError(f"Failed downloading {url}: {exc}") from exc

    if not payload.startswith(b"%PDF-"):
        preview = payload[:120].decode("utf-8", errors="replace").strip().replace("\n", " ")
        raise FetchError(
            f"Downloaded content from {url} is not a valid PDF (missing %PDF- header; "
            f"got {preview!r})."
        )

    target.write_bytes(payload)
    return target.resolve()


def resolve_pdf_source(
    source: str | Path,
    download_dir: str | Path,
    timeout: float = DEFAULT_TIMEOUT,
) -> Path:
    """Resolve *source* to a local PDF path, downloading remote arXiv/HTTP(S) sources if needed."""
    local = Path(source)
    if local.is_file():
        return local.resolve()

    source_str = str(source).strip()
    if is_remote_source(source_str):
        return download_pdf(source_str, dest_dir=download_dir, timeout=timeout)

    return local.resolve()
