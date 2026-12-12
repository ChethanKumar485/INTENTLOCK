"""AES-256-GCM token/payload encryption, HTML email sanitization, PKCE & session security."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Tuple

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import settings


class EncryptionConfigurationError(RuntimeError):
    """Raised when production encryption key is missing or invalid."""


class SecretDecryptionError(ValueError):
    """Raised when stored ciphertext cannot be decrypted under active or rotated keys."""


_LOCAL_DEV_KEY_CACHE: bytes | None = None


def _derive_32_byte_key(raw_key: str) -> bytes:
    """Decode base64/hex 32-byte key or deterministically derive 256-bit key via SHA-256."""
    cleaned = raw_key.strip()
    # 64-character hex string -> exact 32 bytes
    if len(cleaned) == 64 and re.fullmatch(r"[0-9a-fA-F]{64}", cleaned):
        return bytes.fromhex(cleaned)
    # 32-byte URL-safe or standard base64
    try:
        padded = cleaned + "=" * (-len(cleaned) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii"))
        if len(decoded) == 32:
            return decoded
    except Exception:
        pass
    return hashlib.sha256(cleaned.encode("utf-8")).digest()


def _key_fingerprint(key_bytes: bytes) -> str:
    """Non-secret 8-char fingerprint identifying which AES key encrypted an envelope."""
    return hashlib.sha256(b"fp:" + key_bytes).hexdigest()[:8]


def _get_local_dev_key() -> bytes:
    global _LOCAL_DEV_KEY_CACHE
    if _LOCAL_DEV_KEY_CACHE is not None:
        return _LOCAL_DEV_KEY_CACHE
    key_path = Path(settings.sqlite_path).resolve().parent / ".local_master.key"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    if key_path.exists():
        raw = key_path.read_text(encoding="utf-8").strip()
        if raw:
            _LOCAL_DEV_KEY_CACHE = _derive_32_byte_key(raw)
            return _LOCAL_DEV_KEY_CACHE
    generated = secrets.token_urlsafe(48)
    try:
        key_path.write_text(generated, encoding="utf-8")
    except OSError:
        pass
    _LOCAL_DEV_KEY_CACHE = _derive_32_byte_key(generated)
    return _LOCAL_DEV_KEY_CACHE


def is_encryption_configured() -> bool:
    """True when an explicit strong encryption key is configured or local dev keystore is active."""
    env_key = (os.getenv("INTENTLOCK_ENCRYPTION_KEY", "").strip() or settings.encryption_key).strip()
    if env_key:
        return len(env_key) >= 16 or not settings.is_production
    return not settings.is_production


def _resolve_aes_key() -> bytes:
    env_key = (os.getenv("INTENTLOCK_ENCRYPTION_KEY", "").strip() or settings.encryption_key).strip()
    if env_key:
        if settings.is_production and len(env_key) < 16:
            raise EncryptionConfigurationError(
                "INTENTLOCK_ENCRYPTION_KEY is too short; provide at least 32 random bytes (base64/hex)."
            )
        return _derive_32_byte_key(env_key)
    if settings.is_production:
        raise EncryptionConfigurationError(
            "INTENTLOCK_ENCRYPTION_KEY must be set in production to encrypt OAuth tokens and email content."
        )
    return _get_local_dev_key()


def _resolve_decryption_ring() -> List[bytes]:
    """Return ordered list [active_key, *previous_rotation_keys] for seamless key rotation."""
    active = _resolve_aes_key()
    ring: List[bytes] = [active]
    raw_prev = (os.getenv("INTENTLOCK_PREVIOUS_ENCRYPTION_KEYS", "").strip() or settings.previous_encryption_keys).strip()
    if raw_prev:
        for candidate in raw_prev.split(","):
            c = candidate.strip()
            if not c:
                continue
            k = _derive_32_byte_key(c)
            if k not in ring:
                ring.append(k)
    return ring


def encryption_status_report() -> Dict[str, Any]:
    """Return non-secret encryption readiness and key rotation status for dashboard diagnostics."""
    env_key = (os.getenv("INTENTLOCK_ENCRYPTION_KEY", "").strip() or settings.encryption_key).strip()
    prev_raw = (os.getenv("INTENTLOCK_PREVIOUS_ENCRYPTION_KEYS", "").strip() or settings.previous_encryption_keys).strip()
    prev_count = len([x for x in prev_raw.split(",") if x.strip()]) if prev_raw else 0
    sess_set = bool((os.getenv("INTENTLOCK_SESSION_SECRET", "").strip() or settings.session_secret).strip())
    if env_key:
        if settings.is_production and len(env_key) < 16:
            return {
                "configured": False,
                "source": "env_invalid_short",
                "algorithm": "AES-256-GCM",
                "key_fingerprint": None,
                "previous_keys_configured": prev_count,
                "session_secret_configured": sess_set,
                "error": "INTENTLOCK_ENCRYPTION_KEY must be at least 16 characters (32-byte base64 recommended).",
            }
        fp = _key_fingerprint(_derive_32_byte_key(env_key))
        return {
            "configured": True,
            "source": "environment",
            "algorithm": "AES-256-GCM",
            "key_fingerprint": fp,
            "previous_keys_configured": prev_count,
            "session_secret_configured": sess_set or True,
            "error": None,
        }
    if settings.is_production:
        return {
            "configured": False,
            "source": "missing",
            "algorithm": "AES-256-GCM",
            "key_fingerprint": None,
            "previous_keys_configured": prev_count,
            "session_secret_configured": sess_set,
            "error": "INTENTLOCK_ENCRYPTION_KEY is missing in Vercel Environment Variables.",
        }
    fp = _key_fingerprint(_get_local_dev_key())
    return {
        "configured": True,
        "source": "local_dev_keystore",
        "algorithm": "AES-256-GCM",
        "key_fingerprint": fp,
        "previous_keys_configured": prev_count,
        "session_secret_configured": True,
        "error": None,
    }


def encrypt_secret(plaintext: str) -> str:
    """Encrypt sensitive token or sanitized email body with AES-256-GCM (versioned key envelope)."""
    if not plaintext:
        return ""
    key = _resolve_aes_key()
    fp = _key_fingerprint(key)
    nonce = os.urandom(12)
    aes = AESGCM(key)
    ct = aes.encrypt(nonce, plaintext.encode("utf-8"), associated_data=b"intentlock:v2")
    return f"enc:v2:{fp}:{base64.urlsafe_b64encode(nonce).decode('ascii')}:{base64.urlsafe_b64encode(ct).decode('ascii')}"


def needs_re_encryption(ciphertext: str) -> bool:
    """True if ciphertext uses legacy enc:v1 or was encrypted with an older rotated key."""
    if not ciphertext:
        return False
    if ciphertext.startswith("enc:v1:"):
        return True
    if ciphertext.startswith("enc:v2:"):
        parts = ciphertext.split(":", 4)
        if len(parts) == 5:
            active_fp = _key_fingerprint(_resolve_aes_key())
            return parts[2] != active_fp
    return False


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt enc:v2 / enc:v1 AES-256-GCM payloads cleanly across active & rotated keys."""
    if not ciphertext:
        return ""
    ring = _resolve_decryption_ring()

    if ciphertext.startswith("enc:v2:"):
        parts = ciphertext.split(":", 4)
        if len(parts) != 5:
            raise SecretDecryptionError("Malformed enc:v2 secret payload.")
        target_fp = parts[2]
        nonce = base64.urlsafe_b64decode(parts[3].encode("ascii"))
        ct = base64.urlsafe_b64decode(parts[4].encode("ascii"))
        ordered = sorted(ring, key=lambda k: 0 if _key_fingerprint(k) == target_fp else 1)
        for key in ordered:
            try:
                return AESGCM(key).decrypt(nonce, ct, associated_data=b"intentlock:v2").decode("utf-8")
            except Exception:
                continue
        raise SecretDecryptionError(
            f"Unable to decrypt secret (key fingerprint {target_fp}); active or INTENTLOCK_PREVIOUS_ENCRYPTION_KEYS mismatch."
        )

    if ciphertext.startswith("enc:v1:"):
        parts = ciphertext.split(":", 3)
        if len(parts) != 4:
            raise SecretDecryptionError("Malformed enc:v1 secret payload.")
        nonce = base64.urlsafe_b64decode(parts[2].encode("ascii"))
        ct = base64.urlsafe_b64decode(parts[3].encode("ascii"))
        for key in ring:
            try:
                return AESGCM(key).decrypt(nonce, ct, associated_data=b"intentlock:v1").decode("utf-8")
            except Exception:
                continue
        raise SecretDecryptionError("Unable to decrypt enc:v1 secret with current or previous encryption keys.")

    raise SecretDecryptionError("Unsupported or unencrypted secret envelope.")


