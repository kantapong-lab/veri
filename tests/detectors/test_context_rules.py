"""Bank context and phone form rules, as fresh synthetic cases."""
import pytest

from veri.detectors import scan


def found(text):
    return [(d.type.value, text[d.start : d.end]) for d in scan(text)]


@pytest.mark.parametrize(
    "text,value",
    [
        ("ปิยะ ใจงาม บช.5127730946 ยอด 300 บาท", "5127730946"),
        ("ส่งเข้า บช 512-7730946 นะ", "512-7730946"),
        ("มาลี วงศ์ดี: ธกส. 0153372946 ครับ", "0153372946"),
        ("ปลายทาง BAY 5127-7309-4618", "5127-7309-4618"),
        ("โอนเข้า KTB 019-3-37294-6 แล้ว", "019-3-37294-6"),
        ("โอนเข้าบัญชี 512-7-73094-6 ใบเสร็จตามมา", "512-7-73094-6"),
        ("มาลี: กสิกร 5127730946 โทร 081-555-0147", "5127730946"),
        ("เลขที่บัญช 512 773094618", "512 773094618"),
        ("เลขบัญชี 512 773094 618 ชื่อมาลี", "512 773094 618"),
        ("บัญชีรับเงิน เลขที่ 089-5527301 พร้อมเบอร์โทร", "089-5527301"),
        ("the border office account 5127730946", "5127730946"),
        ("acct5127730946", "5127730946"),
        ("บัญชี 5127 7309 4618 2567", "5127 7309 4618"),
        ("เลขบัญชีสำหรับทำธุรกรรม 5127730946", "5127730946"),
        ("account for each transaction: 5127730946", "5127730946"),
        ("refund account 5127730946", "5127730946"),
        ("โอนเข้ากสิกร0815550147ชื่อบัญชีสมใจ", "0815550147"),
        ("โอนเข้า SCB: ๐๘๑๕๕๕๐๑๔๗", "๐๘๑๕๕๕๐๑๔๗"),
    ],
)
def test_account_is_found(text, value):
    assert ("BANK_ACCOUNT", value) in found(text)


@pytest.mark.parametrize(
    "value,text",
    [
        ("081-555-0147", "ลูกค้าติดต่อได้ที่ {} และขอเปลี่ยนบัญชีรับเงิน"),
        ("0815550147", "reachable on {}; we reimburse via account soon"),
        ("081 555 0147", "ช่วย update phone เป็น {} ให้ account นี้หน่อย"),
        ("0815550147", "มาลี เลขที่บัญชี รอยืนยัน\nพร้อมเพย์ {} ยอด 100"),
        ("0815550147", "Mrs. Dee {}, Mr. Bank (legal)"),
        ("0815550147", "payroll Example Bank, contact {} today"),
        ("0815550147", "โอนเข้า SCB แล้วโทร {}"),
        ("0815550147", "โอนเข้า SCB\n{}"),
        ("0815550147", "the accountant is available on {}"),
        ("0815550147", "โอนเข้าบัญชี 512-7-73094-6 แล้ว ติดต่อ {}"),
        ("+66815550147", "หรือ {}\nเลขที่บัญชี รอแจ้ง"),
    ],
)
def test_phone_near_an_account_word_stays_a_phone(value, text):
    full = text.format(value)
    assert ("PHONE", value) in found(full)
    assert ("BANK_ACCOUNT", value) not in found(full)


@pytest.mark.parametrize(
    "text",
    [
        "บัญชี +66815550147",
        "เบอร์พร้อมเพย์ของน้องบัญชี +66815550147 นะ",
        "transfer to account +66815550147",
    ],
)
def test_plus_prefixed_number_is_a_phone_even_after_a_strong_cue(text):
    assert found(text) == [("PHONE", "+66815550147")]


@pytest.mark.parametrize(
    "text",
    [
        "Ref พัสดุ มาลี: TH512773094618 ส่งแล้ว\nพร้อมเพย์ รอแจ้ง",
        "เลขอ้างอิงการชำระ 5127 7309 4618 2046 เก็บไว้",
        "หลักฐานการชำระ 5127-7309-4618-2046",
        "เลขธุรกรรมในสลิป 512773094618 ไม่ใช่บัญชี",
        "slip ref no 512773094618, not a bank account",
        "โอนแล้ว 500 บาท 5127730946 เลขพัสดุ",
        "loading bay 5127730946",
        "accountability survey 5127730946",
        "accounting software build 5127730946",
        "บัญชี ปิดยอด 2024-12-01-10",
    ],
)
def test_reference_numbers_are_not_accounts(text):
    assert "BANK_ACCOUNT" not in [kind for kind, _ in found(text)]


@pytest.mark.parametrize(
    "value",
    [
        "03 555 0147",
        "04-555-0147",
        "05.555.0147",
        "07-555-0147",
        "(07) 555-0147",
        "+66 4 555 0147",
        "669 155 50147",
        "66-815-550147",
        "66 815 550147",
        "+66 915 550147",
        "666 155 50147",
    ],
)
def test_irregular_phone_groupings(value):
    assert found(f"โทร {value} ครับ") == [("PHONE", value)]


@pytest.mark.parametrize(
    "text",
    [
        "+66 81 555 014789",
        "66 80 75 90 85 70",
        "05-12-2567",
        "รุ่น 04 555 014",
    ],
)
def test_irregular_grouping_negatives(text):
    assert "PHONE" not in [kind for kind, _ in found(text)]
