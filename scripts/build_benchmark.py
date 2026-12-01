"""Seeded generator for data/benchmark.jsonl (500 synthetic rows, verified=false).

All values are fake: IDs use province digits 00 with a valid checksum, cards use
public test BIN prefixes, emails use example.com/.org/.test, keys are random.
The generator does NOT import the detectors: it carries its own Luhn and ID
checksum helpers, used only to keep each hard-negative row a pure lookalike
(a bad-checksum ID that also passes Luhn would be a different test).

Usage: uv run python scripts/build_benchmark.py [--out data/benchmark.jsonl]
"""
from __future__ import annotations

import argparse
import json
import random
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from veri.eval.benchmark import check_floors, load  # noqa: E402

SEED = 20261201
THAI_TABLE = str.maketrans("0123456789", "๐๑๒๓๔๕๖๗๘๙")
UPPER_DIGITS = string.ascii_uppercase + string.digits
ALNUM = string.ascii_letters + string.digits
B64 = string.ascii_letters + string.digits + "+/"


# ---------------------------------------------------------------- helpers
def luhn_ok(s: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(s)):
        d = int(ch)
        if i % 2 == 1:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
    return total % 10 == 0


def id_ok(s: str) -> bool:
    if len(s) != 13:
        return False
    total = sum(int(s[i]) * (13 - i) for i in range(12))
    return (11 - total % 11) % 10 == int(s[12])


def digits(rng: random.Random, n: int, first: str | None = None) -> str:
    out = [rng.choice(first or "0123456789")] + [rng.choice("0123456789") for _ in range(n - 1)]
    return "".join(out)


def thai(s: str) -> str:
    return s.translate(THAI_TABLE)


def gen_id(rng: random.Random) -> str:
    body = rng.choice("12345678") + "00" + digits(rng, 2) + digits(rng, 5) + digits(rng, 2)
    check = (11 - sum(int(body[i]) * (13 - i) for i in range(12)) % 11) % 10
    return body + str(check)


def luhn_complete(prefix: str, length: int, rng: random.Random) -> str:
    body = prefix + digits(rng, length - len(prefix) - 1)
    for c in "0123456789":
        if luhn_ok(body + c):
            return body + c
    raise AssertionError


# ---------------------------------------------------------------- value styles
def fmt_id(rng: random.Random, i: int) -> tuple[str, set[str]]:
    d = gen_id(rng)
    dashed = f"{d[0]}-{d[1:5]}-{d[5:10]}-{d[10:12]}-{d[12]}"
    spaced = dashed.replace("-", " ")
    style = i % 5
    if style == 0:
        return d, set()
    if style == 1:
        return dashed, set()
    if style == 2:
        return spaced, {"messy_spaces"}
    if style == 3:
        return thai(d), {"messy_thai_digits"}
    return thai(dashed), {"messy_thai_digits"}


def fmt_phone(rng: random.Random, i: int) -> tuple[str, set[str]]:
    d = "0" + rng.choice("689") + digits(rng, 8)
    land = "02" + digits(rng, 7)
    prov = "0" + rng.choice("34567") + digits(rng, 7)
    styles = [
        (d, set()),
        (f"{d[:3]}-{d[3:6]}-{d[6:]}", set()),
        (f"{d[:3]} {d[3:6]} {d[6:]}", {"messy_spaces"}),
        (f"{d[:2]}-{d[2:6]}-{d[6:]}", set()),
        (f"+66 {d[1:3]} {d[3:6]} {d[6:]}", {"messy_spaces"}),
        ("+66" + d[1:], set()),
        ("66" + d[1:], set()),
        (thai(f"{d[:3]}-{d[3:6]}-{d[6:]}"), {"messy_thai_digits"}),
        (f"{land[:2]}-{land[2:5]}-{land[5:]}", set()),
        (f"{prov[:3]}-{prov[3:6]}-{prov[6:]}", set()),
        (f"{land[:2]} {land[2:5]} {land[5:]}", {"messy_spaces"}),
        (thai(d), {"messy_thai_digits"}),
    ]
    return styles[i % len(styles)]