def _session_hmac_key() -> bytes:
    secret = (os.getenv("INTENTLOCK_SESSION_SECRET", "").strip() or settings.session_secret).strip()
    if secret:
        return hashlib.sha256(secret.encode("utf-8")).digest()
    if not settings.is_production:
        return _get_local_dev_key()
    env_enc = (os.getenv("INTENTLOCK_ENCRYPTION_KEY", "").strip() or settings.encryption_key).strip()
    if env_enc:
        return hashlib.sha256(f"session:{env_enc}".encode("utf-8")).digest()
    return _get_local_dev_key()


def hash_session_token(raw_token: str) -> str:
    """Hash raw session token before storing in user_sessions."""
    return hmac.new(_session_hmac_key(), raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def generate_pkce_pair() -> Tuple[str, str]:
    """Generate RFC 7636 PKCE (code_verifier, S256 code_challenge)."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def generate_oauth_state() -> str:
    return secrets.token_urlsafe(32)


_BLOCK_TAGS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"}
_STRIP_CONTENT_TAGS = {"script", "style", "noscript", "iframe", "object", "embed", "svg", "template"}
_HIDDEN_STYLE_RE = re.compile(
    r"(display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?(?:\s*;|$)|font-size\s*:\s*0)",
    re.IGNORECASE,
)


class _SafeEmailHTMLParser(HTMLParser):
    """State-machine HTML sanitizer dropping dangerous tags and hidden prompt-injection elements."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self._chunks: List[str] = []
        self._skip_depth_stack: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, str | None]]) -> None:
        t = tag.lower()
        if self._skip_depth_stack:
            self._skip_depth_stack.append(t)
            return
        if t in _STRIP_CONTENT_TAGS:
            self._skip_depth_stack.append(t)
            return
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if "hidden" in attr_map or _HIDDEN_STYLE_RE.search(attr_map.get("style", "")):
            self._skip_depth_stack.append(t)
            return
        if t in _BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if self._skip_depth_stack:
            self._skip_depth_stack.pop()
            return
        if t in _BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip_depth_stack:
            self._chunks.append(data)

    def handle_entityref(self, name: str) -> None:
        if not self._skip_depth_stack:
            self._chunks.append(unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if not self._skip_depth_stack:
            self._chunks.append(unescape(f"&#{name};"))

    def handle_comment(self, data: str) -> None:
        # Strip HTML comments which attackers sometimes abuse for hidden prompt injections
        return

    def get_text(self) -> str:
        text = "".join(self._chunks)
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        # Remove zero-width / bidirectional override obfuscation chars
        text = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", text)
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
        cleaned_lines: List[str] = []
        prev_blank = False
        for ln in lines:
            if not ln:
                if not prev_blank:
                    cleaned_lines.append("")
                prev_blank = True
            else:
                cleaned_lines.append(ln)
                prev_blank = False
        return "\n".join(cleaned_lines).strip()


def sanitize_email_content(raw_body: str, is_html: bool = False) -> str:
    """Safely extract readable plain text from email bodies, stripping scripts, tags, and hidden spans."""
    if not raw_body:
        return ""
    if is_html or re.search(r"<(?:html|body|div|p|br|script|style|span|table)\b", raw_body, re.IGNORECASE):
        parser = _SafeEmailHTMLParser()
        parser.feed(raw_body)
        parser.close()
        return parser.get_text()
    text = raw_body.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", text)
    return "\n".join(ln.rstrip() for ln in text.split("\n")).strip()
