# My Story AI — 3D дүр болон үйлдлийн V3 судалгаа

## Ямар алдааг зассан бэ?

V2 SDXL + бүсчилсэн IP-Adapter дээр бодит T4 inference дөрвөн PNG гаргасан боловч нэг кадрт туулай алга болж, бөмбөг огт үүсээгүй. Prompt урт хэтэрсэн. V2 import болон evidence hash-ийг хэвээр хадгалсан; V2 prompt budget gate хэвээр.

V3 **өөр арга**: зохиомол туулай, үнэг ба ганц шар бөмбөгийг бодит 3D геометрээр нэг удаа үүсгэнэ. Дараагийн кадруудад ижил mesh-үүд, материал, камер, орчныг ашигладаг. Үйлдлийн төлөвийг `scene3d_contract.py`-д тусад нь хадгална: туулай барина → хоёул хүрнэ → үнэг барина. Гар, толгой, сүүл хөдөлнө; зөвхөн камер хөдөлгөхгүй. 36 кадр, 12 fps, 3 секунд, 768×448, H.264, дуугүй. Энэ нь diffusion AI дүрслэлийг зассан гэж үзэхгүй; алга болох механизмыг өөр renderer-ээр тойрч, тогтвортой 3D суурийг шалгасан.

Хэрэглэгчийн зураг, бодит хүн, хүүхдийн нэр, ElevenLabs API, төлбөр, Cloudflare эсвэл Colab-ыг энэ V3-д ашиглаагүй. Дүр бол оригинал програмчилсан 3D амьтан, AI-аар бодит зурагнаас үүсгээгүй. Production киноны ажлын урсгал хараахан биш.

## Ажиллуулах

Linux локал CPU, одоо байгаа Blender 4.3.2 ба FFmpeg; Python project dependencies. Шинэ хоосон ID, шинэ root, өмнөх үр дүнг дарж бичихгүй.

```bash
id=$(python -c 'import uuid;print(uuid.uuid4().hex)')
python scene3d_pilot.py run "$STORY_DATA_DIR/scene3d-pilots/$id" "$id"
python scene3d_pilot.py report "$STORY_DATA_DIR/scene3d-pilots/$id"
```

`STORY_SCENE3D_PILOT_PREVIEW=1`, `STORY_BIND=127.0.0.1`, `STORY_PREVIEW=0` үед localhost Studio-д админаар нэвтрээд **3D дүрийн үйлдлийн туршилт** хэсгээс нээнэ. Эсвэл `/api/admin/scene3d-pilot/<id>/preview`. Хэрэглэгч, proxy, Codespaces, preview mode, идэвхгүй flag хориглоно. Зөвхөн оператор CLI renderer ажиллуулна; HTTP-ээр дурын script/Blender файл ажиллуулахгүй.

Frame бүрийн approved timeline, actor/head/prop geometry ray cast, owner contact, PNG structure, H.264 stream/frame count/fps, decoded video keyframe vs PNG (RGB MAE <= 8), immutable artifact SHA256 шалгасан үед preview гарна. Geometry ray cast нь pixel segmentation биш бөгөөд жинхэнэ хүний төрх, бүрэн гарын динамик, киноны уран сайхны чанарыг батлахгүй. Харааны 5 шалгуурт оператор тайлбартай тусдаа үнэлгээ өгнө. PASS_RESEARCH_ONLY ч арилжаа, production, бодит зураг, identity, lip sync зөвшөөрөхгүй.

Render тасарвал render.log үлдэнэ, preview үүсэхгүй. Нэгэнт preview эсвэл review бичсэн бол дахин дарж бичихгүй. Шинэ ID шаардлагатай.

## Эх сурвалж ба лиценз

- Blender 4.3 command line: https://docs.blender.org/manual/en/4.3/advanced/command_line/arguments.html
- Blender лиценз ба artwork: https://www.blender.org/about/license/
- Blender Python API script GPL: https://www.blender.org/support/faq/ . Шинэ `scene3d_blender.py` нь SPDX GPL-2.0-or-later; бусад orchestration нь тусдаа процесс. Blender binary-г тараагаагүй. 3D геометр нь энэхүү туршилтын оригинал mesh; гаднын asset татсангүй.
- Одоогийн Debian Blender build OpenImageDenoise байхгүй тул CPU Cycles 64 samples, denoise disabled. Энэ нь бага зэрэг grain үлдээж байгаа, production хэмжээ/чанар биш.

## Хүлээгдэж буй интеграц

Баталгаажсан зурагнаас дахин танигдахуйц rigged 3D GLB asset үүсгэх, user story-г scene graph ба approved action beat болгон хөрвүүлэх, хоолойн role ID ба синхроныг холбох, хүүхдийн зургийг зөвшөөрөлтэй local-only workflow-д ашиглах. Энэ pilot-ийг эдгээр бэлэн болсон гэж тооцохгүй.
