# MY STORY AI — хувийн онлайн туршилтын интерфейс

2026-12-16. Суурь: `candidate/full-cloud-20261211` (`e9432db848585bc21ed36b4590b6f4a0ca974964`).

## Нэмсэн зүйл

- Зөвхөн sandbox entry-д үндсэн нүүрнээс номын туршилтын захиалга (`/sandbox`) болон аудио ном (`/sandbox/audio`) руу шилжинэ.
- Аудио туршилт бэлэн үед 1–10 дугаараар өмнөх idempotent захиалгын API-г ашиглана. Төлвийг тусад нь GET-аар шалгаж болно.
- Зөвхөн баталгаатай `ASSEMBLED_TEST` receipt ирэхэд EPUB болон WAV хүргэлтийн холбоос, аудио тоглуулагч гарна. Дутуу, өөр багцын, алдаатай receipt-ээр хүргэлт нээгдэхгүй. Файлын checksum ба order эрхийг өмнөх backend бүр шалгана.
- Нууц түлхүүр, гэр бүлийн мэдээлэл, зураг, нэр, бодит төлбөр, AI дуудлага нэмээгүй. Хуучин private Basic Auth, same-origin POST, серверийн аудио flag, checksum, no-store, noindex, nonce CSP, release/checkout хаалтыг хэвээр хадгалсан.

## Баталгаажуулалт

`node --test cloud/test_sandbox_audio_ui.mjs cloud/test_preview.mjs cloud/test_sandbox_intake.mjs cloud/test_full_build.mjs cloud/test_sandbox_book.mjs cloud/test_order_queue.mjs cloud/test_sandbox_audio.mjs cloud/test_private_audio_preview.mjs`

Node 24.24.0: 39 PASS, 0 FAIL, 5 SKIP. 5 шинэ UI тест нь auth, HTTPS, default-off, CSP, клиент үйлдлийн mock DOM болон бодитоор үүсгэсэн Worker entry-ийн route-ыг шалгана. 5 skipped тестэд өмнө архивласан бодит WAV/EPUB fixture шаардлагатай. R2-shaped double болон SQLite нь Cloudflare-ийн бодит орчин биш. Browser E2E, actual D1/R2, бодит AI болон live deploy хийгдээгүй.

## Дараагийн онлайн алхам

1. Cloudflare-ийн Workers, D1, R2, Billing зөвшөөрлийг авах; одоо буй `my-story-ai-sandbox` Worker, active version, bindings, quota-г read-only шалгах.
2. V7-ийн бодит HTTPS auth/номын замыг өмнөх `cloud/live_delivery_probe.mjs`-ээр зохих private session-д шалгах. Өмнөх хувилбарын эх код, D1 bookmark, R2 metadata-г хадгалаад, зөрүү байвал зогсоно.
3. Өмнөх EXEC31 checksum-bound operator import-аар яг тохирох audio EPUB/WAV-г баталгаажуулах. Эх R2 staging файлыг дарж бичихгүй. Бодит зардал $0 байх боломж шалгагдаагүй бол өөрчлөхгүй.
4. Зөвхөн шинэ candidate-ийг хувийн sandbox-д upload, deploy хийж, шаардлагатай нөхцөл хангагдвал audio flag-уудыг асаана. Бусад хамгаалалт, existing secret/D1/R2 binding-ууд, checkout/release=false хэвээр.
5. Одоо байгаа болон шинэ захиалгын expiry/denial/GET/HEAD/range, EPUB/WAV digest, UI нэвтрэлт/таталт/тоглуулалтыг бодит HTTPS дээр шалгана.

Бодит хэрэглэгчийн бүртгэл, хүүхдийн хувийн мэдээлэл, генераци, кино, төлбөр, олон нийтэд хүргэх үйлчилгээ нь тусдаа үйлдвэрлэлийн acceptance шаардлагатай. Энэ салбар нь private synthetic UI candidate; бүрэн үйлдвэрлэлийн систем гэж зарлахгүй.