EMAIL_USERS = ["somchai", "malee.test", "dev_team", "orders", "anan.k", "support", "hr.dept", "pim+shop", "nok99", "boss.office"]
EMAIL_DOMAINS = ["example.com", "example.org", "mail.example.com", "corp.example.org", "shop.example.test", "example.test"]


def fmt_email(rng: random.Random, i: int) -> tuple[str, set[str]]:
    user = rng.choice(EMAIL_USERS)
    if i % 4 == 3:
        user += str(rng.randint(10, 9999))
    return f"{user}@{rng.choice(EMAIL_DOMAINS)}", set()


CARD_PREFIXES = ["411111", "400000", "555555", "520000", "601111"]


def gen_card(rng: random.Random, kind: str) -> str:
    while True:
        if kind == "amex":
            c = luhn_complete(rng.choice(["378282", "371449"]), 15, rng)
        elif kind == "visa13":
            c = luhn_complete("4000", 13, rng)
        elif kind == "len19":
            c = luhn_complete("4000", 19, rng)
        else:
            c = luhn_complete(rng.choice(CARD_PREFIXES), 16, rng)
        if not (len(c) == 13 and id_ok(c)):
            return c


def fmt_card(rng: random.Random, i: int) -> tuple[str, set[str]]:
    style = i % 8
    if style == 0:
        return gen_card(rng, "std"), set()
    if style in (1, 5):
        c = gen_card(rng, "std")
        return " ".join(c[k : k + 4] for k in range(0, 16, 4)), {"messy_spaces"}
    if style in (2, 6):
        c = gen_card(rng, "std")
        return "-".join(c[k : k + 4] for k in range(0, 16, 4)), set()
    if style == 3:
        c = gen_card(rng, "amex")
        return f"{c[:4]} {c[4:10]} {c[10:]}", {"messy_spaces"}
    if style == 4:
        return thai(gen_card(rng, "std")), {"messy_thai_digits"}
    if style == 7:
        return gen_card(rng, "visa13" if i % 16 == 7 else "len19"), set()
    raise AssertionError


def fmt_bank(rng: random.Random, i: int) -> tuple[str, set[str]]:
    n = rng.choice([10, 10, 12])
    d = digits(rng, n, first="12345")
    ten = digits(rng, 10, first="12345")
    styles = [
        (d, set()),
        (f"{ten[:3]}-{ten[3]}-{ten[4:9]}-{ten[9]}", set()),
        (f"{ten[:3]} {ten[3]} {ten[4:9]} {ten[9]}", {"messy_spaces"}),
        (thai(d), {"messy_thai_digits"}),
        (f"{ten[:3]}-{ten[3:9]}-{ten[9]}", set()),
        (thai(f"{ten[:3]}-{ten[3]}-{ten[4:9]}-{ten[9]}"), {"messy_thai_digits"}),
    ]
    return styles[i % len(styles)]


def secret_value(rng: random.Random, kind: int) -> str:
    def rs(alpha: str, n: int) -> str:
        return "".join(rng.choice(alpha) for _ in range(n))

    kind %= 9
    if kind == 0:
        return rng.choice(["AKIA", "ASIA"]) + rs(UPPER_DIGITS, 16)
    if kind == 1:
        return "sk-proj-" + rs(ALNUM + "_-", 60)
    if kind == 2:
        return "sk-" + rs(ALNUM, 48)
    if kind == 3:
        return rng.choice(["sk_live_", "sk_test_", "rk_live_"]) + rs(ALNUM, 24)
    if kind == 4:
        return rng.choice(["ghp_", "gho_", "ghu_", "ghs_", "ghr_"]) + rs(ALNUM, 36)
    if kind == 5:
        return "github_pat_" + rs(ALNUM, 22) + "_" + rs(ALNUM, 59)
    if kind == 6:
        label = rng.choice(["RSA ", "EC ", "OPENSSH ", ""])
        body = "\n".join(rs(B64, 64) for _ in range(rng.randint(3, 5)))
        return f"-----BEGIN {label}PRIVATE KEY-----\n{body}\n-----END {label}PRIVATE KEY-----"
    scheme = rng.choice(["postgres", "postgresql", "mysql", "mongodb", "redis", "amqp"])
    user = rng.choice(["app", "admin", "svc_reader", "dbuser"])
    host = rng.choice(["db.internal", "cache.example.test", "10.0.0.5", "mq.example.org"])
    port = rng.choice(["5432", "3306", "27017", "6379", "5672"])
    return f"{scheme}://{user}:{rs(ALNUM, 12)}@{host}:{port}/appdb"


