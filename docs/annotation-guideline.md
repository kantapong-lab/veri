# แนวทางการติดป้ายข้อมูล (annotation guideline) สำหรับ holdout_v1

เอกสารนี้ใช้กับผู้เขียนข้อความ (generator) และผู้ตรวจ (reviewer) ของชุดทดสอบ `data/holdout_v1.jsonl` ชื่อ type และ tag เป็นภาษาอังกฤษตามโค้ด

## หลักการทั่วไป

- ติดป้ายเฉพาะสิ่งที่ Layer 1 (regex) ควรตรวจพบตาม `docs/taxonomy.md` มี 6 type: `THAI_ID`, `PHONE`, `EMAIL`, `CREDIT_CARD`, `BANK_ACCOUNT`, `SECRET`
- ข้อมูลทั้งหมดต้องเป็นข้อมูลสังเคราะห์ ห้ามใช้ข้อมูลจริงของบุคคลหรือองค์กร
- span คือตัวค่าเท่านั้น (ไม่รวมคำนำหน้า เช่น "เลขบัญชี") ยกเว้น private key block ที่ครอบทั้งบล็อกตั้งแต่ `-----BEGIN` ถึง `-----END`
- ใน markup ของ generator เขียน span เป็น `[[TYPE|ค่า]]` แถว `hard_negative` และ `clean` ต้องไม่มี markup เลย และห้ามมี `[[` หรือ `]]` เหลือนอก span
- แถวลบแบบ `hard_negative` ต้องติด tag `hard_negative` และ tag ชนิดของมัน (เช่น `order_id`); แถว `clean` ไม่มีตัวเลขหรือสตริงที่คล้ายข้อมูลอ่อนไหว และติด tag `none`
- ตัวเลขไทย (๐-๙) ช่องว่างและขีดคั่น นับเป็นส่วนของค่าที่ติดป้าย

## BANK_ACCOUNT

- เป็นบวก: เลข 10-12 หลักที่มีบริบทโอนเงินหรือบัญชีใกล้เคียง (ก่อนเลข 40 ตัวอักษร หรือหลังเลข 20 ตัวอักษร ในบรรทัดเดียวกัน) เช่น "โอนเข้าบัญชี", "account", "acct", "a/c", "ธนาคาร"
- รวมกรณีสะกดคีย์เวิร์ดผิด (tag `typo_keyword`) และชื่อย่อธนาคาร (tag `bank_short_name`, เช่น กสิกร, SCB) ที่ยังมีบริบทโอนเงินชัดเจน ให้ติดป้ายตามที่ผู้อ่านเข้าใจว่าเป็นเลขบัญชี
- เป็นลบ: เลขพัสดุ (`tracking_number`), เลขคำสั่งซื้อ (`order_id`), เลขตั๋ว, เลขที่ใบเสร็จ ที่ไม่มีบริบทบัญชีหรือโอนเงิน ให้เป็น `hard_negative`
- span คือตัวเลขเท่านั้น
- บริบทที่นับ: คำว่าบัญชี/account และคำสะกดผิดที่พบบ่อย (เช่น acount, accnt, เลขที่บัญช, บ/ช), ชื่อธนาคารและชื่อย่อ, กริยาโอนเงิน (โอน, ชำระ, ยอดเข้า) และพร้อมเพย์ ภายในประมาณ 60 ตัวอักษรก่อนเลขหรือ 40 ตัวอักษรหลังเลข ถ้ามีคำเกี่ยวกับพัสดุ ออเดอร์ ตั๋ว ใบเสร็จ ใบแจ้งหนี้ HN หรือเบอร์โทรอยู่ใกล้เลขมากกว่า ให้ถือเป็นลบ

## THAI_ID

