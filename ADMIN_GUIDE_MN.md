# EXECUTION 06 — төлбөр, үнэ, буцаан олголт, хэвлэлийн PDF, нууцлал (локал туршилт)

> Дараах ажиллагаа нь API болон автомат тестээр шалгагдсан; **вэб UI-д холбогдоогүй**. Бодит банк, QPay, хэвлэлийн газартай холбож шалгаагүй. Бодит мөнгөн гүйлгээ энэ программд хийгддэггүй.

**Үнэ.** Админ `POST /api/admin/price {"price_mnt": 7500}` (0–1,000,000 бүхэл тоо). Үнэ захиалга үүсэх мөчид захиалгад хадгалагдана; дараа нь үнэ өөрчлөгдсөн ч хуучин захиалгынх хэвээр. Хэрэглэгч `GET /api/price`-аар харна.

**Нэхэмжлэх.** Хэрэглэгч `POST /api/orders/<id>/invoice {"provider":"BANK_TRANSFER"}`. Нэг захиалгад нэг л идэвхтэй нэхэмжлэх; дахин дуудахад ижил нэхэмжлэх буцна. `BANK_TRANSFER` нь оператор `STORY_BANK_INSTRUCTIONS` (дансны нэр, дугаар, банк) тохируулсан үед л идэвхжинэ; үгүй бол `LIVE_PAYMENT_BLOCKED`. `QPAY` үргэлж `LIVE_PAYMENT_BLOCKED` (merchant гэрээ, нэвтрэх эрх, баталгаатай API баримт байхгүй). `SANDBOX` нь зөвхөн `STORY_PAYMENT_SANDBOX=1` үед ажиллах тест горим бөгөөд `SANDBOX_PAID` гэсэн тусдаа төлөвтэй.

**Төлбөр баталгаажуулах (админ).** Банкны хуулгаас гүйлгээг өөрөө шалгаад `POST /api/invoices/<id>/confirm-bank {"bank_txn":"<гүйлгээний дугаар>","amount_mnt":<нэхэмжлэхтэй яг тэнцүү дүн>}`. Дүн зөрвөл, гүйлгээний дугаар өмнө нь өөр нэхэмжлэхэд ашиглагдсан бол татгалзана. Хэрэглэгчийн screenshot, мессеж, AI-ийн дүгнэлт нь нотолгоо биш; хүлээн авах endpoint байхгүй. Энэ нь админы гараар баталгаажуулалт (attestation) бөгөөд банктай автомат тулгалт биш. Баталгаажсан захиалга `PAID` болж build хийх эрх нээгдэнэ. Хуучин `Туршилтыг зөвшөөрөх · төлбөргүй` сонголт хэвээр, гэхдээ төлбөртэй/буцаагдсан захиалгад ашиглагдахгүй.

**Буцаан олголт.** Хэрэглэгч `POST /api/invoices/<id>/refund {"reason":"…"}` → админ `POST /api/invoices/<id>/refund-decision {"approve":true|false,"note":"…"}`. Зөвшөөрвөл захиалга `REFUNDED` болж build хориглогдож, хэрэглэгч файл татах эрхгүй болно. **Энэ нь зөвхөн бүртгэл**: мөнгийг админ программаас гадна өөрөө буцаана. Татгалзвал захиалга өмнөх төлөвөө хадгална.

**Зөвшөөрлөө эргэн авах.** Асран хамгаалагч `POST /api/children/<id>/withdraw-consent` → тухайн хүүхдийн бүх захиалгын файл, зураг, асуулга, ноорог, профайл устна. Идэвхтэй job байвал татгалзана. Төлөгдсөн нэхэмжлэх нь санхүүгийн бүртгэл (захиалгын ID, дүн, лавлах код; хүүхдийн мэдээлэлгүй) болж хадгалагдана; төлөгдөөгүй нь цуцлагдана. SSD/OS journal/өмнөх backup дээрх forensic устгалыг баталгаажуулдаггүй.

