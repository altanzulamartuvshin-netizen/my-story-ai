# W10 — Бодит зураг үүсгэх саадын шалгалт

**Одоогоор бэлэн биш. Шинээр турших зөвшөөрөгдсөн зураг: 0. Production NOT_READY.**

W09 canonical commit `32bac2585b7ea6c2f530ed157bf81a6ef067aa46`, tree `1827ed86a2826a34bc8789c87dd2bc7b332e6a3c`-аас үргэлжлүүлэв. Candidate: `codex/w10-real-generation-blocker-recovery-20261205`. Шинэ application module, UI, inference runner нэмээгүй. Өмнөх 459 model call, benchmark болон browser regression-ийг давтаагүй.

## Бодитоор тогтоосон зүйл

| Шалгалт | Үр дүн / хязгаар |
|---|---|
| Шинэ Windows backup хүрээ | 17 ZIP; 16 SQLite member нь 6 ялгаатай судалгааны сан. `orders`/`usage`/`approvals`/`ledger` хүснэгтгүй. 49 metadata JSON-д live order хэлбэртэй бүртгэл 0. Нарангийн manifest нь зурагны хэштэй боловч live approval/ledger биш. |
| Windows нэмэлт source scope | `.venv/parent-source`, `.venv/parent-print`, нэр заасан backup/project/model байршлууд. W07-ийн 10 хүрээг original order хайхаар дахин шалгаагүй. |
| Ажиллаж байгаа WSL | `/home`, `/opt`, `/workspaces` дотор нэрээр хязгаарласан depth-5 шалгалт; MyStory/gol-ai data олдоогүй. Нэг permission error бүртгэгдсэн. `comfyui` нэр нь skills catalog дотор байгаа болохоос ажиллах generator-ийн нотолгоо биш. |
| Өмнөх existing Codespace | `refactored-capybara-4q7qrw79jwxvfqqq`, түүхэн repo `gol-ai-workspace`. Read-only GET-д CLI-ийн `codespace` scope дутуу. Одоогийн state/data **UNKNOWN_AUTH_BLOCKED**; устсан гэж дүгнээгүй. Start/resume/create, auth scope expansion хийгээгүй. |
| GPU / local generator | RTX 3060 12 GiB, CUDA metadata ажилласан. Шалгасан environment-д `diffusers` байхгүй, cache-д generation `model_index.json` олдоогүй. Шинэ weights/framework татсангүй, weights ачаалаагүй. Ажиллах local generator/reference/mask capability **NOT_READY/UNVERIFIED**. Энэ нь бүх дискийг бүрэн шалгасан гэсэн үг биш. |
| Cloudflare | Existing owner connector-аар account/model/schema/subscription/usage metadata уншигдсан. FLUX.2 klein 4B catalog/schema боломжтой. Энэ нь application token сэргэсэн эсвэл AI Run эрх / бодит generation ажилласан гэсэн баталгаа биш. |
| Provider usage snapshot | `2026-12-05T10:45:49.552Z`: өнөөдрийн analytics row 0; lag байж болно. Subscription response-д зөвхөн R2 Paid; Workers Paid харагдаагүй. Анхны order/account холбоо тулгагдаагүй. |
| Application quota | Түүхэн checkpoint **20/20**. Live ledger олдоогүй, хүчинтэй нэмэлт headroom нотлогдоогүй. Provider free allowance нь энэ хязгаарыг арилгахгүй. |

Backup болон WSL хайлт нь тодорхой хүрээтэй. Олдоогүйг бүх машин, бүх хадгалалтад байхгүй гэж тайлагнаагүй. Raw DB, захиалгын хувийн өгөгдөл, credentials, операторын тэмдэглэл Git-д оруулаагүй.

## Бэлтгэсэн бодит reference хувилбар

Зөвхөн түүхэн owner-approved master/angle-ийн SHA-256-тай таарсан pixels ашиглав. W09-ийн `reference_sheets.py` болон яг 511px provider transform-ийг дахин ашигласан. Эх зургууд өөрчлөгдөөгүй.

- **A: нэг tight-body sheet** — хоёр өнцгийн үс, гар, хувцас, гутлыг хадгалсан crop. Wire panel-ийн өндөр 236 → **468px**. [511px sheet](68819cb0fd8a000a522be8ce7b4f5d10a9a28f49a5180fa49d53b6a89b9e67e6-511.png).
- **B: A + нүүр/үсний detail sheet** — бүтэн биеийн лавлахыг хасаагүй, нэмэлт нэг slot ашиглана. [511px detail](229ec2ba40b2a511b9e91f845a65edac84beb5710f1311b9679452936ffd6f6d-511.png).
- 4 standalone crop, 2 full sheet, 2 wire sheet; source SHA, crop/focus bounds, layout, entity mapping, derived SHA, лицензтэй font receipt нь [manifest](reference-candidates.json)-д байна.

Тоон хэмжээ болон pixel transform шалгалт PASS. Агентын харааны ажиглалт **AI_ADVISORY_ONLY**; crop approval, exact-511 хүний readback **PENDING**. Identity болон sheet-ээр үүсгэх бодит чанар **UNKNOWN**. Ээж, өрөө, цаасан шувуу, жижиг хэрэгслийн лавлах дутуу хэвээр. Cover provenance HOLD-ийг арилгаагүй, бусад хуудсыг approved canon болгон ашиглаагүй.

## 07 / 09 / 10-р хуудасны туршилтын багц

[Гурван DRAFT оролт](page-trial-inputs-draft.json) нь бодит page SHA, эх монгол өгүүлбэр, өмнөх/дараах үйл явдал, W09 storyboard/contract digest, reference slot, acceptance-тай. Live order/review digest нь олдоогүй тул null; хуучин туршилтын contract нь production approval биш. Missing reference-үүд null; илгээхэд бэлэн request биш.

