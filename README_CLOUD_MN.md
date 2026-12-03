# MY STORY AI — EXEC14: private Codespaces pilot

**CLOUD_LAUNCH_PREPARED. CODESPACE_NOT_CREATED. LIVE_AI_BLOCKED. PRODUCTION_NO_GO.**

Энэ багц нь EXEC12-ийн тусгаарласан `LOCAL_SNAPSHOT` эх кодоос гаргасан, браузерээр ажиллуулах жижиг хувилбар. Эзэмшигчийн `fb039d0` эсвэл дараагийн working tree биш. Анхны EXEC12 архивыг өөрчлөөгүй. Номын давхардсан демо PDF/HTML, шаардлагагүй түүхий судалгааны тайлан, хэрэглэгчийн мэдээлэл, локал өгөгдлийн сан, нууц түлхүүр оруулаагүй. Runtime knowledge base, quarantine, evidence cards болон гурван fixture preview хадгалагдсан.

## GitHub-д хийх нэг удаагийн тохиргоо

1. Хувийн GitHub бүртгэлийн Codespaces үлдсэн compute/storage, billing хамгаалалтыг шалга. Төлбөр нэмэгдэх боломжтой бол эхлүүлэхгүй. Зөвхөн хоёр цөмтэй машин, private repository ашигла. DUBMN/ANUFLIX репозиторт хүрэхгүй.
2. MY STORY AI-д шинэ тусдаа **Private** репозитор үүсгээд энэ ZIP-ийн агуулгыг root-д байрлуул. Хуучин эх код дээр дарж бичихгүй. Work Cloud Browser ашиглах боломжтой бол файлыг үүлэн компьютерээс байрлуулж, эзэмшигчийн компьютер дээр юу ч суулгахгүй. Хэрэв гар аргаар хийх бол ZIP-ийг Codespaces-ийн браузерийн Explorer-д upload хийж, зөвхөн үүлэн workspace-д задлах хувилбар бий.
3. Code → Codespaces → Create codespace. Үлдэгдэл үнэгүй эрх болон зардлын хамгаалалт батлагдсаны дараа л үүсгэнэ. `.devcontainer/devcontainer.json`-д Python, 8770 port, dependency setup заасан. Setup нь pip install болон smoke test ажиллуулдаг. Шинэ Codespace-ийн энэ build-ийг бодитоор ажиллуулаагүй.
4. Ports цэсэд 8770 нь **Private** эсэхийг шалга. Автоматаар forward хийгдээгүй бол 8770-ийг private байдлаар forward хий. Public эсвэл Organization visibility ашиглахгүй.
5. Codespace-ийн terminal дээр (ZIP-ийг blank codespace-д задалсан бол эхлээд `bash CLOUD_SETUP.sh`):

```bash
bash START_PRIVATE_CLOUD.sh --confirmed-zero-cost --init-admin
bash START_PRIVATE_CLOUD.sh --confirmed-zero-cost
```

Эхний команд `pilot_admin` хэрэглэгчийг нэг удаа үүсгэнэ. Нууц үгээ нууц оролтоор өгнө. Хоёр дахь команд яг 8770 private port болон personal private repository шалгаад серверийг loopback дээр асаана. `--confirmed-zero-cost` нь бодит billing-г өөрөө шалгадаг автомат API биш; эзэмшигчийн шалгасан баталгаа. Port шалгалт амжилтгүй бол сервер асахгүй. Port-ын visibility-г дараа нь public болгохгүй.

6. Терминалд хэвлэгдэх HTTPS хаягийг нээ. GitHub хувийн хандалт болон программын нэвтрэх хамгаалалтаар зөвхөн зохиомол хүүхдийн профайл, fixture ном, sandbox төлбөр туршина. Бодит хүүхдийн хувийн зураг, бодит төлбөр, Cloudflare AI дуудаж болохгүй. Серверийн ажиллагааг `Ctrl+C`, үүлэн машиныг Codespaces → Stop codespace-аар зогсоо. Зогссон Codespace ч storage хэрэглэнэ. Өгөгдөл устгахын өмнө шаардлагатай нөөц, баталгаажуулалт авна.

## Шинэчлэл

- `codespace_security.py`: зөвхөн тодорхой Codespace HTTPS origin, localhost proxy, `X-Story-Local`, POST Origin шаардлага. Cookie-д Secure нэмсэн; өмнөх localhost горим хэвээр. Preview bypass ашиглаагүй.
- `CLOUD_SETUP.sh`: цэвэр cloud dependency бэлтгэх. Өмнөх lockfile-д runtime import хийдэг `pypdf` дутуу байсан тул туршсан `5.9.0` хувилбарыг нэмсэн.
- `START_PRIVATE_CLOUD.sh`: GitHub CLI private repo/port шалгалт, тусдаа `.story-cloud-pilot/` өгөгдлийн сан, AI, бодит хүүхэд, бодит төлбөр OFF. Sandbox ON. Runtime data Git ignore-д орсон.
- `tests/test_codespace_security.py`: 6/6 PASS, үүнээс 1 тест бодит localhost HTTP subprocess дээр Codespaces Host/Origin headers-ийг дуурайлган шалгасан; actual GitHub proxy/TLS/port privacy PASS биш.
- `EVIDENCE/LOCAL_SMOKE.json`: 11/11 localhost smoke PASS. Бодит AI дуудлага 0. Нэмэлт үйлчилгээний зардал $0.

## Үлдсэн blocker

Одоогийн ChatGPT GitHub connector-д repository үүсгэх болон Codespaces үүсгэх/асаах үйлдэл байхгүй. `gh` CLI, runtime GitHub token болон Cloudflare token энэ container-д байхгүй. GitHub account холболт зөв байсан ч тусдаа MY STORY AI repo олдоогүй. Remote repository, actual Codespace, private port read-back, HTTPS URL, browser E2E хийгдээгүй. Cloudflare-ийн account/quota болон real-child Qwen тусдаа blocker хэвээр.
