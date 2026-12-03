> EXECUTION 05: Шинэчилсэн зурагтай дүр, асуулга, нууцлал, launcher болон бодит хязгаарын заавар: [PERSONALIZED_CHARACTER_MN.md](PERSONALIZED_CHARACTER_MN.md). Өмнөх release-ийн мэдээлэл нь түүхэн; зөрүүтэй бол EXEC05 зааврыг баримтална.

> **EXECUTION 02:** Шинэ нэгдсэн `FREE_CF_BOOK` туршилтын горимын заавар: [LIVE_BOOK_FACTORY_MN.md](LIVE_BOOK_FACTORY_MN.md). Өмнөх V4/LOCAL_PILOT баримт бичгийг түүхэн эх сурвалж болгон доор хадгалсан. Бодит AI, browser E2E, арилжааны эрх баталгаажаагүй.

# MY STORY AI V4 — CHARACTER ENGINE

35 автомат тест болон локал HTTP урсгал PASS. Бодит AI inference BLOCKED. Демо нь борлуулах ном биш. V3 эх кодыг өөрчлөөгүй, нэмэлт API зардал $0.

## Windows

ZIP-ийг шинэ хавтаст задална. Python 3.11+ шаардлагатай. `START_WINDOWS.bat` ажиллуулж, http://127.0.0.1:8768/ нээнэ. Демо нь 10 хуудаст PDF гаргана.

## Бодит зураг үүсгэх: Cloudflare (Gemini шаардлагагүй)

Cloudflare Workers AI FREE багцаа dashboard-аар баталгаажуул. Paid upgrade хийхгүй. Account ID болон зөвхөн тухайн аккаунтын Workers AI ажиллуулах эрхтэй API token бэлтгэнэ. Чатад түлхүүр илгээхгүй. PowerShell-оос:

```powershell
.\START_FREE_WINDOWS.ps1
```

Түлхүүрийг нууц оролтоор оруулна. FREE_CLOUD_TEMPLATE горим сонгоно. Зөвхөн зохиомол хүүхдийн зураг ашиглана. Бэлэн Монгол зохиол нь ой сэдэвтэй; хоч локал солигдоно. Мастер дүр, хоёр дахь өнцөг, хавтас, жишээ хуудас 4 зураг; баталсны дараа 8 зураг; нийт 12 оролдлого. Энэ нь neuron эсвэл мөнгөн дүнгийн лимит биш. Үнэгүй квот хүрэлцэх эсэхийг бодит туршилтаар тогтооно. 402/429 болон тодорхойгүй API алдаа гарвал persistent stop gate ажиллана. Төлбөртэй fallback байхгүй.

Gemini free, billing disabled project-ийг баталгаажуулсан бол ` .\START_FREE_WINDOWS.ps1 -WithGemini` ажиллуулж AI зохиол горим сонгоно. Gemini-д зөвхөн нийтлэг зохиомол сэдэв явна. Хүүхдийн нэр, холбоо барих мэдээлэл, зургийг Gemini-д өгөхгүй; хувцас болон feedback-д хувийн мэдээлэл бичихгүй.

## Локал хувилбар

` .\START_LOCAL_WINDOWS.ps1 -Mode LOCAL_FLUX` эсвэл `-Mode LOCAL_QWEN`. CUDA BF16 GPU, тохирох PyTorch/Diffusers, урьдчилан татсан model snapshot шаардлагатай. Автоматаар загвар татахгүй. Локал загварын бодит inference энэ орчинд баталгаажаагүй.

## Benchmark

Ижил зохиомол хүүхдийн зураг, ижил бэлэн зохиол ашиглаж харьцуулна. Жишээ:

```powershell
.\START_FREE_WINDOWS.ps1 -Pilot -SyntheticReference 'C:\path\fictional-child.png'
.\START_LOCAL_WINDOWS.ps1 -Mode LOCAL_QWEN -Pilot -SyntheticReference 'C:\path\fictional-child.png'
```

`quality_pilot.py` нь contact sheet, PDF, SHA-256, оролдлого, хугацаа, операторын үнэлгээ гаргана. Default 12 оролдлого; засвар шаардлагатай бөгөөд үнэгүй квот баталгаатай бол ил тод `-ImageLimit 14` сонгож болно. Нэг data dir-д нийт оролдлого хадгалагдана; квот тойрох зорилгоор database устгахгүй.

## Чанарын шалгуур

MVP1: эх зураг, мастер, хоёр дахь өнцөг, хавтас, жишээг батална. MVP2: 10 зурагт нэг ижил хоёр баталсан лавлагааг ашиглана. Hash, exact duplicate, 768px доод хэмжээ, PDF integrity шалгана. Хуудас бүрд 6 шалгуур 1–5 оноо: төстэй байдал 25%, тогтвортой байдал 25%, гоо зүй 15%, үйл явдал 15%, аюулгүй байдал 10%, техник 10%. Хуудас бүр 80+; төстэй байдал, тогтвортой байдал, үйл явдал, аюулгүй байдал, техник тус бүр 4+; хэл найруулга ба PDF байрлалыг хянасан байх. Хавтас/жишээг өөрчлөх бол шинэ preview шаардлагатай; бусад хуудсыг сонгож засварлана. Review digest өөрчлөгдөнө. `PILOT_REVIEWED` нь операторын туршилтын баталгаа, арилжааны зөвшөөрөл биш. `FIXTURE_ONLY` нь демо.

## Хязгаарлалт

Localhost-only, нэг процесс. EXIF арилгаж order token-оор файл хамгаална. Үйлдвэрлэлийн authentication, encryption, storage, retention болон хууль зүйн хяналт хийгдээгүй. Локал устгал нь provider өгөгдлийг устгахгүй. Owner Windows болон браузер click-through NOT_RUN. PDF нь 210x210 мм цахим формат; bleed/CMYK/print proof байхгүй. Facebook, QPay, public deployment хийгээгүй. Бодит хүүхдийн зураг ашиглаагүй.

QA_STATUS.md, QA_TEST_LOG.txt, QA_HTTP_LOG.txt, QA_LIVE_READINESS.json, samples/ үзнэ.
