# W12 · Page10 нэг удаагийн бодит туршилт

**Conditional authorization хүчинтэй. Execution BLOCKED_NO_IMAGE_REQUEST: операторын exact-reference хариу болон анхны app runtime/credential хандалт дутуу. Шинэ бодит AI зураг 0. Production NOT_READY.**

Canonical base: `a3ab5e21a64e9b6c492870aad93e25c04b246921`. Candidate: `codex/w12-page10-single-trial-20261205`. Өмнөх W02–W11 benchmark, өгөгдөл хайлт, 459 model call-ийг давтаагүй.

## Гүйцэтгэсэн ажил

- W10 A sheet, хавтасны craft P1, room E1/E2 crop болон exact provider-wire bytes бэлэн. Бүх crop нь өмнөх бодит зохиомол AI artwork-ийн pixels-ээс гарсан; эх asset өөрчлөгдөөгүй. [Reference manifest](reference-candidates-pending.json).
- Операторт A (511×511), E1 (184×511), E2 (358×265), P1 (263×246)-ийг бодитоор харуулж, гурван тодорхой баталгаа асуусан. **Хариу ирээгүй тул PENDING**; preselected choice-г approval гэж тооцоогүй. [Approval бүртгэл](operator-reference-approval.json).
- Анхны plan/review digest-д холбосон storyboard болон найман constraints-тай [request manifest](final-input.json) бэлэн. Character, object, environment, story continuity, anatomy, emotion, interaction, composition бүгд request SHA-д орсон. Энэ нь **DRAFT**, executable input биш.
- `page10_trial.py` болон existing Studio-ийн admin action-д нэг удаагийн candidate route хэрэгжсэн. Ordinary `engine.reserve/capacity`, global cap, бусад order-ийн лимит болон release/quality gates өөрчлөгдөөгүй.
- **21 regression PASS**: 16 шинэ safety test + шаардлагатай 5 existing regression. Socket network хориглосон, бодит API/model call 0. [Тайлан](test-summary.json), [XML](regression-results.xml), [network](test-network.json).
- Хуучин/candidate-ийн admin-only read-only comparison view нэмсэн. Chromium 390/1440 layout шалгалт **fixture дээр PASS**. [Browser receipt](browser-results.json). `fixture-comparison-*.png` нь synthetic mock transport/layout-ийн зураг; бодит шинэ AI output биш.

## Нэг attempt-ийн хамгаалалт

Owner authorization-ийн **canonical Git blob** SHA-г pin хийсэн; `.gitattributes`-аар Windows CRLF хувиргалтаас хамгаалав. Authorization-ийн агуулга болон canonical bytes өөрчлөгдөөгүй. Файл дангаараа executable capability биш: admin session, original runtime, current order/approval/digest, exact refs/input, app credential болон quota guard давхар шаардлагатай.

Route нь зөвхөн `/workspaces/my-story-ai/.story-cloud-pilot/` дахь анхны order-ийн SHA scope, revision 2, page10 base SHA, original plan/review digest-д ажиллана. Backup/одоогийн review workspace-ийг live ledger мэт ашиглахгүй, шинэ order үүсгэхгүй. Бүх эх asset hash болон completed receipt-ийг шалгана.

`BEGIN IMMEDIATE` дотор current ledger яг 20 эсэх, global headroom, cloud stop болон same-app fresh free quota/local margin-ийг шалгана. Global cap хүрсэн бол **HOLD**; өргөн cap нэмэхгүй. Original-order PRIMARY KEY болон UNIQUE request/usage холбоос нь зэрэгцээ болон restart-ийн дараах хоёр дахь оролдлогыг хориглоно.

Зөвхөн бүх нөхцөл хангагдсан үед 21 дэх usage мөр болон RESERVED_UNKNOWN receipt-ийг **transmission-оос өмнө durable commit** хийнэ. Өмнөх 20 мөрийг өөрчлөхгүй. Request manifest SHA нь semantic input-ийг bind хийнэ; яг multipart body SHA-г мөн HTTP send-ээс өмнө хадгална. Timeout/алдаа/эргэлзээтэй response нь хэрэглэгдсэн attempt хэвээр: retry 0, автомат fallback 0. Одоогоор production reservation хийгдээгүй тул ledger 21 болсон гэж тайлагнаагүй.

Provider-ийн одоо байгаа `FreeCloudProvider` transport ашиглана. Model/account pin, active app-token check, яг тэр token/account-аар `provider_usage.check_flux_quota`, local reservation margin, unchanged global headroom шаардлагатай. Token/fingerprint-ийг evidence-д гаргахгүй. 1024×1024 output болон 3 reference-ийн тооцоо 120.31 neurons, conservative check 125.68; төлбөр $0-ийн хүрээнээс гарах нөхцөлд зогсоно.

Амжилттай response гарвал original page10-ийг `engine.put`-аар дарж солихгүй. Raw provider bytes-ийг тусдаа `w12-page10-candidate-<requestSHA>.<ext>` файлд exclusive create хийж хадгална. Approval, book state, original assets болон review digest хэвээр; candidate visual quality NOT_REVIEWED, identity UNKNOWN. Бүх номын release approval болохгүй.

