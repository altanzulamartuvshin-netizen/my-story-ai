# W11 — Анхны өгөгдлийн тулгалт ба page10 туршилтын нөхцөл

**Анхны өгөгдөл: RECOVERED_RECONCILED_SNAPSHOT. Бодит шинэ generation: BLOCKED, зөвшөөрөгдсөн зураг 0. Production NOT_READY.**

Candidate: `codex/w11-original-reconciliation-20261205`. Base commit `0a6863ce4cde200a72fd13b087e404e0739fe226`, tree `8be956d18d2fafa6efdcd77efb30c6302e97bf8d`.

## Сэргээсэн нотолгоо

`MY_STORY_ORIGINAL_RECOVERY_pub_3vog.zip` (16,761 bytes)-ийн SHA-256 **489264937c1e42f493e5e9be6e8619a3a2d6becf4dd30a5313180015fff7d23e** яг таарсан. Зөвхөн энэ өгсөн архивыг шалгасан; Windows backup хайлт, Codespace нэвтрэлт, өмнөх benchmark-ийг давтаагүй.

Архивын `orders.sqlite3`, `studio.sqlite3`-ийг тусгаарласан ignored `.venv/w11-original-recovery/…` дотор, **read-only + immutable** горимоор тулгав. Одоогийн Studio сан дээр импортлоогүй, дарж солиогүй. SQLite, ZIP, token, session, password hash, raw order ID болон хувийн тэмдэглэл Git-д ороогүй.

| Тулгалт | Бодит үр дүн |
|---|---|
| Архивын SHA / manifest-ийн DB SHA | PASS |
| SQLite integrity | 2/2 PASS |
| Анхны engine/Studio order | 1/1 холбоос таарсан; хоёр талд BOOK_REVIEW |
| Түүхэн checkpoint-ийн asset metadata | 18/18 SHA таарсан |
| Одоо байгаа 15 бодит PNG | 15/15 pixels-ийн SHA recovered metadata-тай таарсан |
| Master/angle approval | Revision 2, source болон plan binding PASS |
| Story approval | Дахин тооцоолсон анхны plan SHA-тай таарсан; 12 өгүүлбэр verified PDF эхтэй таарсан |
| Book preview approval / visual-review hash | Зассан preview-ийн SHA-тай хоёулаа таарсан |
| Review digest | Одоо байгаа `character_qa.review_digest`-ээр дахин тооцоолж PASS |
| Image receipts / usage ledger | 20/20, бүгд ASSET_VALIDATED, HTTP 200 бүртгэлтэй; нэг анхны order-т холбоотой |
| Одоогийн image metadata / receipt холбоос | 18/18; сольсон angle, cover-ийн хуучин 2 receipt мөн хадгалагдсан |
| Payment / final review | PILOT_AUTHORIZED, invoice 0; **NOT_REVIEWED** |

Recovered order нийт 23 asset metadata-тай. Архивт зураг/PDF-ийн bytes байхгүй. Дээрх 18 checkpoint hash болон 15 локал PNG шалгалтыг бүх 23 файлын bytes сэргэсэн мэт тайлагнаагүй. Ledger-ийн receipt-ID foreign key байхгүй тул count/order холбоосын snapshot тулгалт нь provider billing-ийн бие даасан баталгаа биш.

[Бүрэн тулгалт](original-reconciliation.json), [шалгалтын үр дүн](reconciliation-verification.json), [төлөвийн шинэчлэл](status-transition.json). Өмнөх W07–W10 нотолгоог өөрчлөөгүй; **BLOCKED_ORIGINAL_DATA-ийг зөвхөн энэ snapshot-ийн хүрээнд хаасан**. Одоогийн remote Codespace storage эсвэл snapshot-оос хойших өөрчлөлт шалгагдаагүй.

## Хавтасны үнэн зөв provenance

Character approval-ийн `cover_sha256`, `sample_sha256` null, `story_sample:false` нь 12 хуудастай номын урсгалтай нийцнэ. Character approval-ийн дараа cover + page01 + page02 preview үүсэж, түүнийг тусдаа approval hash-аар баталсан. Зассан preview SHA: `9e2c38f29cbd36fd206394c4c7fcbb95d2d143d0edd067c508b1660c1f58611f`.

Хуучин cover нь master + angle, харин одоогийн `r2-cover_candidate.png` нь **зөвхөн master** ашигласан receipt-тэй. Энэ нь `repair_book_preview_cover`-ийн бодит `[master]` замтай нийцэж, current asset SHA болон receipt reference metadata таарсан. Тусдаа preview approval хүчинтэй боловч хоёр-reference quality шаардлагыг хангахгүй: **HOLD_CONFIRMED_MASTER_ONLY_REPAIR**, `reference_ok:false`, `technical_pass:false`, final visual review **NOT_REVIEWED** хэвээр. Хуурамч angle нэмээгүй, policy-г өөрчлөөгүй.