# ---------------------------------------------------------------- templates
# (lang, format with one {v}); keywords for BANK are kept inside the window.
T = {
    "THAI_ID": {
        "normal": [
            ("th", "เลขบัตรประชาชนของฉันคือ {v}"),
            ("th", "ช่วยตรวจสอบสิทธิ์ลูกค้าที่มีเลขประจำตัวประชาชน {v} หน่อยครับ"),
            ("en", "My Thai national ID number is {v}, please verify it."),
            ("en", "Applicant ID card: {v}. Please check the record."),
            ("mixed", "กรุณา verify เลขบัตร {v} ให้หน่อยครับ"),
            ("mixed", "ลูกค้าส่ง ID card มาว่า {v} ช่วย check ด้วย"),
        ],
        "typo": [
            ("th", "เลขบัตรปรชาชนของผม {v} ช่วยเช็คให้หนอยครับ"),
            ("en", "Plese chekc my natinal ID {v} thx"),
            ("mixed", "เลขบัตร ปชช. {v} pls verfy ให้ที"),
        ],
        "glue": [("mixed", "เลขบัตร{v}ครับ"), ("mixed", "ID{v}ของลูกค้า")],
    },
    "PHONE": {
        "normal": [
            ("th", "ติดต่อกลับได้ที่เบอร์ {v} นะครับ"),
            ("th", "โทรหาผมที่ {v} ได้เลย"),
            ("en", "Call me back on {v} tomorrow morning."),
            ("en", "Contact number: {v}"),
            ("mixed", "ช่วย call กลับที่ {v} หน่อยค่ะ"),
        ],
        "typo": [
            ("th", "โทรกลับที่เบอ {v} นะคับ"),
            ("en", "Plase cal me at {v} asap"),
            ("mixed", "เบอร์ติดต่อ {v} pls cal back"),
        ],
        "glue": [("mixed", "โทร{v}ครับ"), ("mixed", "tel{v}ได้เลย")],
    },
    "EMAIL": {
        "normal": [
            ("th", "ส่งเอกสารมาที่อีเมล {v} ได้เลยครับ"),
            ("en", "Please send the invoice to {v} by Friday."),
            ("en", "Reach support at {v}."),
            ("mixed", "ส่ง report ไปที่ {v} ด้วยนะ"),
        ],
        "typo": [
            ("th", "ส่งมาที่อีเมว {v} ดวยนะครับ"),
            ("en", "Sned the fiel to {v} plese"),
            ("mixed", "emial ผม {v} ส่ง doc มาเลย"),
        ],
        "glue": [("mixed", "อีเมล{v}ครับ"), ("mixed", "mail:{v}ขอบคุณ")],
    },
    "CREDIT_CARD": {
        "normal": [
            ("th", "บัตรเครดิตของลูกค้าหมายเลข {v} หมดอายุปีหน้า"),
            ("th", "ชำระเงินด้วยบัตร {v} ได้ไหมครับ"),
            ("en", "Charge my card {v} for the order."),
            ("en", "Credit card number: {v}"),
            ("mixed", "ช่วย charge บัตร {v} ให้หน่อย"),
        ],
        "typo": [
            ("th", "บัตรเครดิต {v} ชำระเงนด้วยบัตรนี้นะ"),
            ("en", "Chrage my crdit card {v} plese"),
            ("mixed", "บัตร credt {v} ตัดเงินให้ที"),
        ],
        "glue": [("mixed", "บัตร{v}ครับ"), ("mixed", "card{v}ใช้ได้")],
    },
    "BANK_ACCOUNT": {
        "normal": [
            ("th", "โอนเงินเข้าบัญชีธนาคารกสิกรไทย {v} ด้วยครับ"),
            ("th", "เลขที่บัญชี {v} ชื่อบัญชีตัวอย่าง"),
            ("en", "Please transfer to account number {v} today."),
            ("en", "Bank acct {v} at Example Bank."),
            ("en", "Pay to a/c {v}."),
            ("mixed", "โอนเข้า account {v} นะครับ"),
        ],
        "typo": [
            ("th", "โอนเงนเข้าบัญชี {v} ด้วยนะครบ"),
            ("en", "Pls transfr to account {v} thx"),
            ("mixed", "โอนเข้า acct {v} ดวยนะ"),
        ],
        "glue": [("mixed", "บัญชี{v}ครับ"), ("mixed", "account{v}ขอบคุณ")],
    },
    "SECRET": {
        "normal": [
            ("en", "Here is the token: {v} please use it."),
            ("th", "ตั้งค่า environment ด้วยคีย์ {v} แล้ว deploy"),
            ("en", "Config line: API_KEY={v}\nDo not share this file."),
            ("mixed", "ใช้ key นี้ {v} ในไฟล์ .env"),
        ],
        "typo": [
            ("th", "คีย์ลับของผม {v} อย่าบอกใครนะ"),
            ("en", "my secrt key is {v} dont shar"),
            ("mixed", "api kye {v} ใช้ได้เลย"),
        ],
        "glue": [("mixed", "key:{v}ครับ"), ("mixed", "token={v}ใช้ได้")],
    },
}
FORMATTERS = {
    "THAI_ID": fmt_id,
    "PHONE": fmt_phone,
    "EMAIL": fmt_email,
    "CREDIT_CARD": fmt_card,
    "BANK_ACCOUNT": fmt_bank,
}
POSITIVE_COUNTS = {"THAI_ID": 55, "PHONE": 55, "EMAIL": 50, "CREDIT_CARD": 50, "BANK_ACCOUNT": 50, "SECRET": 50}


