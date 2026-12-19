# My Story AI — Тусдаа дүр, үйлдлийн Colab судалгаа V2

## Яагаад
V1 T4 туршилтад GPU → ZIP → My Story AI гэсэн холболт ажилласан боловч шар бөмбөг, ороолт болон зорилготой дүрийн үйлдэл дутсан. V2 нь **дүрийн тусдаа лавлагаа + кадрын байрлал + эхлэл/үр дүнгийн кадр + үйлдлийн заавар**-ыг тусад нь үнэлж чанаргүй кадрыг дараагийн шатанд автоматаар оруулахгүй.

- SDXL + IP-Adapter Plus: 2 тусдаа зохиомол дүр, зүүн/баруун spatial mask. FaceID, нүүр таних, жинхэнэ хүний зураг ашиглахгүй. 768×448, FP16. Diffusers 0.36.0. IP-Adapter Plus (Apache-2.0); SDXL base-ийн CreativeML Open RAIL++-M нөхцөлийг тусад нь хянана.
- AnimateDiff + SparseCtrl RGB: SD1.5 суурь, эхний/сүүлийн кадрыг conditioning frames болгож motion prompt өгнө. 512×320, 16 кадр, 8fps, 2 секунд, дуугүй. Diffusers 0.36.0. AnimateDiff upstream **academic use** гэж тэмдэглэсэн тул зөвхөн судалгаанд; production/арилжааны route биш. SD1.5-ийн CreativeML OpenRAIL-M нөхцөл хэвээр. 2026-12-19-нд T4 дээр V2 зураг inference бодитоор ажилласан ч чанарын шалгалт унасан; видео inference хийгээгүй.
- Операторын import ZIP-д зөвхөн fixed job schema, хоёр эх дүр, хоёр сцен, model revision/runtime/hash receipt; видео нэмэлт шат. Аливаа extra member, compression, шошго солих, эвдэрсэн asset, буруу хэш, дутуу кадр, давхардсан asset, худал review binding-г хориглоно. Тайлан өөрөө AI provenance attestation биш.
- Эх дүрүүдийг тусад нь харж, 6 чанарын шаардлагыг нотолгоотой батлах ёстой. Аль нэг `fail` бол `FAILED_QUALITY`; видео импорт хаалттай. Зөвхөн яг тэр 4 PNG болон receipt-ийг бүрэн шалгасан `PASS_RESEARCH_ONLY` төлөвөөс видео импортлоно. Дүрийн хөдөлгөөн, шалтгаан, танигдах байдал, аюулгүй байдлыг тусдаа 4 шалгуураар хянана. Тэнцсэн ч үйлдвэрлэл, жинхэнэ 3D mesh, lip sync, бодит хүний төрх баталгаажаагүй.

## Операторын ажиллуулах заавар (зөвхөн public fixed fictional data)

1. Локал системд `python colab_cast_pilot.py prepare <STORY_DATA_DIR>/colab-cast-pilots/<32-hex-id> <32-hex-id>`.
2. Зөвшөөрөгдсөн үнэгүй CUDA notebook дээр local snapshot-ийг бэлтгэнэ. Public candidate-н **яг commit SHA** бүхий `colab_free_pilot.py`, `colab_cast_pilot.py` файлыг авч SHA256-г тулгаж баталгаажуулна. Төлбөртэй GPU, server, proxy, tunnel ашиглахгүй. `pip install diffusers==0.36.0 'transformers>=4.41,<5' accelerate safetensors invisible-watermark` (torch CUDA runtime-г Colab-аас ашиглана).
3. Notebook дээр `python colab_cast_pilot.py prepare /content/cast-v2 <same-id>`; `python colab_cast_pilot.py image /content/cast-v2`; `python colab_cast_pilot.py bundle /content/cast-v2 /content/cast-v2-images.zip --images-only`. Шинэ ID, шинэ зам; өмнөх үр дүнг дарж бичихгүй. Зураг харагдахгүй, FP16/VRAM алдаа бол зогсоно.
4. Оператор private ZIP-ийг локал системд авч `python colab_cast_import.py import <local-root> cast-v2-images.zip`. `/studio`-д admin нэвтрээд `STORY_COLAB_PILOT_PREVIEW=1` direct localhost server-д `/api/admin/colab-cast-pilot/<id>/image-preview` нээнэ. Бүх шалгуурыг ажигласан нотолгоотой бөглөнө. Буруу кадр таарвал зогсоно; `review.json` immutable тул шинэ ID-аар дараагийн оролдлого.
5. Бүх зураг тэнцсэн бол оператор `image-receipt.json`-ийн тулгасан SHA256-г авч notebook-д `python colab_cast_pilot.py video /content/cast-v2 --reviewed-images-sha256 <hash>` гэж өгнө. Хэш нь операторын үзсэн зурагтай холболтыг батална, хүний хяналт үнэн эсэхийг батлахгүй. `python colab_cast_pilot.py bundle /content/cast-v2 /content/cast-v2-full.zip`. Full ZIP-г импортлоход өмнөх баталсан image stage-ийн бүх хэш дахин тулна. `/api/admin/colab-cast-pilot/<id>/video-preview` дээр үзэж шалгана. Зураг буруу бол GPU үрэхгүй, fallback үүсгэхгүй.
6. Бодит хэрэглэгчийн зураг, ном, ElevenLabs өгөгдөл, raw photo data, private DB, нууц түлхүүрийг Colab-д огт дамжуулахгүй. Одоогийн `private_photo_cast` / `private_photo_story` / `private_story_media` local-only gates өөрчлөгдөөгүй; production movie renderer-ийг энэ туршилтаар орлуулахгүй.