Нэмэлт хязгаарлалт: түүхэн wire PNG bytes архивт байхгүй. Түүхэн master wire SHA `8d107c…` байхад current encoder-ийн дахин гаргасан SHA `8f0ef4…` байна. Эх master SHA таарсан ч encode зөрүүний шалтгаан тогтоогдоогүй; **UNKNOWN**. Үүнийг encoder-ийн ялгаа гэж баталсангүй, эсвэл өгөгдөл хуурамч/өөр reference ашигласан гэсэн нотолгоо болгосонгүй. Хоёр хэшийг тусад нь хадгалсан. [Cover provenance](cover-provenance.json).

## Лавлахын бодит шаардлага

[Reference шаардлага](reference-requirements.json)-д source/crop/wire SHA, дүр/эд зүйл/орчны canon, төлөв, операторын approval-д шаардлагатай мэдээллийг тодорхойлов.

- **Ээж:** нүүр, үс, хувцас, биеийн харьцаа, хүүхэдтэй харьцах хэмжээ, гар/харилцааг шалгах зохиомол лавлах. Page07/08/12-д нэг дүр байна. Одоогоор UNKNOWN/PENDING; төрхийг зохиож батлаагүй.
- **Өрөө:** эзэн canonical өрөө/цонх/тавилгаа сонгоно. Cover/page02/page10-ийн зөрүүтэй цонхноос автоматаар аль нэгийг зөв гэж сонгоогүй. Цонхны хэсэг, хүрээ, тавцан, ширээ/тавилгын холбоосыг тодорхойлж батална; camera/pose болон зөвшөөрөгдсөн байрлалын өөрчлөлт чөлөөтэй.
- **Цаасан шувуу:** нэг эвхмэл хийц, цаасан материал, цагаан суурь, fold pattern, tear/repair байрлал болон цэнхэр тэмдэглэгээ. W08-ийн `folding → torn → repaired → blue_wings` төлөвийг ашиглах шаардлага; design/reference нь PENDING. Салхинд далавч хөдөлсөн ч амьтан болон хувирахгүй. Хавтаснаас object crop сонгож болох эсэхийг эзэн тусад нь шийднэ; preview approval нь object-lock approval биш.
- **Тууз:** page07/08-ийн хэрэгсэл болон дараах хуудсанд үлдэх засварын шинжийг батлах шаардлага. Page10-д нэмэлт туузны эд зүйл эсвэл ээжийг хүчээр оруулахгүй.

## W10 A sheet ба page10

W10-ийн A sheet-ийг **өөрчлөгдөөгүй bytes-аар дахин ашиглах нөхцөл** бэлэн. Master/angle-ийн source SHA анхны recovered approval-тай таарсан. Sheet-ийн full/wire SHA, crop, layout, entity mapping нь [A readiness](sheet-A-readiness.json)-д холбогдсон. Хоёр өнцөг нь нэг хүүхдийг дүрсэлнэ; output collage биш. Exact 511px crop/readback болон packed-sheet trial transport approval **PENDING**. Source approval нь crop/sheet эсвэл identity PASS биш.

[Page10-ийн нэг candidate-ийн багц](page10-trial-readiness.json) нь анхны order-ийн нууцалсан reference, revision, plan, approval, review digest, page SHA, өмнөх/дараах өгүүлбэр, W09 storyboard DRAFT болон харьцуулах шалгууртай. Өмнөх W09 туршилтын plan SHA анхны plan SHA-тай **ялгаатай**; тэр contract-ийг production approval болгон ашиглахгүй. Анхны зохиолыг өөрчлөхгүйгээр trial contract/storyboard-ийг зөв binding-тай батлах шаардлагатай. Одоогийн операторын үнэлгээг шинээр баталсан мэт шилжүүлээгүй.

Page10-ийн хамгийн бага reference санал: **0 — A child sheet; 1 — approved room; 2 — repaired blue-wing paper craft**. Ээж энэ үзэгдэлд байхгүй тул page10 trial-ийн нэмэлт slot/blocker биш; номын бусад хуудсанд дутуу хэвээр. Room/craft reference нь одоо null/PENDING.

Оператор candidate-ийг хуучин page10, батлагдсан master/angle болон ирээдүйд батлах room/craft reference-тэй тус тус харьцуулна:

1. Нэг зөв бүтэцтэй хүүхэд; илүү/нийлсэн/давхардсан эрхтэнгүй. Халхлагдсан эрхтэнг дутуу гэж үзэхгүй. Батлагдсан ноцтой анатомийн алдаа FAIL, эргэлзээ UNKNOWN.
2. Зассан эвхмэл цаас, fold болон цэнхэр далавч, байгалийн гар–эд зүйлийн контакт; амьд шувууны эд/өдгүй.
3. Сонгож баталсан цонх/тавцан/тавилгатай нийцсэн орчин. Хуучин буруу цонх эсвэл хөрш хуудсыг canon гэж хуулж болохгүй.
4. Нүүр/үс/хувцас/насны төрх/биеийн харьцааг тусдаа үнэлэх; likeness score нь identity баталгаа биш.
5. «Бяцхан шувуугаа цонхны дэргэд тавилаа» гэсэн үйлдэл, contact, баярласан мэдрэмж, харааны төвийг тусад нь үнэлэх.

Эдгээр нь урьдчилсан acceptance; шинэ candidate болон хүний үр дүн **NOT_RUN/PENDING**. Бусад 14 artwork-ийн SHA, хуучин page10, бүх outputs хадгалагдана. Mask adapter байхгүй тул зөвхөн mask дотор засвар заавал шаардлагатай бол BLOCKED. Full-scene candidate-ийг өөрөөр нь зөвшөөрсөн ч одоогийн DRAFT-only repair замыг тойрох execution runner W11-д нэмээгүй.

## Эзний тусдаа шийдвэрт зориулсан төсөв / quota санал

**Одоогийн зөвшөөрөл: зураг 0, quota өөрчлөлт 0, нэмэлт мөнгө $0.**

[Хэрэгжүүлээгүй шийдвэрийн санал](owner-trial-decision.json): бүх page10 нөхцөл хангагдаж, эзэн яг final input SHA болон тусдаа quota amendment-ийг зөвшөөрвөл **нэг image request**, retry **0**, шинэ text/CV call **0**. 1024² output + 3 reference-ийн тооцоо **120.31 neurons**; existing guard-ийн conservative precheck **125.68 neurons**. [Cloudflare-ийн одоогийн үнэ](https://developers.cloudflare.com/workers-ai/platform/pricing/) болон free allocation-д тулгуурласан; бодит дуудлагын өмнө usage/free-plan/app credential/quota-г шинээр батална. W10-ийн usage snapshot нь одоогийн headroom эсвэл reservation биш.

Зөвхөн баталгаатай free allocation-д багтвал нэмэлт мөнгө **$0**; paid fallback байхгүй. Free quota хүрэхгүй бол HOLD. Existing 5,000-neuron pilot cap, 10,000-neuron daily free cap, local reservation margin-ийг давж болохгүй.

Анхны ledger 20 мөртэй, `MAX_ORDER_IMAGES=20` хэвээр тул одоо ажиллахгүй. Эзний шийдвэрт **яг энэ original order-д нэг нэмэлт attempt, нийт дээд 21** гэсэн amendment-ийг тусад нь санал болгосон. Энэ нь **NOT_APPROVED_NOT_IMPLEMENTED**; 20 түүхийг устгах, reset хийх, шинэ order, өргөн global override эсвэл direct API bypass биш. Global lifetime cap-ийн бодит тохиргоо архивт байхгүй; шаардлагатай headroom-ийг зохиож батлаагүй. Зөвшөөрөл ирсэн ч scoped quota policy болон candidate execution замыг тусад нь reviewed implementation/preflight хийх шаардлагатай.

Хэрэв хожим зөвшөөрч хэрэгжүүлбэл attempt-ийг дуудлагын өмнө durable бүртгэнэ; timeout/эргэлзээтэй response тэр ганц attempt-ийг хэрэглэсэнд тооцогдож, reconcile хийхээс өмнө дахин дуудахгүй. Quota amendment нь inference, reference approval эсвэл release зөвшөөрөл болж хувирахгүй.

## Хадгалалт ба шалгалт

[Preservation](preservation.json): **16 дүрийн утга, 3 зохиолын үнэлгээ, 58 case**, W10-ийн хамгаалсан хүснэгтийн count/hash болон эх файлууд хэвээр. Шинэ хүний үнэлгээ, approval, order, ledger write **0**. 143 gate-ийн код өөрчлөгдөөгүй. [Studio](http://127.0.0.1:8776/studio) HTTP 200; review-only runtime-ийг restart/солих шаардлага гараагүй. DUBMN-д хүрээгүй.

Зөвхөн [W11-specific read-only verifier](verify_original_recovery.py)-ийг ажиллуулсан; шинэ product module/UI байхгүй тул хуучин test/browser/model benchmark-ийг давтаагүй. Offline PASS нь snapshot, hash болон DRAFT safety-ийн PASS; generation/identity/anatomy/номын чанарын PASS биш.

**Шинэ inference / AI зураг / reservation / model download / paid API call / quota mutation: 0. Нэмэлт зардал $0. Main merge/deploy хийгээгүй.**
