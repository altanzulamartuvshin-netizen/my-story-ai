# MY STORY AI · зохиолын хувилбар ба дүр тус бүрийн хоолойн түгжээ

## Зорилго

Шинэ зохиол баталсны дараа хуучин текстийг уншуулах, мөр алгасах,
дүрийн хоолойг өөр дүрд оноох, хуучин аудиог кинонд холихыг зогсооно.
Хувийн оператор туршилтын шинэ зам; хуучин 13-нүүрийн fictional
Eleven v4/Cloudflare туршилтыг өөрчлөхгүй.

## Алхам

1. Studio-д тухайн захиалгын одоогийн эхийг батална.
2. «Дуут ном ба кино · зохиол, дүрийн хоолой» хэсэгт эхийн үгсийг тасралтгүй,
   яг дарааллаар нь дүр бүрт онооно. Нэг хэсэгт нэг дүр. Эх бүрэн хучигдсан
   байх ёстой. Хоолойн нэр дээр таахгүй, үйлчилгээний бодитоор шалгасан
   20 тэмдэгттэй ID оруулна.
3. Оноолтыг хадгалаад тусдаа батална. ElevenLabs-д зөвхөн тухайн баталсан
   текстийг дамжуулах зөвшөөрлийг авна; зураг, профайл, хавсралт оролцохгүй.
   UI дуудлага эсвэл төлбөр эхлүүлэхгүй. Баталсан contract envelope-г
   хувийн компьютерт татна. Үүнийг Git-д оруулахгүй.
4. Оператор эхийн binding ба тэмдэгтийн тоог шалгаж, зөвшөөрсөн кредитийн
   дотор дүр бүрийн анхны мөрийг тусдаа уншуулна. Дүр бүрийг сонссоны
   дараа тухайн WAV-ийн SHA-г батална. Буруу дуу эсвэл хэллэгийг засахдаа
   шинэ хувилбар, шинэ хувийн job-directory ашиглана.
5. Бүтэн үүсгэлт үлдсэн өгүүлбэрүүдийг яг өөрсдийн ID-тай, нэг мөр тутам
   нэг Eleven v4 TTS хүсэлтээр хийнэ. Амжилттай мөрийг дахин төлбөртэй
   үүсгэхгүй. Тодорхойгүй үр дүн гарвал automatic retry, voice fallback
   эсвэл өөр модель рүү шилжихгүй.
6. Дуу гурван замаар нийлнэ: бүтэн дуут ном, зөвхөн харилцан яриа,
   киноны зам (өгүүлэгчийн мөрүүд дуугүй үйлдлийн слот болно). Таймлайн
   бүр sample-аар тухайн эхийн мөр болон дүрд холбогдоно.
7. Хүн бүх мөрийг сонсож, эхийн үг болон хоолой таарч байгааг аудио
   hash-д батална. Үүнээс өмнө бүтэн дуу нь зөвхөн шалгах preview;
   verify/movie дамжуулалт хаалттай.
8. Киноны дүрсний хугацааг баталсан film таймлайнаар бэлдэнэ. movie нь
   дүрсний хуучин аудио урсгалыг хаяж, баталгаажсан film.wav-г л холбоно.
   verify_current_order_track нь идэвхтэй захиалгын өгөгдлөөс contract
   сонгоно — хэрэглэгчийн нийлүүлсэн хуучин contract-оор хүргэлт хийхгүй.

## Операторын CLI

Доорх командыг хамгаалалттай хувийн орчинд ажиллуулна. API key-г репозитори,
файл, аргумент эсвэл логт оруулахгүй; хамгаалалттай runtime-д тохируулна.
Plan нь үүсгэлт хийхгүй; provider credits болон арилжааны эрхийг тусад нь шалгана.

    python story_voice_render.py plan /private/approved-story-voice.json

Audition үүсгэх (APPROVED_CHARACTER_COUNT-г plan-аас авсан тоогоор солино):

    python story_voice_render.py audition /private/approved-story-voice.json --job /private/revision-1 --approved-chars APPROVED_CHARACTER_COUNT --confirm-existing-credits

line-NNN.wav файлуудыг сонсоод тайлангийн audition_sha256_by_role JSON mapping-г хадгал.

    python story_voice_render.py approve-auditions /private/approved-story-voice.json --job /private/revision-1 --heard /private/heard-role-hashes.json
    python story_voice_render.py full /private/approved-story-voice.json --job /private/revision-1 --approved-chars APPROVED_CHARACTER_COUNT --confirm-existing-credits
    python story_voice_render.py assemble /private/approved-story-voice.json --job /private/revision-1