## Тест
`python -m pytest -q tests/test_colab_cast_pilot.py tests/test_colab_free_pilot.py`.
`python tests/browser_colab_cast_pilot.py --browser /path/to/chromium`. QA fixture нь зурсан геометр дүрс ба FFmpeg test pattern, GPU ажилласан гэж үзэхгүй.

## Албан ёсны эх сурвалж (2026-12-19)
- https://huggingface.co/docs/diffusers/v0.36.0/using-diffusers/ip_adapter — FP16, Image prompt, multiple reference masks; https://huggingface.co/h94/IP-Adapter/tree/main/sdxl_models — safetensors ба Apache-2.0 тэмдэглэгээ.
- https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0 — SDXL model card.
- https://huggingface.co/docs/diffusers/v0.36.0/en/api/pipelines/animatediff — SparseCtrl RGB, FP16, control frame indices.
- https://huggingface.co/guoyww/animatediff-sparsectrl-rgb ; https://huggingface.co/guoyww/animatediff-motion-adapter-v1-5-3 — FP16 safetensors хувилбарууд.
- https://github.com/guoyww/AnimateDiff — academic use disclaimer; https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5 — SD1.5 model card, CreativeML OpenRAIL-M.
- https://research.google.com/colaboratory/faq.html — үнэгүй notebook GPU quota баталгаагүй.

### Бодит T4 туршилтын нөөцийн тэмдэглэл

Эхний V2 туршилт үнэгүй Colab-ийн 12.67 GB host RAM дүүрч runtime тасарсан; зураг, бичлэг баталгаажаагүй. Шинэ оролдлого SDXL FP16 үндсэн загварыг эхэлж GPU-д шилжүүлэн хоёр эх дүрийг үүсгээд, дараа нь тусдаа image encoder болон adapter-ийг ачаална. 14 GiB-аас бага GPU дээр энэ горимыг эхлүүлэхгүй. Дахин туршихад 4 PNG, ZIP үүссэн; GPU оргил 9923 MiB, зураг үүсгэх шат 84.181 секунд. Гэвч хоёр кадрт ганц үнэг үлдэж, туулай ба бөмбөг алга. CLIP 77 токены хязгаараар хоёр сценийн өгүүлбэр тасарсан. Иймд видео шат руу шилжээгүй. ZIP зөвхөн Colab-д үүссэн, системд бодит V2 ZIP импортлоогүй.

**Шинэ хамгаалалт:** хоёр SDXL tokenizer болон motion tokenizer бүрийн prompt-ийг truncation=False горимоор хэмжиж, хязгаар хэтэрвэл `PROMPT_BUDGET_EXCEEDED` гарган зогсооно. V2 ажлын эх prompt, SHA-г өөрчлөхгүй тул өмнөх импортын нотолгоо хэвээр. Дахин GPU туршихын өмнө шинэ versioned богино prompt болон дүр тусгаарлах compositing арга шаардлагатай; pinned 16fa23f commit нь хуучин туршилтын код. Төлбөртэй fallback байхгүй.
