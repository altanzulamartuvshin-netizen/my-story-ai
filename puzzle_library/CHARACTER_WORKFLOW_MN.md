# Дүр бүтээх — бэлэн ComfyUI workflow

Энэ нь шинэ AI хөдөлгүүр биш. Албан ёсны MIT лицензтэй Qwen Image Edit 2511 графыг be42bbea934d80421cbb5b3c3959850af54f46bd commit-оос авч, хоёр жишээ эд зүйлийн зурагтай workflow-г нэг зохиомол дүрийн лавлагаатай болгож тохируулав. LoadImage → model/CLIP/VAE → positive/negative conditioning → KSampler → VAEDecode → SaveImage зангилааг хадгалсан. Turbo LoRA идэвхгүй. Үүсгэх үр дүн нь 3D хэв маягтай PNG болохоос жинхэнэ 3D GLB биш.

ComfyUI-д workflows/character_reference_qwen_2511.json-г нээж, зөвхөн зохиомол нэг хүний synthetic_reference.png зураг ашиглана. Model weight, хувилбар, лиценз, VRAM-г тусад нь шалгасны дараа локал орчинд ажиллуулна. Автомат таталт, API, хүүхдийн бодит зураг, live Studio-г идэвхжүүлэхгүй. Эх workflow-д байсан model холбоос нь татах зөвшөөрөл биш.

Охин, ах 1, ах 2, эгч, ээж, аав: тус бүр нэг зураг, нэг дүрийн candidate, тусдаа баталгаа. Өмнөх strict_character.py-ийн ганц хүүхдийн хамгаалалтыг сулруулахгүй. Дүр батлах үеийн жинхэнэ олон хүний workflow болон файлын хадгалалт хараахан холбогдоогүй.

Эх сурвалж: https://github.com/Comfy-Org/workflow_templates/blob/be42bbea934d80421cbb5b3c3959850af54f46bd/templates/image_qwen_image_edit_2511.json . MIT мэдэгдэл vendor/comfyui/LICENSE-д хадгалсан. Node graph-ийн top-level холбоосыг статик шалгасан; ComfyUI inference болон GPU runtime шалгаагүй.