def assemble(parts: list) -> tuple[str, list[dict]]:
    text, labels = "", []
    for p in parts:
        if isinstance(p, str):
            text += p
        else:
            t, v = p
            labels.append({"type": t, "start": len(text), "end": len(text) + len(v)})
            text += v
    return text, labels


def pick_template(group: dict, i: int) -> tuple[str, str, set[str]]:
    if i % 5 == 4:
        lang, fmt = group["glue"][(i // 5) % len(group["glue"])]
        return lang, fmt, {"messy_mixed_script"}
    if i % 4 == 3:
        lang, fmt = group["typo"][(i // 4) % len(group["typo"])]
        return lang, fmt, {"messy_typo"}
    lang, fmt = group["normal"][i % len(group["normal"])]
    return lang, fmt, set()


def positive_rows(rng: random.Random) -> list[dict]:
    rows = []
    for typ, count in POSITIVE_COUNTS.items():
        for i in range(count):
            if typ == "SECRET":
                value, vtags = secret_value(rng, i), set()
                is_pem = i % 9 == 6
            else:
                value, vtags = FORMATTERS[typ](rng, i)
                is_pem = False
            group = T[typ]
            lang, fmt, ttags = pick_template(group, i) if not is_pem else (
                "en", "Deploy key for the server:\n{v}\nKeep it safe.", set())
            pre, post = fmt.split("{v}")
            text, labels = assemble([pre, (typ, value), post])
            rows.append(row(text, lang, labels, sorted(vtags | ttags)))
    return rows


def multi_rows(rng: random.Random) -> list[dict]:
    combos = [
        ("th", ["ลูกค้าเลขบัตร ", ("THAI_ID", None), " โทร ", ("PHONE", None), " อีเมล ", ("EMAIL", None)]),
        ("en", ["Customer ID ", ("THAI_ID", None), ", phone ", ("PHONE", None), ", email ", ("EMAIL", None), "."]),
        ("mixed", ["ส่ง invoice ไปที่ ", ("EMAIL", None), " แล้วโทร ", ("PHONE", None), " ยืนยันด้วย"]),
        ("th", ["บัตรเครดิต ", ("CREDIT_CARD", None), " ของคุณ ", ("EMAIL", None)]),
        ("en", ["Wire to account ", ("BANK_ACCOUNT", None), " and email the slip to ", ("EMAIL", None), "."]),
        ("en", ["Use ", ("SECRET", None), " and notify ", ("EMAIL", None), " when done."]),
        ("th", ["เลขบัตร ", ("THAI_ID", None), " เลขที่บัญชี ", ("BANK_ACCOUNT", None)]),
        ("mixed", ["ลูกค้า ", ("PHONE", None), " ใช้ card ", ("CREDIT_CARD", None), " จ่าย"]),
        ("en", ["Contact ", ("EMAIL", None), " or call ", ("PHONE", None), "; the db is ", ("SECRET", None), "."]),
        ("th", ["ID ", ("THAI_ID", None), " กับ ", ("THAI_ID", None), " เป็นพี่น้องกัน"]),
    ]
    rows = []
    for i in range(20):
        lang, parts = combos[i % len(combos)]
        built, tags = [], set()
        for p in parts:
            if isinstance(p, tuple):
                typ = p[0]
                if typ == "SECRET":
                    kind = 7 if "db is" in "".join(x for x in parts if isinstance(x, str)) else rng.choice([0, 2, 4])
                    v = secret_value(rng, kind)
                elif typ == "BANK_ACCOUNT":
                    v, t = fmt_bank(rng, 0)
                else:
                    v, t = FORMATTERS[typ](rng, 0 if typ != "PHONE" else 1)
                built.append((typ, v))
            else:
                built.append(p)
        text, labels = assemble(built)
        rows.append(row(text, lang, labels, []))
    return rows


# ---------------------------------------------------------------- hard negatives
def hn_row(text_parts: list[str], lang: str, family: str, tags: set[str]) -> dict:
    return row("".join(text_parts), lang, [], sorted({"hard_negative", family} | tags))


def style_number(rng: random.Random, d: str, i: int, groups: list[int]) -> tuple[str, set[str]]:
    """Format digit string d plain / dashed / spaced / Thai by cycle."""
    parts, pos = [], 0
    for g in groups:
        parts.append(d[pos : pos + g])
        pos += g
    parts.append(d[pos:]) if pos < len(d) else None
    style = i % 4
    if style == 0:
        return d, set()
    if style == 1:
        return "-".join(p for p in parts if p), set()
    if style == 2:
        return " ".join(p for p in parts if p), {"messy_spaces"}
    return thai(d), {"messy_thai_digits"}


def hard_negatives(rng: random.Random) -> list[dict]:
    rows: list[dict] = []
    typo_tag = {"messy_typo"}

    # 1. 13-digit non-IDs (bad checksum, also failing Luhn)
    templ = [
        ("th", "เลขที่ใบเสร็จ {v} ออกเมื่อวานนี้"),
        ("th", "รหัสสินค้า {v} หมดสต็อกแล้ว"),
        ("en", "Tracking reference {v} was delivered."),
        ("en", "Order barcode {v} was scanned twice."),
        ("mixed", "barcode {v} สแกนไม่ติด"),
        ("th", "เลขที่เอกสารอ้างอิง {v} ผิดพลาดนะครับ"),
    ]
    for i in range(24):
        while True:
            d = digits(rng, 13, first="12345678")
            if not id_ok(d) and not luhn_ok(d):
                break
        v, tags = style_number(rng, d, i, [1, 4, 5, 2])
        lang, fmt = templ[i % len(templ)]
        if i % 6 == 5:
            fmt, tags, lang = "เลขบัตรปรชาชน {v} ผิดหรือเปล่าไม่แน่ใจ", tags | typo_tag, "th"
        pre, post = fmt.split("{v}")
        rows.append(hn_row([pre, v, post], lang, "hn_id_bad_checksum", tags))

    # 2. 13-19 digits failing Luhn
    templ = [
        ("th", "หมายเลขซีเรียล {v} ของอุปกรณ์"),
        ("en", "Serial number {v} on the label."),
        ("th", "รหัสสั่งซื้อ {v} รอการยืนยัน"),
        ("mixed", "IMEI-like code {v} ไม่ใช่เลขบัตร"),
    ]
    for i in range(24):
        n = [16, 15, 16, 19, 16, 14][i % 6]
        while True:
            d = digits(rng, n, first="3456")
            if not luhn_ok(d):
                break
        groups = [4, 4, 4, 4] if n == 16 else [4, 4, 4, 3] if n == 15 else [4, 4, 4]
        v, tags = style_number(rng, d, i, groups)
        lang, fmt = templ[i % len(templ)]
        if i % 6 == 5:
            fmt, tags, lang = "Chrage faild for card {v} plese retry", tags | typo_tag, "en"
        pre, post = fmt.split("{v}")
        rows.append(hn_row([pre, v, post], lang, "hn_luhn_fail", tags))

    # 3. 10-12 digits without a bank keyword (typo'd keywords are not keywords)
    templ = [
        ("th", "หมายเลขพัสดุ {v} กำลังจัดส่ง"),
        ("en", "Tracking number {v} is out for delivery."),
        ("th", "รหัสอ้างอิง {v} ใช้ได้ถึงสิ้นเดือน"),
        ("en", "order no {v} confirmed"),
        ("mixed", "ticket {v} ถูก assign แล้ว"),
    ]
    typo_templ = [
        ("en", "Pls transfr to acount {v} thx"),
        ("th", "เลขที่บัญช {v} ตรวจสอบไม่ได้"),
        ("mixed", "โอนเข้า bank acnt {v} ดวยนะ"),
        ("th", "เลขที่ธนาคาน {v} พิมพ์ผิด"),
    ]
    for i in range(24):
        n = [10, 12, 10, 11, 12, 10][i % 6]
        d = digits(rng, n, first="12345")
        v, tags = style_number(rng, d, i, [3, 1, 5] if n == 10 else [4, 4])
        if i % 4 == 3:
            lang, fmt = typo_templ[(i // 4) % len(typo_templ)]
            tags = tags | typo_tag
        else:
            lang, fmt = templ[i % len(templ)]
        pre, post = fmt.split("{v}")
        rows.append(hn_row([pre, v, post], lang, "hn_bank_no_keyword", tags))

    # 4. '@' without a valid address
    snippets = [
        "meet me @ 5pm at the lobby", "follow @somchai_test on social", "สั่ง 3 ชิ้น @ ราคาชิ้นละ 20 บาท",
        "user@localhost is the dev login", "write to name@domain (placeholder)", "just a@b",
        "ใช้สัญลักษณ์ @ แทนที่ปกติ", "contact me@example (no tld)", "x@y.z is too short a tld",
        "foo@.com is broken", "@example.com has no local part", "ติดต่อที่ @line ได้เลย",
        "price: 4 units @ 15 each", "emial me at somchai (at) example (dot) com", "tag @everyone for the update",
        "ส่งมาที่ somchai@ ยังไม่ครบ",
    ]
    prefixes = ["", "Note: ", "หมายเหตุ: ", "FYI "]
    for i in range(24):
        text = prefixes[(i // len(snippets) + i) % len(prefixes)] + snippets[i % len(snippets)]
        lang = "th" if any("฀" <= c <= "๿" for c in text) else "en"
        tags = set()
        if "emial" in text:
            tags.add("messy_typo")
        if lang == "th" and any(c.isascii() and c.isalpha() for c in text):
            lang = "mixed"
        rows.append(hn_row([text], lang, "hn_at_no_address", tags))

    # 5. phone-like digits inside a longer number (adjacent digits)
    for i in range(22):
        phone = "0" + rng.choice("689") + digits(rng, 8)
        while True:
            kind = i % 4
            if kind == 0:
                d = digits(rng, 1, first="12345") + phone  # 11 digits
            elif kind == 1:
                d = phone + digits(rng, 2)  # 12 digits
            elif kind == 2:
                d = digits(rng, 2) + phone + digits(rng, 2)  # 14 digits
            else:
                d = digits(rng, 3, first="12345") + phone + digits(rng, 3)  # 16 digits
            if not luhn_ok(d) and not (len(d) == 13 and id_ok(d)):
                break
        v = thai(d) if i % 5 == 4 else d
        tags = {"messy_thai_digits"} if i % 5 == 4 else set()
        fmt = ["รหัสอ้างอิง {v} ในระบบ", "Reference code {v} in the system.", "ลิงก์ติดตาม {v} หมดอายุ", "Batch id {v} archived."][i % 4]
        pre, post = fmt.split("{v}")
        rows.append(hn_row([pre, v, post], "th" if fmt[0] > "z" else "en", "hn_phone_embedded", tags))

    # 6. near-miss key prefixes
    def rs(alpha: str, a: int, b: int) -> str:
        return "".join(rng.choice(alpha) for _ in range(rng.randint(a, b)))

    makers = [
        lambda: "sk-" + rs(ALNUM, 6, 15),
        lambda: "AKIA" + rs(UPPER_DIGITS, 4, 12),
        lambda: "AKIA" + rs(string.ascii_lowercase, 16, 16),
        lambda: "ghp_" + rs(ALNUM, 8, 30),
        lambda: "sk_live_" + rs(ALNUM, 4, 12),
        lambda: "-----BEGIN PUBLIC KEY-----\n" + rs(B64, 40, 60) + "\n-----END PUBLIC KEY-----",
        lambda: "postgres://localhost:5432/appdb",
        lambda: "redis://cache.example.test:6379",
        lambda: "https://user:pass@example.com/path",
        lambda: "task-force-" + rs(string.ascii_lowercase, 5, 9) + "-report",
        lambda: "disk-usage-" + rs(string.ascii_lowercase, 5, 9) + "-summary",
        lambda: "github_pat_" + rs(ALNUM, 5, 10),
        lambda: "ASIA" + rs(UPPER_DIGITS, 3, 8),
        lambda: "mysql://dbhost.example.test/appdb",
    ]
    templ = [("en", "Is this a valid credential? {v} Probably not."), ("th", "ค่านี้ใช่คีย์จริงไหม {v} น่าจะไม่ใช่"), ("en", "Example value {v} from the docs.")]
    for i in range(22):
        v = makers[i % len(makers)]()
        lang, fmt = templ[i % len(templ)]
        tags = {"messy_typo"} if i % 7 == 6 else set()
        pre, post = fmt.split("{v}")
        rows.append(hn_row([pre, v, post], lang, "hn_key_near_miss", tags))
    return rows


def plain_negatives(rng: random.Random) -> list[dict]:
    sentences = [
        ("th", "การประชุมวันที่ 15 ธันวาคม 2569 เวลา 14.30 น. ห้องประชุมใหญ่"),
        ("en", "Version 3.11.4 was released on 2026-11-18 with minor fixes."),
        ("th", "ราคา 1,250 บาท รวมภาษีมูลค่าเพิ่ม 7% แล้ว"),
        ("en", "Please summarise the attached report in three bullet points."),
        ("th", "ช่วยแปลประโยคนี้เป็นภาษาอังกฤษให้หน่อยครับ"),
        ("mixed", "ช่วย review code ใน pull request นี้ให้หน่อย"),
        ("en", "The hotline is 1234 and it is open until 6pm."),
        ("th", "อากาศวันนี้ร้อนมาก อุณหภูมิ 36 องศาเซลเซียส"),
        ("mixed", "สรุป meeting วันนี้เป็นภาษาไทยให้หน่อย"),
        ("en", "Write a haiku about rain falling on a quiet city."),
    ]
    rows = []
    for i in range(30):
        lang, text = sentences[i % len(sentences)]
        if i >= len(sentences):
            lang2, text2 = sentences[(i * 3 + 1) % len(sentences)]
            text = text + " " + text2
            lang = lang if lang == lang2 else "mixed"
        rows.append(row(text, lang, [], []))
    return rows


def row(text: str, lang: str, labels: list[dict], tags: list[str]) -> dict:
    return {"text": text, "lang": lang, "labels": labels, "tags": tags}


def build() -> list[dict]:
    rng = random.Random(SEED)
    rows = positive_rows(rng) + multi_rows(rng) + hard_negatives(rng) + plain_negatives(rng)
    rng.shuffle(rows)
    out = []
    for n, r in enumerate(rows, start=1):
        rec = {
            "id": f"b-{n:04d}",
            "text": r["text"],
            "lang": r["lang"],
            "labels": r["labels"],
            "source": "synthetic-llm-draft",
            "verified": False,
        }
        if r["tags"]:
            rec["tags"] = r["tags"]
        out.append(rec)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "data" / "benchmark.jsonl"))
    args = ap.parse_args()
    rows = build()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    samples = load(out)
    problems = check_floors(samples)
    if problems:
        print("composition floors violated:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 1
    print(f"wrote {len(samples)} rows to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
