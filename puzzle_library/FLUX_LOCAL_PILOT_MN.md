# FLUX.2 Klein 4B — локал туршилтын эх сурвалж

2026-12-07. Албан ёсны ComfyUI UI workflow-г өөрчлөлтгүй авч хадгалсан; шинэ AI хөдөлгүүр бичээгүй. Эх: https://github.com/Comfy-Org/workflow_templates/blob/be42bbea934d80421cbb5b3c3959850af54f46bd/templates/image_flux2_klein_image_edit_4b_distilled.json (blob cc441da343a78c45f2fc7708228ba6e61032766a, MIT, лицензийг vendor/comfyui/LICENSE-д хадгалсан).

Статик шалгалт: 7 дээд түвшний зангилаа, 4 subgraph, нийт 47 зангилаа; танигдсан зангилааны төрлүүд, давхардаагүй ID болон холбоосын төгсгөлүүдийг шалгасан. ComfyUI runtime/API graph export/inference NOT RUN. Энэ UI workflow нь шууд /prompt API payload биш. Эх demo input зураг (comfy_logo_blue.png, handbag_white.png)-ийг бүтээгдэхүүнд оруулаагүй; оператор зөвхөн зохиомол зурагтай тохируулж хэрэглэнэ.

Моделийн нэрс:
- flux-2-klein-4b-fp8.safetensors — https://huggingface.co/black-forest-labs/FLUX.2-klein-4b-fp8/resolve/main/flux-2-klein-4b-fp8.safetensors
- qwen_3_4b.safetensors — https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors
- flux2-vae.safetensors — https://huggingface.co/Comfy-Org/flux2-dev/resolve/main/split_files/vae/flux2-vae.safetensors

BFL 4B FP8 model card Apache-2.0: https://huggingface.co/black-forest-labs/FLUX.2-klein-4b-fp8 . Бусад text encoder/VAE/weights, exact revision, хэш, лиценз, dependency болон runtime нийцлийг суулгахаас өмнө баталгаажуул. Загварын URL нь автомат татах/ажиллуулах зөвшөөрөл биш. Үндсэн BF16 model card ~13 GB VRAM дурддаг; FP8 6.2–8.4 GB нь энэ RTX 3060 дээр батлагдаагүй. Нэг GPU дээр LLM-ийг суллаж дараа нь зураг үүсгэж, оргил VRAM/RAM ба wall-time хэмж. Qwen Image Edit 2511 (аль quantization болохыг pin хийх) нь тусдаа A/B өрсөлдөгч, автоматаар давхар ажиллуулахгүй.

Дараагийн туршилт: одоогийн зөвшөөрөлтэй Windows/WSL орчин, synthetic дүр, гурван ижил үзэгдэл (нэг дүр; олон дүр; эд зүйлтэй харилцах). Хадгалсан лавлагаа/scene manifest-ийг ашигла. Дүрийн харагдах байдал, нас, хувцас, орчин, эд зүйл, анатоми, байрлал, чанар ба хугацааг харьцуул. SAM 2 нь mask гаргагч, inpaint хөдөлгүүр биш; дараа нь masked edit, гаднах пикселийн хамгаалалт турш. 3D болон AI видео заавал хэрэггүй; хэмжилтээр үр дүн сайжирсан үед ашигла. Хамгийн сайн хувилбар 13 нүүртэй номын туршилтад орно. Хэрэглэгчийн бодит зураг, live order, W12 тусгай зөвшөөрөл, төлбөр, API cap, батлагдсан assets болон main-д хүрэхгүй. $0 нэмэлт API, no new Codespace. GPU ажиллуулах эрх/орчин энэ чатад байхгүй.

Ирүүлсэн гаднын CPU-only тайлан: evidence/20261207_external_synthetic_receipt.json. PDF, flipbook болон хуудас тус бүрийн hash байхгүй тул REPORTED, төслийн E2E PASS биш. Нэг хуудасны засварыг дахин шалгахдаа хуучин болон шинэ 13 хуудасны хэш, PDF-ийн approved text, print effective DPI, цахим номын хуудасны дараалал ба UI-г нэг order-оор тулга.
