# My Story AI · Google Colab Free туршилтын холболт
2026-12-18 · candidate, зөвхөн зохиомол GPU туршилт.

## Шийдвэр
2026-12-18-нд Google Colab Free notebook дээр NVIDIA Tesla T4 (14,912 MiB)
хуваарилагдсан. CUDA + FP16 matrix test PASS, native BF16 false, RAM 12.67 GB,
диск 112.5 GiB чөлөөтэй (анх). Тиймээс одоо байгаа BF16 Qwen/FLUX, Wan
720p route-ийг хүчээр ашиглахгүй. Энэ туршилтад SDXL base FP16 text-to-image +
image-to-image болон SVD XT FP16 image-to-video ашиглана. Эдгээр нь эцсийн
FLUX/LTX сонголтын чанарын баталгаа биш. SVD нь motion prompt/lip sync эсвэл
жинхэнэ 3D mesh үүсгэдэггүй. Арилжааны лиценз, тогтвортой GPU квот, дүрийн
чанар тусдаа шалгалт шаардлагатай.

## Системийн flow
1. My Story AI оператор locally random ID бүхий `job.json` үүсгэнэ. Prompt нь
   fixed зохиомол туулай, зураг/видео хэмжээ, seed, model IDs болон prompt hash.
   Хэрэглэгчийн нэр, зураг, private DB, speech текст, API key оруулахгүй.
2. Colab-ийн private notebook-д T4 GPU сонгоно. Төлбөртэй GPU/credit авахгүй.
   Зөвхөн public Python сан, public model weights, candidate repository-ийн
   яг тодорхой SHA-д байгаа runner ашиглана. Notebook-оос web server, tunnel,
   remote desktop, API service ажиллуулахгүй. Free GPU хүрэхгүй бол зогсоно.
3. Runner-ийн image болон video шатыг тусдаа процессоор ажиллуулна. Тодорхой
   HF model revision, GPU, peak VRAM, runtime, job hash, PNG ба MP4-ийн SHA-256
   бүхий JSON receipt-үүд, 2 PNG + 25 кадртай дуугүй MP4 гаргана.
4. ZIP-ийг notebook-оос татаж, операторын локал системд CLI-гаар импортлоно.
   Exact job hash, ZIP бүрэлдэхүүн, хэмжээ, receipt schema, model ID, input-output
   hash, PNG structure, MP4 stream/frame/hash cadence шалгана. Архивыг дурын
   зам руу задлахгүй; зөвхөн операторын тусдаа preview-д хадгална.
5. My Story AI админ local-only preview замаар хоёр зураг, видео, тайланг харна.
   Хэрэглэгч, proxy, hosted preview, opt-in байхгүй нөхцөлд хаалттай. Самбар
   нь арилжааны гаргалт биш, хэрэглэгчийн төслийн asset-д автоматаар холбохгүй.

## Дахин ажиллуулах
My Story AI ажлын орчин (Windows/Linux):
```sh
python colab_free_pilot.py prepare "<STORY_DATA_DIR>/colab-pilots/<32-hex-job-id>" "<32-hex-job-id>"
```
Notebook GPU сонгосны дараа:
```python
# Verified public package sources; no private secrets or paid endpoint.
%pip install -q diffusers==0.36.0 "transformers>=4.41,<5" accelerate safetensors invisible-watermark
```
Notebook-д runner-ийн public candidate commit SHA-г сонгож татах, файлын SHA256-г
локал хэштэй тулгах (урьдчилан шалгасан кодыг л ажиллуулна):
```python
# Run the exact verified public script in the interactive notebook:
# python colab_free_pilot.py prepare /content/mystory-job <same-job-id>
# python colab_free_pilot.py image /content/mystory-job
# python colab_free_pilot.py video /content/mystory-job
# python colab_free_pilot.py bundle /content/mystory-job /content/my-story-colab-pilot.zip
```
ZIP-г татсаны дараа:
```sh
python colab_pilot_import.py "<STORY_DATA_DIR>/colab-pilots/<job-id>" my-story-colab-pilot.zip
```
Локал тест серверт `STORY_COLAB_PILOT_PREVIEW=1`-ийг оператороор идэвхжүүлж,
`/studio`-д админ эрхээр нэвтрээд
`/api/admin/colab-pilot/<job-id>` замаар үзнэ. Тайлан
`/api/admin/colab-pilot/<job-id>/report.json`. Production deploy байхгүй.

## Чанарын хамгаалалт
Receipt нь өөрөө өөртөө гаргасан нотолгоо. Хэш/структур шалгалт нь AI бодитоор
ажилласныг криптографийн хувьд нотлохгүй. `model_provenance_verified=false`,
`identity_verified=false`, `release_allowed=false` тогтмол хэвээр.
Бодит хүүхдийн зураг зөвшөөрөл, тусгай private compute, хамгаалалттай хадгалалт
болон устгалын бодлого, тухайн дүрийн гараар хяналтгүйгээр энэ туршилтад
дамжуулахгүй. Бодит үлгэрийн ном/дуут ном/киноны одоогийн revision gate-г
сулруулаагүй; model/data route бүрийг цаашид тусад нь баталгаажуулна.
Зураг эсвэл кино алдаа/чанарын зөрүүтэй бол хүний хяналт шаардлагатай.
Автоматаар төлбөртэй fallback хийхгүй.

## Эх сурвалж
- https://research.google.com/colaboratory/faq.html
- https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0
- https://huggingface.co/stabilityai/stable-video-diffusion-img2vid-xt
- https://huggingface.co/docs/diffusers/main/using-diffusers/svd
- https://stability.ai/license
