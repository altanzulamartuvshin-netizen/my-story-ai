# My Story AI · Локал 3D киноны урьдчилсан дүрсжүүлэлт

Энэ модуль **Blender-ийн бодит 3D геометр, процедурчилсан үе мөч, нүүрний хөдөлгөөн, камер, объектыг** кадр бүрт дүрсжүүлнэ. Хэрэглэгчийн зурагнаас автомат mesh сэргээх, rig/skin хийх, нэр төрх баталгаажуулах, Монгол авиаг таних эсвэл бэлэн арилжааны киноны үйлчилгээ биш. Одоо зөвхөн охин, ээж, зохиомол туулайн туршилтын дүрслэлийн profile дэмжинэ. Бусад хүнийг таамаглаж үүсгэхгүй. Шинэ дүрслэлийн profile нь зурагтаа таарсан эсэхийг эзэмшигчээр тус бүр батлуулах шаардлагатай, production зам нээгдээгүй.

## Локал дараалал

1. Зохиолын баталсан харилцан яриаг тусдаа `approved_dialogue.json` файлд массив хэлбэрээр хадгална: тус бүр `id`, `role`, `text`, дараалсан ID. `plan.json` нь schema 1, `PROCEDURAL_3D_PREVIS`, зөвхөн local_only, release_allowed=false; гурван дүрийн profile, reference_status, shot action, frame тоо, таймкодтой харилцан яриа, caption, dialogue_sha256 байна. Хоёр файлыг бие даан харьцуулна; харилцан яриа хасагдсан, солигдсон, дараалал өөрчлөгдсөн, цагаас хэтэрсэн бол render/package зогсоно.
2. Хувийн эсвэл зохиомол ажлын шинэ хавтас ашиглана; хэрэглэгчийн зураг, дуу, нэр, зохиол, үүсгэсэн дүрслэлийг нээлттэй репозиторид байршуулахгүй. Худалдааны сервер дээр ажиллуулахгүй.
3. Blender 4.3.2 болон ffmpeg/ffprobe, Python 3 шаардлагатай:
   ```
   blender -b -t 4 --python film3d_blender.py -- /private/job
   python film3d_preview.py /private/job --private-local-only
   ```
   8 fps-аар бодит 3D утга бүхий кадрууд render хийгээд 24 fps H.264 урсгалд кадр давтан тавина. Чимээгүй хувилбарт бүх яриа subtitle болно. Дууны үед амны хөдөлгөөн нь зөвхөн дуугүй явцын хэмнэл, аудионы lip-sync биш.
4. Тусдаа ганц мөрийн аудио туршилт: зөвшөөрөлтэй дууг 16-bit mono PCM WAV болгож `audition.wav` нэрээр байрлуулна. `film3d_contract.pcm_envelope`-оор `envelope.json` үүсгэж, кадрын тоог тааруулна. Render-ийг мөн команд, package-ийг `--audition --private-local-only`-оор ажиллуулна. Аудионы хүч (energy), ам нээх хөдөлгөөн, эх WAV, кадрын тоо, H.264/AAC хугацаа болон SHA-256-уудыг тулгана. Аудионы энерги нь авианы тааруулалт биш; энэ нь батлаагүй дүрийн сонсох дээж. Нэмэлтээр `visemes.json`-д schema=1, method=manual/phonetic/qa_fixture, аудионы яг SHA-256, Rhubarb хэлбэрийн mouthCues-ийг оруулбал 3D амны 9 байрлал таймкодын дагуу хөдөлнө. Тусгайлан шалгасан Монгол авианы эх cue хараахан байхгүй; `qa_fixture` бол хэл яриа биш. Эцсийн ярианы аудиог зөвхөн `story_voice_contract.py` ба `story_voice_render.py`-ийн батлагдсан мөрүүд/voice ID, timing receipt-ээр цааш холбох ёстой.
5. Туршилтын MP4, report.json нь шинэ `preview/` хавтас руу атомоор нийтлэгдэнэ. Локал админ preview-д: хавтсыг `<DATA>/film3d-previews/<32-hex-id>` дотор байрлуулж, `STORY_FILM3D_PREVIEW=1`-тэй loopback Studio асаана. `/api/admin/film3d-preview/<id>/report.json` болон `motion.mp4`. Энгийн хэрэглэгч, proxy, remote, default-disabled нөхцөлд хаалттай. Админ видео үзэх нь чанар батлах эсвэл production release биш.

## Шалгах, хүлээн авах

- Яриа бүгд эхтэй тохирч байгаа эсэх, сэтгэл хөдлөл, алхах, суух, бөмбөг дамжуулах, тэвэрч буй гарын контакт, газар дээрх хөл, дүрийн тогтвортой байдлыг хүн шалгана.
- Фото төрх: хувийн roster + дүр бүрийн зөвшөөрөлтэй тусдаа эх зураг ба бодит photo-based mesh, rig, нүүрний expression, pose quality болон эзэмшигчийн баталгааг шаардана. Зөвхөн процедурчилсан дүрийн зураг төстэй харагдсан нь баталгаа биш.
- Дуу: нэг дүр нэг батлагдсан ID; өөр дүрийн дууг таах, өмнөх зохиолын хоолойг шинэ зохиолд хэрэглэхгүй. Нэрийн дуудлага speech-only; subtitles эх зохиолын бичгээр байна.
- Авианы туршилтад өмнөх `studio_lipsync_pilot.py` нь Rhubarb эсвэл гардан үүсгэсэн mouth cues шалгадаг тусдаа 2D benchmark. 3D-ийн энергийн туршилттай ижил гэж үзэхгүй. Баталгаажсан гадаад cue-г 3D-д холбох боломжтой боловч тухайн cue-ийн Монгол хэлний чанарыг автоматаар батлахгүй. Монгол хэлний авианы review заавал.
- Preview-ийн `release_allowed` үргэлж false, paid_calls = 0. Хувийн кино, аудио, зураг repository-д орохгүй.
- Тест: `python -m pytest -q tests/test_film3d_preview.py tests/test_studio_lipsync_pilot.py tests/test_scene3d_pilot.py tests/test_story_voice_contract.py tests/test_story_voice_render.py tests/test_private_photo_cast.py tests/test_private_photo_story.py tests/test_private_photo_cast_http.py`.
