# MY STORY AI — 3D Puzzle, W12 дээрх тусгаарласан туршилт

Үндсэн W12 код, захиалга, батлагдсан зураг, quota, төлбөр, live Studio-г өөрчлөхгүй. Зөвхөн зохиомол дүрийн локал CLI candidate. Бүтээгдэхүүнд release хийхгүй.

## Холболт
- W08 visual_continuity.py: 13 үзэгдлийн бүртгэл, дүр болон эд зүйлийн төлөв, forbidden ID, story hash.
- puzzle3d.py: локал GLB бүртгэл, SHA-256, лицензийн хяналт, page transforms, нэг entity/state-н нэг asset; 13 рендерийн job.
- puzzle3d_blender.py: Blender headless GLB import, grouping, камер, гурван гэрэл, Cycles CPU, 1800 px PNG.
- Одоо байгаа print_pdf.py: 210 мм квадрат PDF, 3 мм bleed, 300 DPI preflight. flipbook/build_flipbook.py: offline цахим ном. Ном зөвхөн candidate; нүдээр шалгах шаардлагатай.
- Asset source: зөвшөөрөгдсөн, өөрийн эсвэл CC0 GLB. Лицензийн нотолгоог оператор шалгана. Энд гаднын source code, модель, asset хуулж оруулаагүй.
- Дараагийн adapter candidates: Blender/MPFB, TripoSR, Rigify, Poly Haven, ComfyUI, Qwen/FLUX. Лиценз, weight, GPU, нууцлал тус бүр батлагдахаас өмнө суулгахгүй. Одоогоор эдгээрийг холбосон гэж үзэхгүй.

## Локал хэрэглээ
Python 3.11+, repository requirements, өөрөө баталгаажуулж суулгасан Blender шаардлагатай. Нэмэлт API $0; автомат install/download байхгүй.
    
    python -m unittest discover -s tests -p test_puzzle3d.py -v
    python puzzle3d.py plan manifest.json /private/assets
    python puzzle3d.py render manifest.json /private/assets --output /private/new-candidate

Windows/WSL дээр --blender параметрээр executable зааж болно. Output хавтас шинээр үүснэ, хуучин файл дарахгүй. Хувийн asset болон output-ийг Git-д оруулахгүй. Манифест нь локал операторын итгэмжлэгдсэн input; public upload API биш.

## Manifest
synthetic_only: true; plan: existing 12-page story plan; registry: W08 visual continuity registry; reviewed_registry_sha256: vc.digest(registry) (operator reviewed declaration, not authenticated real child likeness approval).
assets: mapping entity_id -> state -> {file, sha256, license, source, reviewed}. Non-objects use state base, objects use the declared page object state. Only OWNED or CC0-1.0 accepted.
layouts: mapping cover and page01..page12 -> {camera:[x,y,z], target:[x,y,z], transforms:{entity_id:{location:[x,y,z],rotation:[degrees,degrees,degrees],scale:[x,y,z]}}}. Exact present IDs only. GLB local, embedded texture only. Static geometry only; rig/pose controls not implemented.

## Нотолгоо ба үлдэгдэл
Base 6fcfb7e69416a6a9b24aa9f1ebe4e04c2dba4848. New isolated local unit tests: 7 PASS; py_compile PASS. Blender not installed in verification environment. W12 full regression and genuine 3D image/PDF generation NOT RUN. No identity, visual quality, GPU speed, production, browser or payment PASS. W12 page10 authorization and guards unchanged. No new AI model calls. Next: synthetic complete scene manifest, actual Blender render, compare images, verify GPU, then add real model/rig adapters and existing Studio integration separately. No private inputs.