## Reference болон storyboard-ийн үлдсэн шийдвэр

Одоогийн DRAFT нь A + E1 + P1 гэсэн 3 slot саналтай. A-ийн хоёр panel нь нэг хүүхдийн хоёр өнцөг. E1 нь cover-ийн харагдах хүрээ/тавцан; харагдаагүй architecture/furniture UNKNOWN. P1 нь cover-ийн эвхмэл шувууны хэлбэр/цэнхэр далавч; гарын хэсэг context байдлаар харагдана, засварын туузны нарийн байрлал нотлогдоогүй. **Cover master-only provenance HOLD хэвээр**. Ээж page10-д шаардлагагүй.

Өмнөх page09-ийн blue-wing action → page10 цонхны дэргэд тавих → page11 салхинд цаасан далавч хөдлөх холбоосыг original plan-д bind хийсэн. Одоогийн үйлдлийг л дүрслэнэ; дараах event-ийг урьдчилж зурахгүй. Амьд шувууг зөвхөн exclusions хэсэгт хориглосон; шаардлагатай object/state мэт дамжуулаагүй. Байгалийн тогтвортой standing pose, нэг бие, гар–craft contact, харагдах window context болон эерэг мэдрэмжийг тодорхойлов. Энэ нь бодит анатоми/identity PASS биш.

Операторын хариу ирвэл зөвхөн яг баталсан source/crop/wire SHA болон хариуны эх сурвалжтай approval бүртгэн, manifest/request SHA-г дахин тооцно. Одоогийн pending SHA-г батлагдсан final input гэж ашиглахгүй. No-response нь approval биш.

## Бодит app preflight-ийн саад

[App preflight](app-preflight.json) бодитоор ажилласан. Windows process/User/Machine-д app account/token байхгүй; local process нь offline/review тохиргоотой. Анхны authoritative database энэ process-д байхгүй. Windows болон existing WSL-ийн known Codespace read-access боломжгүй; WSL талд `codespace` scope дутуу. [Access receipt](existing-runtime-access.json). Start/resume/create, auth scope expansion хийгээгүй.

Owner-connected Cloudflare account-ийг read-only GET /accounts-оор bind хийх SHA бэлэн ([binding](provider-binding.json)). Энэ нь app credential биш. Owner authorization дахь 0-neuron snapshot-ийг шинэ app quota эсвэл reservation болгон ашиглаагүй; fresh app quota/global headroom **NOT_VERIFIED**. Missing-credential үед connector-оор AI Run дуудаж app/ledger guard тойроогүй.

Шаардлагатай хандалт: байгаа original runtime-ийн authenticated session/URL эсвэл approved private app-config байршил. Token/password чат/Git-д оруулах шаардлагагүй. Энэ мэдээллийг тусад нь асуусан; ерөнхий generation/quota зөвшөөрлийг дахин асуугаагүй.

## Нөхцөл хангагдсан үеийн ажиллагаа

1. Операторын exact A/room/craft баталгааг эх сурвалж, scope, SHA-тай хадгална. Approved status-ийг зохиомлоор бөглөхгүй.
2. Original runtime дээр `python run_page10_trial_preflight.py --probe-app` ажиллуулна. Энэ CLI **generation/reservation хийж чаддаггүй**. Одоогийн review-only Studio-г execution mode болгохгүй.
3. Authenticated original Studio admin action: `POST /api/orders/<original_order_id>/action`, body нь зөвхөн `action: execute_page10_single_trial`, `request_sha256: <current exact SHA>`. Existing local-origin/header/session хамгаалалт хэвээр. Original runtime дээр W12 code loaded, бүх source/credential/quota guard PASS байх ёстой.
4. Нэг call-ийн үр дүнг тусдаа candidate/receipt/usage row-д хадгална. Admin comparison: `GET /api/admin/page10-trial/<original_order_id>`. Old/new image SHA-тай, anatomy/craft/window/face/outfit/action/composition checklist болон PENDING/UNKNOWN төлөвтэй.
5. Хүний review, cover HOLD, бусад хуудсын алдаа болон 143 gate-ийг тусад нь хэвээр хадгална. Нэг candidate нь release биш.

## Хадгалсан зүйл ба одоогийн үр дүн

[Preservation](preservation.json): **16 дүрийн утга, 3 зохиолын үнэлгээ, 58 case**, protected table count/hash, original artwork/manuscript болон recovery DB SHA өөрчлөгдөөгүй. Review database-ийг солиогүй. 8776 Studio HTTP 200, AI-disabled review-only runtime хэвээр; шинэ comparison route-ийг тэнд loaded/live гэж тайлагнаагүй. DUBMN-д хүрээгүй.

[Бодит trial үр дүн](real-trial-result.json): **output/receipt/candidate SHA null**, AI request 0, reservation 0, paid call 0, нэмэлт зардал $0. Mock output-ийг бодит generation PASS гэж тайлагнаагүй. Runtime хандалт болон операторын баталгаа хүлээгдэж байна.
