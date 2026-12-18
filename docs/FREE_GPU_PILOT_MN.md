# My Story AI — төлбөр нэмэхгүй GPU туршилтын төлөвлөгөө
2026-12-18 · Candidate-д зориулсан техникийн судалгаа, үйлдвэрлэлийн үйлчилгээ биш.

## Одоогийн бодит үр дүн
- Локал QA машинд CUDA GPU, PyTorch/Diffusers/Qwen/Wan/Ollama бодитоор бэлэн биш. FFmpeg байгаа.
- Sandbox Worker-ийн одоогийн тохиргоонд R2, D1 байна; GPU ажиллуулах AI binding харагдаагүй. Tunnel-ийн жагсаалтыг эрхийн улмаас баталгаажуулж чадаагүй. Энэ нь өөр сервер байхгүй гэсэн үг биш.
- Chromium дээр зохиомол зургаар 10 нүүртэй PDF, дүр бүрийн дууг батлах, 14 богино хөдөлгөөнт үзэгдлийг батлах, бүтэн MP4 болон утасны харагдацыг шалгасан. AI зураг, текст, дуу, хөдөлгөөнийг орлуулсан синтетик fixture байсан. Бодит дүрийн төстэй байдал, чанар, хоолой, амны хөдөлгөөн шалгагдаагүй.
- Бодит хүүхдийн зураг, нэр, эх бичвэр, API түлхүүр, бодит аудиог энэ судалгаагаар гаднын GPU-д дамжуулахгүй.

## Боломжит тооцоолох орчин
| Сонголт | Боломж | Хязгаар / шийдвэр |
|---|---|---|
| Google Colab Free | Notebook GPU, төлбөргүй жижиг туршилт | GPU төрөл, хугацаа, квот баталгаагүй; 12 цаг хүртэл байж болно. Зөвхөн notebook дотор идэвхтэй batch туршилт; production сервер, public tunnel, хамгаалалт тойрохгүй. |
| Kaggle Notebooks | T4 x2, тус бүр 16 GB (P100 2026-09-15-нд зогссон) | Хоёр GPU-г нэг 32 GB GPU гэж үзэхгүй; model sharding тусгай хэрэгтэй. Квот, дараалал өөрчлөгдөнө. |
| Hugging Face ZeroGPU | Бэлэн demo-г өдөр тутмын хязгаарт үнэгүй ашиглах | Гадны demo-д хувийн зургаа өгөхгүй; тогтвортой private production үйлчилгээ гэж үзэхгүй. |
| Cloudflare Workers AI | Өдөрт 10,000 neuron үнэгүй хуваарилалт | Paid төлөвлөгөө хэтэрвэл төлбөртэй. Одоогийн worker дээр Wan GPU холболт алга; энэ нь Wan видео серверийн орлуулах хувилбар биш. Эхлээд тухайн модель, тариф, хувийн өгөгдлийн нөхцөл, төлбөрийн хатуу хамгаалалтыг баталгаажуулна. |

## Загварын сонголт
- Өндөр чанарын одоо байгаа route: Qwen-Image-Edit-2511, Wan2.2 TI2V-5B. Wan 720p-ийн upstream жишээ нь 24 GB орчим GPU-тэй бөгөөд жинхэнэ ажиллах эсэхээс хамаарна; Qwen-ийн одоогийн runtime CUDA/BF16 шалгана.
- 16 GB орчим GPU-д турших шинэ image route: FLUX.2 [klein] 4B (Apache-2.0, multi-reference edit). Model card ~13 GB VRAM гэж дурдсан; бодит GPU, dtype, RAM, диск, pinned dependency таарах эсэхийг тестлэнэ.
- Бага VRAM video route: LTX-Video 2B distilled, image-to-video. 13B хувилбараас чанар буурч болно. Үнэгүй GPU-д багтана гэж батлаагүй. Тусдаа adapter болон checkpoint-ийн нөхцөл, лиценз, санах ойн тест шаардлагатай.
- GPU олдохгүй бол CPU/FFmpeg-ээр зурагт ном, аудио угсралт, энгийн motion preview; жинхэнэ генератив 3D хүүхэлдэйн кино гэж үзэхгүй. Generative image-to-video нь 3D мэт дүрстэй видео; rigged 3D mesh эсвэл баталгаатай lip sync биш.

## Үнэгүй notebook pilot (дараагийн шат, хараахан ажиллуулаагүй)
1. Үнэгүй Colab эсвэл Kaggle account дээр шинэ private notebook нээж, GPU сонгож хуваарилалт харна. Хэрэглэгчийн зураг, нэр, түлхүүр, private DB ашиглахгүй.
2. `nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader,nounits`, PyTorch CUDA ба BF16 дэмжлэг, RAM, диск шалгана. 24 GB GPU байвал өндөр шаардлагатай route, 16 GB бол жижиг загварын route-г турших үндэслэл болохоос амжилтын баталгаа биш.
3. Candidate кодын зохиомол fixture ашиглан нэг зураг үүсгэх/засах, хоёр кадарт ижил дүр хадгалах, 3–5 секундийн нэг видео үүсгэх. Загварын хувилбар, latency, peak VRAM, алдаа, дүрийн холбоо, хөдөлгөөн, лицензийн нөхцөлийг тэмдэглэнэ.
4. Хангалттай үр дүн гарвал системийн тодорхой adapter, revision ID, asset hash, бүх баталгаатай холбоно. Чанар хангахгүй бол алдааг тодорхой харуулж зогсооно; AI-гаар хийсэн гэж mock result харуулахгүй. Үнэгүй quota дуусвал автоматаар төлбөртэй inference дуудахгүй.
5. Хүүхдийн бодит зураг зөвхөн тодорхой үйлчилгээ, зорилго, хадгалалт/устгалын горим, гуравдагч талд дамжуулах зөвшөөрөл бүрдсэн үед тусгайлан туршина. Нийтийн GitHub, notebook output, public demo, логт хувийн өгөгдөл оруулахгүй. Одоогийн local-only production gate-г сулруулахгүй.
6. Ном, дуу, кино гаргахдаа нэг баталсан зохиолын revision, дүрийн ID, хоолойн ID, дуудлагын хувилбар, кадрын hash зэрэг мэдээллийг хадгална. Дууны чанар ба lip sync-г тусад нь сонсож/үзэж зөвшөөрнө.

## Давтагдах бэлэн байдлын шалгалт
```sh
python private_story_preflight.py --check-local-ollama
python qa_private_story_browser.py --browser /path/to/chromium
```
Эхнийх нь зөвхөн prerequisite; операторын локал тохиргоог шалгана, кредит шалгахгүй, модель татахгүй. Хоёр дахь нь Playwright + Chromium + FFmpeg шаардлагатай, синтетик smoke test; бодит AI биш. Windows: `CHECK_MY_STORY_GPU_WINDOWS.ps1`.

## Албан ёсны эх сурвалж
- https://research.google.com/colaboratory/faq.html
- https://www.kaggle.com/docs/notebooks
- https://www.kaggle.com/product-announcements/735239
- https://huggingface.co/docs/hub/spaces-zerogpu
- https://developers.cloudflare.com/workers-ai/platform/pricing/
- https://github.com/Wan-Video/Wan2.2
- https://huggingface.co/Qwen/Qwen-Image-Edit-2511
- https://huggingface.co/black-forest-labs/FLUX.2-klein-4B
- https://github.com/Lightricks/LTX-Video
