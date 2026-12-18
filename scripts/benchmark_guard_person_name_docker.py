"""Exercise the Thai person-name API over HTTP against the local CPU Docker image."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from urllib.request import Request, urlopen

from veri.eval.latency import percentile


NAME = "มาลี สายลม"
SMOKE = f"ผู้ประสานงานชื่อคุณ{NAME} ติดต่อได้ช่วงบ่าย"
PASSAGES = (
    SMOKE,
    "หลังจากประชุมเสร็จ ครูวันดี แก้วสิงห์นำเอกสารไปเก็บในตู้ที่ห้องพักครู",
    "ชื่อผู้รับคือคุณสมชาย ใจดี กรุณาแจ้งเวลานัดหมายด้วย",
    "ต้นกับจูนยืนยันว่าจะกลับมาช่วยตรวจรายการของพรุ่งนี้ก่อนเปิดร้าน",
    "วันศุกร์ฝ่ายบริการส่งรายละเอียดให้ธนพล สร้อยเมฆ และพิมพ์ลภัส แสงวารีตรวจพร้อมกัน",
    "ฝากบอกพี่หมิวว่ากล่องเสื้อสีกรมอยู่บนชั้นข้างประตูด้านหลัง",
    "ใบจองของดร. วิชุดา ร่มสาย มีหมายเหตุว่าขอที่นั่งใกล้ทางออกเพราะเดินไม่สะดวก",
    "บริษัทหมอกเหนือ จำกัด ส่งเครื่องสำรองเข้าคลังแล้ว ทีมซ่อมจะตรวจหลังพักเที่ยง",
    "เจ้าหน้าที่ให้อัปโหลดเอกสารเข้าบัญชี @แก้วหน้าร้าน ก่อนปิดรอบในระบบ",
    "เปลี่ยนรถรับส่งไปจอดฝั่งตลาดใหม่เพราะกำลังซ่อมไฟบริเวณหน้าประตู",
    "รายงานฉบับทดสอบระบุว่าทางร้านเปิดให้จองถึงเวลาเย็นและให้เก็บเลขอ้างอิงไว้ก่อน",
    "จัดเอกสารตามคำขอแล้ว ยังไม่ต้องส่งต้นฉบับไปที่สาขา",
)
CONTEXT = "ห้องต้อนรับเปิดตามปกติ เจ้าหน้าที่เตรียมเอกสารและนำกล่องอุปกรณ์ไปส่งที่อาคารด้านหลัง "
LONG = (CONTEXT * 100)[:1900] + "\n" + SMOKE


def post(url: str, text: str, profile: str) -> dict:
    payload = json.dumps({"text": text, "profile": profile}, ensure_ascii=False).encode()
    request = Request(url, data=payload, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def latency(url: str, passages: tuple[str, ...], count: int, warmups: int) -> dict:
    for index in range(warmups):
        post(url, passages[index % len(passages)], "strict_pdpa")
    durations = []
    for index in range(count):
        started = perf_counter()
        post(url, passages[index % len(passages)], "strict_pdpa")
        durations.append((perf_counter() - started) * 1000)
    return {"requests": count, "warmups": warmups, "p95_ms": percentile(durations, 95)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    strict = post(args.endpoint, SMOKE, "strict_pdpa")
    monitor = post(args.endpoint, SMOKE, "monitor")
    expected = {"start": SMOKE.index(NAME), "end": SMOKE.index(NAME) + len(NAME)}
    assert strict["action"] == monitor["action"] == "MASK"
    assert strict["sanitized_text"] == SMOKE.replace(NAME, "[PERSON_NAME_1]"), strict
    assert strict["mask_map"] == {"[PERSON_NAME_1]": NAME}
    assert monitor["sanitized_text"] == SMOKE and monitor["mask_map"] == {}
    for response, action in ((strict, "MASK"), (monitor, "LOG_ONLY")):
        assert [(d["type"], d["span"], d["action"]) for d in response["detections"]] == [
            ("PERSON_NAME", expected, action),
        ], response
    long_response = post(args.endpoint, LONG, "strict_pdpa")
    assert NAME not in long_response["sanitized_text"] and NAME in long_response["mask_map"].values()
    assert any(
        LONG[d["span"]["start"]:d["span"]["end"]] == NAME
        for d in long_response["detections"] if d["type"] == "PERSON_NAME"
    )
    print("MASK, LOG_ONLY, and long-passage offsets passed over Docker HTTP.", flush=True)

    runs = []
    for index in range(2):
        runs.append(latency(args.endpoint, PASSAGES, 600, 20))
        print(f"Short-passage run {index + 1} p95 {runs[-1]['p95_ms']:.2f} ms", flush=True)
    long_run = latency(args.endpoint, (LONG,), 30, 3)
    print(f"{len(LONG)}-character run p95 {long_run['p95_ms']:.2f} ms", flush=True)
    result = {
        "image": "veri:person-name-int8-local",
        "workload": "fresh synthetic Thai passages via CPU Docker HTTP",
        "smoke_checks": ["strict_pdpa_masking", "monitor_log_only", "long_passage_offsets"],
        "short_passages": len(PASSAGES),
        "short_passage_characters": [min(map(len, PASSAGES)), max(map(len, PASSAGES))],
        "short_runs": runs,
        "long_passage_characters": len(LONG),
        "long_run": long_run,
        "p95_target_ms_exclusive": 25,
        "short_p95_pass": all(run["p95_ms"] < 25 for run in runs),
        "long_p95_pass": long_run["p95_ms"] < 25,
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
