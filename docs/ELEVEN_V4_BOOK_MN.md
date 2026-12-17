# MY STORY HERO — ElevenLabs V4 өгүүлэгч

Шийдвэр: Үлгэрийн номны өгүүлэгчид бүрэн чанарын `eleven_v4` загвар, `mn` хэл, `mp3_44100_128` гаралтыг ашиглана. Өмнөх 12 сцен бүхий `eleven_v4_turbo` туршилтын код, багц, баримтыг өөрчлөхгүй. Номын уншигчийн зургаан хоолойн сонголтын төлөвлөгөөг V4 REST endpoint-д тохируулсан; хэрэглэгчийн төлбөртэй үүсгэх товч хараахан идэвхгүй.

## Операторын 13 хуудасны туршилт

Одоо байгаа олон нийтэд нээлттэй зохиомол "Хоёр цаасан од" EPUB-ийн SHA-256-г шалгана. Нүүр ба 12 хуудасны яг 467 Unicode тэмдэгтийг EPUB-ийн тексттэй тулгана. 13 тусдаа 24 kHz mono PCM WAV, audio manifest үүсгэнэ. Бодит хүүхдийн өгөгдөл болон дурын ном зөвшөөрөхгүй. Саатал, provider алдаа/тодорхойгүй төлөв гарвал дахин төлбөр үүсгэхгүйгээр зогсоно. Нэг хуудасны 0.25–9 секундийн аудио шаардлагатай; удаан уншсан аудиог тайрахгүй.

```sh
python cloud/build_preview.py /new/private/build --order-sandbox
python eleven_v4_book.py plan /new/private/build/example.epub
```

Plan нь сүлжээ, API key, кредит ашиглахгүй. Сервер дээр одоо байгаа ElevenLabs-ийн аккаунтын ашиглах боломжтой кредит, баталгаажсан хоолойн ID, арилжааны эрх, нууцлалын нөхцөлийг шалгана. Шинэ захиалга эсвэл нэмэлт зардал автоматаар зөвшөөрөхгүй. API key-г зөвхөн хувийн серверийн secret/environment-д хадгална. Хөрвүүлэлтэд FFmpeg шаардлагатай.

Зөвхөн бодит дуудлагыг оператор зөвшөөрсний дараа:

```sh
python eleven_v4_book.py execute /new/private/build/example.epub --job-dir /new/private/v4-job --voice-id "$APPROVED_ELEVEN_VOICE_ID" --approve-input-characters 467 --confirm-existing-credits --through-page 0
python eleven_v4_book.py status /new/private/build/example.epub --job-dir /new/private/v4-job
```

Нүүрийн `page-00.wav`-ийг сонсоод Монгол дуудлага, өгүүлэгчийн хоолойг зөвшөөрч байвал тухайн hash-ийг баталгаажуулна:

```sh
python eleven_v4_book.py approve-audition /new/private/build/example.epub --job-dir /new/private/v4-job --audition-sha "$LISTENED_PAGE_00_SHA256"
python eleven_v4_book.py execute /new/private/build/example.epub --job-dir /new/private/v4-job --voice-id "$APPROVED_ELEVEN_VOICE_ID" --approve-input-characters 467 --confirm-existing-credits --through-page 12
```

Дуусмагц `page-00.wav` ... `page-12.wav`, `audio_manifest.json` нь одоо байгаа `studio_media` / `cloud_audio_worker` гэрээтэй нийцнэ. Бүх хуудсыг сонсож чанар, өгүүлэмж, эрх болон кредитийг дахин шалгана. Энд байгаа урсгал нь хэрэглэгчийн автомат TTS, үйлдвэрлэлийн deployment, арилжааны зөвшөөрөл биш. Эхний хуудас ба бүх 13 хуудасны mock тестүүд бодит ElevenLabs-ийн чанарыг нотлохгүй.

## Албан ёсны эх сурвалж

- https://elevenlabs.io/docs/overview/models/
- https://elevenlabs.io/docs/help-center/other/what-languages-do-you-support
- https://elevenlabs.io/docs/api-reference/text-to-speech/convert/
- https://elevenlabs.io/docs/help-center/product/core-capabilities/text-to-speech/how-do-audio-tags-work-with-eleven-v3-and-v4
- https://elevenlabs.io/pricing (Free төлөвлөгөөнд арилжааны лиценз багтаагүй; эрх ба кредитийг аккаунтаас тусад нь шалгах)