Бүх мөрийг сонсож voice_receipt.json дэх мөр бүрийн үнэлгээг бич:
{"1":{"audio_sha256":"ACTUAL_LINE_SHA","text_match":true,"speaker_match":true}, ...}

    python story_voice_render.py review /private/approved-story-voice.json --job /private/revision-1 --heard /private/heard-every-line.json
    python story_voice_render.py verify /private/approved-story-voice.json --job /private/revision-1

Дүрсний track-ийг одоогийн film timeline-аар тусдаа үүсгэн хугацааг шалгана.

    python story_voice_render.py movie /private/approved-story-voice.json --job /private/revision-1 --video /private/pictures.mp4 --video-binding CURRENT_BINDING_SHA --video-sha256 VERIFIED_PICTURE_SHA

## Хязгаар

- Шалгалт нь API хүсэлт, ID, текст, дараалал, зөвшөөрөл, оролт/гаралтын
  hash болон хугацааг батална. Бодит синтетик хоолойн сонсогдох шинж,
  дуудлага, текстийн утгыг автомат ASR/voice recognition-оор батлахгүй.
  Иймд хүн сонсох шат заавал байна.
- Киноны дүрс үүсгэх 3D animation engine энэ нэмэлтэд ороогүй.
  Оператор дүрсний агуулгыг тусдаа үнэлж, шинэ timeline-д тааруулна.
- Studio-д идэвхтэй захиалгын contract хадгалагдана. Салангид offline CLI
  хуучин архивыг өөрөө идэвхгүй гэж мэдэхгүй. Active-order delivery-д
  verify_current_order_track-г хэрэглэнэ.
- Live order/Cloudflare/public delivery идэвхжээгүй. Арилжааны эрх, төлбөр,
  хүүхдийн өгөгдлийн production бодлого өөрчлөгдөөгүй.
- Бодит хүүхэд, хувийн зохиол, API key, үйлчилгээний хувийн ID, WAV/MP3/
  SQLite/contract файлыг Git-д commit хийхгүй.

## Тест

### Дуудлага, дүрд тохирох хоолой

- Номын текст болон TTS-д илгээх унших текстийг тусад нь хадгална. Жишээ нь
  `Туулай аа` → `Туулаай` гэсэн хувийн, богино хэллэгийн засвар нь зөвхөн
  уншилтад хамаарна. Номын эхийн SHA өөрчлөгдөхгүй.
- Хэрэглэгчийн өгсөн яг бүтэн үг/хэллэгийг давхцалгүй сольж, засварлагдсан
  унших текст, дүр, хоолойн ID-г шинэ binding-д оруулна. Байхгүй хэллэг,
  давхар дүрэм, өгүүлбэр солих засварыг хүлээн авахгүй.
- Шинэ дуудлага эсвэл өөр Voice ID сонгоход өмнөх зөвшөөрөл, сонссон дээж,
  дууссан аудио дахин ашиглагдахгүй. Шинэ binding, шинэ job шаардлагатай.
- Дээжийн сонсголын баталгаанд зөв текст, тод дуудлага, дүрийн нас/зан төрх,
  бусад дүрээс ялгарах байдлыг хамруулна. Туулай нь хүүхэдтэй найз шиг
  дуугарахыг баталгаажуулах; нэр эсвэл ID зөв гэдэг нь дангаараа хүрэлцэхгүй.
- Төрөлх хэл биш хоолойг Монгол хэлээр туршвал зөв дуудлагыг сонсож батална.
- Дүрийн сонголтоор `cartoon_young_v1` (дууны өнгө өсгөх pitch 1.224,
  хугацаа өөрчлөхгүй tempo 1, formant shifted) гэсэн нэг тогтмол, локал
  боловсруулалт туршиж болно. Энэ нь хүүхдийн бодит дуу биш, синтетик
  дүрийн effect. Эх, Voice ID, preset болон аудио receipt нэг binding-д орно;
  өөрчилсөн effect нь өмнөх баталсан дээж, job-г ашиглахгүй. FFmpeg-ийн
  rubberband/alimiter шалгалт төлбөртэй хүсэлтээс өмнө хийгдэнэ.

    python -m pytest -q tests/test_story_voice_contract.py tests/test_story_voice_render.py tests/test_eleven_v4_book.py tests/test_narrator_catalog.py tests/test_studio_media.py tests/test_narrated_reader.py tests/test_own_story.py tests/test_studio.py
    node --check static/studio.js

Автомат тест үйлчилгээний HTTP хүсэлтийг mock, PCM/MP3-г хиймэл дуугаар
шалгадаг; ElevenLabs-ийн бодит аялга, хүний сонсголын үнэлгээ биш.
