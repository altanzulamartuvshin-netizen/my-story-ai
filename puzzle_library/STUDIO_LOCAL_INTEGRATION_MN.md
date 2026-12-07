# Studio локал AI candidate — 2026-12-07

Суурь: 1dde5558569cede0f066a6d4c7270ce1c3644f6c. Өмнөх хоёр модулийг байт өөрчлөлтгүй нэгтгэсэн (runtime c1a81b726a96e0c2037df5aa14569f0bac94bfce, bridge dd713102aa40dd6beeb479cddaa0bb17363a87f5). Шинэ LOCAL_FLUX сонголт нь тусдаа операторын тохиргоотой үед Ollama болон ComfyUI-г зөвхөн 127.0.0.1 дээр ашиглана. Тохиргоогүй үед өмнөх diffusers горим хэвээр. Тохиргоог дутуу өгсөн бол fallback хийхгүй. Өмнөх order-ийн model identity солигдохгүй; зөрвөл хаалттай.

## Операторын урьдчилсан нөхцөл

- Зөвшөөрөлтэй RTX 3060 Windows/WSL runtime, хувийн тусгаарласан synthetic data dir. Одоо ажиллаж байгаа DUBMN процессыг зогсоохгүй.
- Олдсон лицензийн бүртгэлээр яг моделийн revision, weights, encoder, VAE, dependency болон ComfyUI service-ийг нягтлаад локал суулгана. Код өөрөө татахгүй.
- Олдсон official UI workflow: puzzle_library/workflows/image_flux2_klein_image_edit_4b_distilled.json. ComfyUI-д нэг output салаатай 1 болон 2 reference графыг оператор тусад нь бэлтгэж API format export хийнэ. UI JSON-г шууд API-д оруулахгүй. Хоёр дахь лавлах холболт, actual node schema/model revision/weights болон image dimensions-ийг GPU runtime дээр шалгаагүй. Synthetic графыг real гэж ашиглахгүй.
- python -m puzzle_library.build_local_manifest --one /private/one-api.json --two /private/two-api.json --one-id NODE_ID --two-ids FIRST_ID SECOND_ID --out /private/msai-api-manifest.json
- Бэлэн экспортын бодит LoadImage ID-уудыг ашиглана. Нэгтгэсэн manifest-ийг дахин дарж бичихгүй. Графын бүтэц, модель нэр, SHA-256 шалгах нь inference эсвэл upstream exact graph equivalence нотолгоо биш.
- Ollama qwen3:4b, ComfyUI loopback listener, outgoing network/paid API nodes байхгүй, зөвхөн операторын trusted service. Тусдаа synthetic data dir-д STORY_ENABLE_AI=1, STORY_LOCAL_COMFY_CONFIRMED=1, STORY_LOCAL_COMFY_MANIFEST=/private/msai-api-manifest.json, STORY_IMAGE_LIMIT=18, STORY_TEXT_LIMIT=1 гэсэн тохиргоог оператор зөвшөөрсөн үед хэрэглэнэ. Одоогийн data dir болон cloud/W12 хязгаарт хүрэхгүй. Cloud credential ашиглахгүй.
- Studio-ийн үндсэн ажиллуулах заавар, existing admin/customer account setup болон эрхийн хамгаалалтыг хэвээр хэрэглэнэ.

## Урсгал

Зохиомол 13 нүүртэй description profile → LOCAL_FLUX сонгох → 3 үлгэрийн AI ноорог (local-ideas) → одоогийн order ownership, DB, receipt, idempotency → style/master/angle → owner character approval → story approval → W08 registry + W09 storyboard/explicit authorization → cover/page01/page02 preview → review → final book/print/reader.

W08/W09-ийн approval, reference capacity, release gates өөрчлөгдөөгүй. W09 explicit new trial authorization байхгүй бол scene generation хаалттай. Multi-character AI, real-child upload, mask edit, full 13-page live generation, print release, payment, Node-RED runtime, full browser test нь энэ өөрчлөлтөөр PASS болоогүй. API graph экспорт болон live GPU inference хийгдээгүй. Хэрэглэгчийн бодит зураг ашиглахгүй. ComfyUI upload/output файлууд зөвхөн тусгаарласан локал сервисийн synthetic хадгалалтад үлдэнэ; production retention шалгалт шаардлагатай.

## Тест

Өмнөх runtime/bridge CPU test suites (15 + 11) тусдаа fixture дээр PASS байсан. Энэ commit-ийн wiring, browser болон live GPU runtime-д дахин шалгалт шаардлагатай. Нэмэлт paid/cloud call: 0.
