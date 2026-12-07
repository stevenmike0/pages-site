#!/usr/bin/env python3
"""parse_cookies.py — read Chrome's Cookies SQLite + Local State, print Gmail session cookies."""
import sys, os, json, base64, sqlite3

COOKIES    = sys.argv[1] if len(sys.argv) > 1 else "cookies.bin"
LOCALSTATE = sys.argv[2] if len(sys.argv) > 2 else "local_state.bin"
WANT = ("SID", "HSID", "SSID", "NID", "SAPISID", "APISID", "LSID", "OTP", "MAIL_AT", "GMAIL_AT")


def load_key():
    """Get the 32-byte AES key that Chrome uses, from Local State."""
    # Manual override wins (paste a key here if DPAPI isn't available)
    env = os.environ.get("CHROME_KEY_B64")
    if env:
        return base64.b64decode(env)

    try:
        ls = json.load(open(LOCALSTATE, "r", encoding="utf-8"))
    except Exception as e:
        print(f"!! couldn't read {LOCALSTATE}: {e}")
        return None

    enc = (ls.get("os_crypt") or {}).get("encrypted_key", "")
    if not enc:
        print("!! Local State has no os_crypt.encrypted_key")
        return None

    raw = base64.b64decode(enc)
    if raw[:5] == b"DPAPI":
        raw = raw[5:]

    # Windows: unwrap with DPAPI (only works as the same user, on Windows)
    try:
        import win32crypt
        return win32crypt.CryptUnprotectData(raw, None, None, None, 0)[1]
    except Exception:
        pass

    print("!! AES key is DPAPI-wrapped and DPAPI isn't available here (needs Windows + same user).")
    print("   Set CHROME_KEY_B64 to the raw key, or run this on the machine that owns the files.")
    return None


def decrypt(val, key):
    if not val:
        return ""
    if val[:3] in (b"v10", b"v11"):
        if key is None:
            return "<encrypted>"
        nonce, ct = val[3:15], val[15:]
        body, tag = ct[:-16], ct[-16:]
        try:
            from Crypto.Cipher import AES          # pip install pycryptodome
            return AES.new(key, AES.MODE_GCM, nonce=nonce).decrypt_and_verify(body, tag).decode("utf-8", "replace")
        except Exception as e:
            return f"<decrypt error: {e}>"
    return val.decode("utf-8", "replace")


def main():
    key = load_key()

    con = sqlite3.connect(COOKIES)
    cur = con.cursor()
    cur.execute("SELECT host_key, name, value, encrypted_value FROM cookies")
    rows = cur.fetchall()
    con.close()

    hits = []
    for host, name, val, enc in rows:
        if name in WANT:
            hits.append((host, name, decrypt(val, enc) if enc else val))

    print("\n── Gmail session cookies ──")
    for host, name, val in hits:
        shown = val if len(val) <= 48 else val[:45] + "..."
        print(f"  {name:10s} = {shown:50s} ({host})")
    print(f"\n  total cookies in DB: {len(rows)}   matched: {len(hits)}\n")

    usable = [(n, v) for _, n, v in hits if v and not v.startswith("<")]
    if usable:
        jar = "; ".join(f"{n}={v}" for n, v in usable)
        print("── Ready-to-paste curl ──")
        print(f'curl "https://mail.google.com/mail/u/0/" \\\n  -b "{jar}" \\\n  -o /tmp/gmail.html\n')
    else:
        print("── No plaintext values yet (see DPAPI note above) ──\n")


main()
