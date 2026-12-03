# MY STORY AI — EXECUTION 05 (локал хөгжүүлэлтийн хувилбар)

## Шинэ ажиллагаа
`studio.py` нь өмнөх нэгдсэн студийн үргэлжлэл. `migrations/003_personalization.sql`, `personalization.py`, `strict_character.py`, `CHARACTER_MASTER_PROMPT.md`, `studio_pipeline.py`-ийн шинэчилсэн урсгалыг ашиглана. Хуучин захиалга болон түүхэн fixture-ийн төлөвийг шинэ AI нотолгоо гэж тооцохгүй.

1. `START_STUDIO_WINDOWS.bat` ажиллуулж 127.0.0.1:8770-д нэвтэрнэ. Энэ нь AI идэвхгүй локал туршилт; Windows дээр бодит суулгалтыг энэ орчинд ажиллуулаагүй.
2. Хоч, нас сараар, асран хамгаалагч ба локал боловсруулалтын зөвшөөрөл өгнө. Бусад асуулт сонголттой. Зурагтай зохиомол дүр сонгоход 1–3 зураг upload хийнэ.
3. JPEG/PNG/WebP, 5 MiB, хамгийн бага тал 256 px, нэг frame, хэмжээний хамгаалалт, гэрэлтүүлэг/contrast/edge heuristic, duplicate hash шалгалт. EXIF болон input metadata арилсан PNG л хадгална. Нүүрний харагдац, бусад хүн байгаа эсэхийг асран хамгаалагч үнэнээр батлах ёстой; автомат хүн тоолол/нүүр танилт байхгүй.
4. Нас, сонгосон сэдэв, goal/practice-ийн хязгаарлагдмал Монгол түлхүүр үг, сонирхлын таван сонголтоор мэдлэгийн сан руу чиглүүлнэ. Тодорхойгүй бол нэг сэдэв сонгохыг хүснэ; насны нотолгоо хүрэлцэхгүй бол abstain. Free-text бусад хувийн мэдээлэл локал тэмдэглэл бөгөөд provider-д дамжихгүй. Тэдгээрийг AI бүрэн ойлгож тохируулдаг гэж үзэхгүй. 11 сэргээсэн сэдэв, 5 эх сурвалж, NOT_REVIEWED; шинэ сэдвүүд 3–5 нас. 10 хуудас, Монгол хэл л идэвхтэй. 20/30 болон бусад хэл бэлэн биш. Description сонголт нь өмнөх зохиомол суурь fixture дүр, чөлөөт текстээр бүрэн шинэ дүр үйлдвэрлэдэггүй.
5. Зурагтай захиалга бодит reference-based provider шаардана; DEMO_FIXTURE руу автоматаар шилжихгүй. Гурван style preview -> нэг Style Lock -> master, 45-degree angle, нэг олон панелтэй Character Sheet, хавтас, page01 -> guardian reapproval -> page02–09 -> QA. 16 зурагны attempt, нэг cloud текст draft (зохиомол горим) шаардана. Шийдвэрлэх ёстой бодит provider benchmark байхгүй.
6. Бүх шинэ зурагтай захиалгын хүсэлтэд `CHARACTER_MASTER_PROMPT.md` (hash-pinned) болон server-owned safety/prompt builder хэрэглэнэ. Хуудас бүр original master + angle-г хавсаргана. Sheet нь хүний хяналтын нэмэлт лавлагаа; multi-panel sheet-г page reference болгон шууд ашиглахгүй. Sheet-д шаардсан 5 төрлийн харагдац үнэхээр байгаа эсэхийг хүн шалгана. Hash холбоос нь харааны төстэй байдлын баталгаа биш.
7. Админ 10 хуудсанд 11 шалгуурын тус бүрийг pass/reject гэж тэмдэглэнэ. Өмнөх 6 онооны rubric, хэл/layout, safety hard gate мөн үйлчилнэ. Reject бол delivery хориглоно. Засвар нэг удаад 1–2 хуудас, нэг хуудсанд хоёр repair хүртэл, нэг захиалгын нийт 20 зурагны cap. Strict зурагтай захиалгын хавтас/жишээ хуудсыг засахад шинэ revision, guardian дахин батлах шаардлагатай. Бусад хуудсыг хадгална. Шалгалт нь операторын attestation, бие даасан мэргэжлийн review биш.

## Зохиомол зурагтай Cloudflare pilot
Өмнөх EXEC04-д Cloudflare dashboard нэвтрэлт, Free plan, 10,000 neuron/day болон GPT-OSS/FLUX каталог батлагдсан; өнөөдрийн үлдэгдэл, token болон бодит inference батлагдаагүй. Энэ execution-д credential байхгүй. Үнэгүй үлдэгдэл, үйлчилгээний нөхцөл, no gateway/paid billing батлагдсаны дараа өмнөх launcher ашиглана:

```powershell
.\START_LIVE_BOOK_WINDOWS.ps1 -ImageLimit 16
```

Энэ бол 16 **attempt-ийн** cap, neuron-ийн бодит хэмжилт биш. 3 лавлагаа ашиглахад input megapixel нэмэгдэнэ; өмнөх 15 image/1 text-ийн 1,930 neuron тооцоог шинэ горимд шууд хэрэглэхгүй. Дахин үйлдвэрлэх шаардлагатай бол бодит квотыг нягталж cap-ийг зөвшөөрөгдсөн хэмжээнд тохируулна. Нууц token-ийг зөвхөн локал launcher-ийн hidden prompt-д өгнө.

## Бодит хүүхдийн зураг — local-only, default OFF
BFL Developer Terms-д 18-аас доош насны хүний зураг/хувийн өгөгдөл upload хийхийг хориглосон заалт байна. Cloudflare hosted partner model-д яг ямар тусгай гэрээ үйлчлэх нь хараат бусаар батлагдаагүй; zero data retention нь өөрөө зөвшөөрөл биш. Иймээс энэ хувилбарт Cloudflare/Gemini зэрэг hosted provider-д бодит хүүхдийн зураг болон хувийн мэдээлэл дамжуулах замыг хаасан. Өмнөх `STORY_CLOUD_PRIVACY_REVIEWED` flag-ээр үүнийг нээхгүй. Бүртгэгчийн synthetic гэсэн үнэн зөв attestation-д тулгуурлана; бодит хүнийг автомат танихгүй.

Офлайн Qwen-Image-Edit-2511 (албан ёсны model card: Apache-2.0, multiple reference support) нэр дэвшигч. Model snapshot, лиценз, CUDA/BF16 GPU, compatible diffusers/torch орчин, RAM/VRAM, зөвшөөрөл/хадгалалтын бодлого, offline execution-ийг бодитоор шалгаагүй. Зөвхөн урьдчилан суулгасан model-оор, шинэ зардалгүй, зохиомол зургаар эхлээд шалгана:

```powershell
.\START_LOCAL_WINDOWS.ps1 -Mode LOCAL_QWEN -Studio -ImageLimit 16
```

Хожим зөвшөөрөл, хамгаалалт болон лиценз/хууль, агуулгын review батлагдсан тохиолдолд **локал бүтээгдэхүүний тусгай сонголт**:

```powershell
.\START_LOCAL_WINDOWS.ps1 -Mode LOCAL_QWEN -Studio -PrivatePhoto -ImageLimit 16
```

Хоёр дахь командын `VERIFIED-PRIVATE` нь операторын баталгаа; программ OS encryption болон ACL-ийг өөрөө баталгаажуулдаггүй. Owner-only шифрлэсэн, cloud sync-гүй локал data directory шаардлагатай. Тусдаа хадгалалт, хүүхдийн зураг хэн харах, хадгалалтын хугацаа, устгах журам, хамгаалалтыг бодитоор баталгаажуулсны дараа л идэвхжүүлнэ. Бодит зурагтай локал горимд одоогоор эх сурвалжтай template зохиол (AI текст биш). Local AI текст холболт үлдсэн. Тестэд бодит хүүхдийн зураг оруулахгүй.

## Хувийн мэдээллийн хязгаар
- Photo BLOB нь хэрэглэгчийн тусгаарласан SQLite хүснэгтэд; order үүсэхэд хувийн order directory-д normalized snapshot хийгдэнэ. Private route authenticated owner-only, no-store; админ source photo татах эрхгүй, локал оператор нь generated pages чанар хянах боломжтойг асран хамгаалагчид мэдээлнэ.
- SQLite secure_delete ба order directory deletion ашигласан; OS journal/SSD/өмнөх backup/download дээр forensic secure erase батлахгүй. Эх зургаа устгахын өмнө холбоотой захиалгуудыг устгана. Бодит профиль байвал unencrypted backup үүсгэхийг хориглоно. Encryption нь OS түвшинд тусад нь шаардлагатай; app encryption, retention TTL, production RLS/TLS, legal review бэлэн биш. Нийтэд нээхгүй.
- Шинэ strict output нь provider-ийн original bytes болон формат хадгална. PDF/Flipbook derivative-д provenance metadata хадгалалт/хэрэглээний нөхцөлийг арилжааны өмнө тусад нь шалгана.

## Бодит төлөв
60/60 автомат тест (53 regression, 7 new; provider замууд mock), 11/11 бодит localhost HTTP (upload, retrieval, deny, delete, UI assets), JS parse/compile PASS. Бодит AI calls 0; actual character visual acceptance NOT_RUN; Windows launcher болон browser E2E NOT_RUN; өмнөх browser administrator restriction түүхэн. Бодит хүүхдийн зураг тестэд ашиглаагүй. DUBMN/CINEMA-д өөрчлөлтгүй. Production, payment, commercial release хийгээгүй.