**Хэвлэлийн PDF.** Build бүр `print` файл (216×216 мм = 210 мм хайчилсан хэмжээ + 3 мм bleed; TrimBox/BleedBox, 10 мм аюулгүй бүс) үүсгэнэ. `print_preflight` талбар нь **файлаас хэмжсэн** үр дүнг харуулна: хайрцаг, аюулгүй бүс, фонт суулгалт, зургийн бодит DPI, фонтын лиценз. `preflight_pass=true` нь автомат шалгалт; хэвлэлийн газрын зөвшөөрөл биш. Одоогийн AI adapter 1024×1024 зураг хүсдэг тул 5.5 инч зураг дээр ≈186 DPI гарч, 300 DPI шалгалт **унана** (blockers-д бичигдэнэ). Зургийг том болгох, зургийн хэмжээг багасгах, эсвэл DPI-ийн босгыг хэвлэлийн газартай тохирох нь эзэмшигчийн шийдвэр. Өнгө нь RGB (CMYK/ICC хөрвүүлэлтгүй); зураг bleed хүртэл өргөтгөгдөөгүй, зөвхөн дэвсгэр өнгө.

**Хамгаалалт.** Нэвтрэхэд нэг хэрэглэгчийн нэрээр 15 минутад 5 удаа алдвал түр түгжинэ (HTTP 429; байхгүй нэрэнд ижил хариу). Бүртгэлийн хурд цагт 20. Энэ нь нэг процессын санах ойд ажиллана, дахин ачаалахад арилна.

---

> EXECUTION 05: Шинэчилсэн зурагтай дүр, асуулга, нууцлал, launcher болон бодит хязгаарын заавар: [PERSONALIZED_CHARACTER_MN.md](PERSONALIZED_CHARACTER_MN.md). Өмнөх release-ийн мэдээлэл нь түүхэн; зөрүүтэй бол EXEC05 зааврыг баримтална.

> **EXECUTION 02:** Шинэ нэгдсэн `FREE_CF_BOOK` туршилтын горимын заавар: [LIVE_BOOK_FACTORY_MN.md](LIVE_BOOK_FACTORY_MN.md). Өмнөх V4/LOCAL_PILOT баримт бичгийг түүхэн эх сурвалж болгон доор хадгалсан. Бодит AI, browser E2E, арилжааны эрх баталгаажаагүй.

# Админ — локал туршилтын хяналт
- Админ үүсгэх: серверийг зогсоогоод `python studio.py --init-admin localadmin`. Нууц үгийг терминалын prompt-д өгнө, кодод бичихгүй. Default admin/password байхгүй.
- Захиалга APPROVED болсон үед зөвхөн `Туршилтыг зөвшөөрөх · төлбөргүй` сонго. Бодит банкны гүйлгээ, QPay, refund байхгүй.
- BOOK_REVIEW үед PDF/Flipbook шалгаж fixture номын техник гаргалтыг зөвшөөрнө. Live AI номын release gate нээлтгүй; профессионал review байхгүй.
- Дутуу ажил: `PREVIEW_FAILED`-д дахин preview; `BUILD_FAILED`-д өмнө амжилттай үүссэн хуудас хадгалагдаж retry. Restart үед RUNNING job INTERRUPTED болно; автомат remote retry хийхгүй. QUEUED нь хадгалагдана.
- Нөөцлөхийн өмнө серверийг бүрэн зогсоо. `python backup.py backup data private-backup.zip`. Restore: `python backup.py restore private-backup.zip restored-data`; шинэ хоосон зам шаарддаг. ZIP шифрлэгдээгүй, зохиомол pilot-оос өөр өгөгдөлд хэрэглэхгүй. Backup устгалын retention тусдаа.
- Судалгааны анхны JSON/SQLite/PDF/XLSX/ZIP олдвол `python research_import.py PATH`. Quarantine receipt үүснэ; үндсэн сан автоматаар өөрчлөгдөхгүй. Мэргэжлийн, лицензийн, source/claim/topic ID mapping шаардлагатай.
- `STORY_ENABLE_AI=0` default. Live интеграцад зөвхөн synthetic reference, explicit consent/confirmation, free-plan attestation, model availability, cap хэрэгтэй. Нэг бүтэн урсгал 15 image attempt хүртэл. Free quota-г API key-аар таамаглахгүй. Ажлын орчинд API key/GPU байгаагүй. Runtime UI-д live сонголт зориуд нээлгүй үлдээсэн; API adapter path NOT_RUN. Paid fallback бүртгэгдээгүй. V4-ийн тусдаа кодын live сонголт, real photo control-ыг одоогийн интеграцын PASS гэж үзэхгүй.
- Cloudflare official model: https://developers.cloudflare.com/workers-ai/models/flux-2-klein-4b/ ; free plan official pricing: https://developers.cloudflare.com/workers-ai/platform/pricing/ ; FLUX.2 Klein 4B local weights Apache 2.0: https://github.com/black-forest-labs/flux2 . Бодит аккаунтын free status, output rights, quota, privacy тусдаа батлах ёстой.