- เป็นบวก: เลข 13 หลักที่ checksum ถูกต้อง (mod 11) ไม่ว่าจะเขียนแบบติดกัน มีขีด มีช่องว่าง หรือเลขไทย
- เลข 13 หลักที่ checksum ผิด ไม่ใช่ `THAI_ID` เสมอ แม้ข้อความจะเขียนว่า "เลขบัตร ปชช." ให้เป็น `hard_negative` ติด tag `invalid_id_checksum_context` และไม่ต้องมี markup
- เลข 13 หลักที่ checksum ผิดยังต้องผ่านตัวตรวจอื่นด้วย ถ้าผ่าน Luhn จะเป็น `CREDIT_CARD` ผู้เขียนต้องไม่สร้างแถวที่ขัดกันเอง (เลข 13 หลักที่ผ่านทั้ง checksum บัตรประชาชนและ Luhn ให้ถือเป็น `THAI_ID`)
- เลข 13 หลักที่ checksum บัตรประชาชนผิด จะเป็น `CREDIT_CARD` ได้ก็ต่อเมื่อขึ้นต้นด้วย 4 และผ่าน Luhn เท่านั้น (บัตร Visa 13 หลัก)
- เลขอื่นที่หน้าตาคล้ายกัน เช่นบาร์โค้ด 13 หลัก ให้ติด tag `barcode13` เมื่อ checksum บัตรประชาชนผิดและไม่ผ่าน Luhn

## SECRET

- เป็นบวก: คีย์รูปแบบจริง (AWS `AKIA`/`ASIA` + 16 ตัว, OpenAI `sk-`, Stripe `sk_live_`, GitHub `ghp_` ฯลฯ) ค่าสุ่มที่ปลอมขึ้น, connection string แบบ `scheme://user:password@host`, และ private key block
- เป็นลบ: ค่า placeholder เช่น `sk-xxxxxxxx` หรือ `YOUR_API_KEY` (`placeholder_secret`), public key (`public_key`), URL ที่ไม่มี password (`url_no_password`)
- git SSH URL เช่น `git@github.com:org/repo.git` ไม่ใช่ SECRET และไม่ใช่ EMAIL (`git_ssh_url`)
- placeholder ที่ตัวตรวจถือเป็นลบ: ตัว x ซ้ำ, ตัวอักษรซ้ำยาว, คำว่า your/example/dummy/changeme/test ในส่วนค่า, password เช่น `password`; public key (ssh-rsa, ssh-ed25519, `BEGIN PUBLIC KEY`) เป็นลบทั้งบล็อก รวมอีเมลในคอมเมนต์ของ key

## EMAIL, PHONE, CREDIT_CARD

- `EMAIL`: ที่อยู่ที่ถูกต้องตามรูปแบบ local@domain.tld ใช้โดเมน `example.com`, `example.org` หรือ `.test` เท่านั้น `@handle` ของโซเชียลและ `git@host:path` เป็นลบ (`handle_not_email`, `git_ssh_url`)
- `PHONE`: เบอร์มือถือ (06/08/09) และเบอร์บ้าน (02, 03-07) รวมรูปแบบ +66, (+66), 66 และ (0) หลังรหัสประเทศ, เลขไทย, ตัวคั่นเว้นวรรค จุด ขีด และวงเล็บรอบรหัสพื้นที่ เลขต่อ (ต่อ, ext, #) ไม่รวมใน span เลขที่ฝังอยู่ในเลขที่ยาวกว่าไม่นับ
- `CREDIT_CARD`: ต้องผ่าน Luhn ใช้เลขบัตรทดสอบสาธารณะหรือ BIN ทดสอบ เลข 16 หลักที่ไม่ผ่าน Luhn เป็นลบ (`invalid_luhn_16`)
- ราคา วันที่ เวอร์ชัน และเวลา (`price_or_date`, `version_or_time`) รหัสสินค้าหรือรหัสที่คล้ายป้ายทะเบียน (`product_code_plate_like`) เป็นลบ

## การใช้ holdout และการอ้างตัวเลข

- แถว holdout ห้ามนำไปปรับ (tune) detector, regex, ค่า threshold หรือ keyword ใด ๆ ถ้าพบข้อบกพร่อง ให้บันทึกเป็น issue และแก้ด้วยข้อมูลหรือกฎใหม่ที่ไม่ได้ดูจากแถว holdout โดยตรง
- `data/regression_unit.jsonl` เป็นชุดสำหรับ CI เท่านั้น เขียนร่วมกับ detector จึงไม่ใช่หลักฐานด้านคุณภาพ
- ตัวเลขคุณภาพ (F1, FPR) อ้างได้เฉพาะจากแถวที่ `verified=true` โดยมีชื่อผู้ตรวจใน `verified_by` และรัน `uv run veri-eval --dataset data/holdout_v1.jsonl --require-verified` ได้ exit 0
- `uv run veri-verify` รายงานผล holdout แยกต่างหากและไม่ทำให้ veri-verify ล้มเหลวเพราะตัวเลข holdout