| Хуудас | Бодит туршилтаар шалгах гол зүйл | A slot санал | Тооцоолсон neurons |
|---|---|---:|---:|
| 07 | Ээж тууз авчрах, урагдсан эвхмэл цаас, харилцан анхаарал | child sheet + mother + room + craft/tape detail = 4 | 125.68 |
| 09 | Зассан эвхмэл шувууны далавчинд цэнхэрээр зурах, tool contact | child sheet + room + craft/tool detail = 3 | 120.31 |
| 10 | Зассан цаасан шувууг ижил цонхны дэргэд тавих; нэмэлт хөлгүй анатоми | child sheet + room + craft = 3 | 120.31 |

Жижиг craft/tool detail sheet-үүд **бодитоор байхгүй**, reference approval/readback дутуу. Нягтруулахад жижиг зүйл харагдахгүй бол BLOCKED. B хувилбарт page07 5 slot шаардлагатай тул 4-slot provider дээр **BLOCKED**; лавлахыг чимээгүй хасахгүй. Page09/10 B тус бүр 4 slot, 125.68 neurons болох боломжтой ч одоогоор бэлэн биш.

1024² output-ийн 4 tile × 26.05, ≤511px reference бүр 5.37 neurons гэсэн [одоогийн Cloudflare үнийн баримтаар](https://developers.cloudflare.com/workers-ai/platform/pricing/) A-ийн гурван candidate **366.30 neurons** гэж тооцоолов. 10,000 neurons/day free allocation-д багтаж, тухайн үеийн usage/free-plan/эрх/хүчинтэй application quota дахин батлагдсан нөхцөлд нэмэлт төлбөр $0 байж болно. Одоогийн snapshot нь reservation биш, billing guarantee биш. Paid fallback зөвшөөрөхгүй. [Дэлгэрэнгүй нөхцөл](provider-quota-and-trial-plan.json).

**Одоогийн боломж 0.** Бүх саад арилж, яг эцсийн input SHA-д эзэн шинэ зөвшөөрөл өгсөн тохиолдолд эхлээд page10 **нэг** candidate, үр дүнг хүн шалгасны дараа page09, page07 тус бүр нэгийг санал болгож болно. Нийт дээд санал 3, automatic retry 0. Энэ санал нь quota reset, шинэ order эсвэл connector-оор шууд guard тойрох зөвшөөрөл биш. Одоогийн 20/20 өөрчлөгдөөгүй тул зөвхөн provider headroom олдох нь хангалтгүй.

Mask adapter байхгүй. Reference-based full-scene candidate нь хүүхэд/орчны бусад pixels өөрчлөгдөхгүйг батлахгүй. Зөвхөн mask доторх өөрчлөлт заавал шаардлагатай бол тэр зам **BLOCKED** хэвээр. Бүх эх зураг, бусад хуудас, 143 release gate-ийг хадгална.

## Үлдсэн саад ба эзний шийдвэр

1. Existing Codespace эсвэл өөр бодит backup-аас анхны `orders.sqlite3`, холбогдох Studio DB, order/approval/review digest/usage ledger-ийн **read-only export** хэрэгтэй. Токен чат/Git-д оруулахгүй. Codespace эхлүүлэхэд $0 нөхцөл тодорхойгүй бол тусдаа зөвшөөрөлгүй start/resume хийхгүй.
2. Байгаа зохиомол ээж, өрөө/цонх/тавилга, урагдсан→зассан→цэнхэр далавчтай craft, тууз/tool-ийн бодит лавлахыг эх сурвалж, SHA-тай нь эзэн батлах хэрэгтэй. Байхгүйг зохиомлоор APPROVED болгохгүй.
3. Original 20/20 болон approval/ledger-ийг тулгах; хүчинтэй quota/execution permission байхгүй бол цааш ажиллуулахгүй. Reset, limit өсгөх, шинэ захиалгаар тойрох зам хэрэгжүүлээгүй.
4. Crop/sheet хүний readback, storyboard/lock approval, packed-sheet strict policy, provider app credential/AI Run permission, яг input-д хамаарах шинэ зөвшөөрөл дутуу. Identity/calibration/holdout болон cover HOLD шийдэгдээгүй.

[Recovery decision](recovery-decision.json) нь тус бүрийн шалтгаан, read-only дараагийн боломжийг тэмдэглэнэ. Хүний үнэлгээг шинээр бөглөөгүй. **16 дүрийн утга, 3 зохиолын үнэлгээ, 58 case болон W09-ийн хамгаалсан table hash-ууд хэвээр** ([preservation](preservation.json)).

[Studio](http://127.0.0.1:8776/studio) HTTP 200, өмнөх review-only runtime-ийг солихгүй ажиллуулсан. Энэ W10-д UI өөрчлөөгүй тул өмнөх browser/test suite-ийг давтаагүй. [Offline artifact verifier](verify_evidence.py) нь crop pixels, source/wire SHA, input digest, slot overflow, cost/quota binding-ийг шалгана; энэ PASS нь бодит generation, identity эсвэл зураг засагдсан гэсэн PASS биш.

**Шинэ AI зураг 0 · inference/model call 0 · reservation 0 · paid API call 0 · download 0 · нэмэлт зардал $0.** Cloudflare-д зөвхөн metadata GET болон analytics GraphQL query уншсан; AI Run endpoint дуудаагүй. Main/өмнөх candidate merge, deploy, ledger/approval/үнэлгээний write хийгээгүй.
