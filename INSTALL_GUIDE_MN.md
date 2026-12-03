> EXECUTION 05: Шинэчилсэн зурагтай дүр, асуулга, нууцлал, launcher болон бодит хязгаарын заавар: [PERSONALIZED_CHARACTER_MN.md](PERSONALIZED_CHARACTER_MN.md). Өмнөх release-ийн мэдээлэл нь түүхэн; зөрүүтэй бол EXEC05 зааврыг баримтална.

> **EXECUTION 02:** Шинэ нэгдсэн `FREE_CF_BOOK` туршилтын горимын заавар: [LIVE_BOOK_FACTORY_MN.md](LIVE_BOOK_FACTORY_MN.md). Өмнөх V4/LOCAL_PILOT баримт бичгийг түүхэн эх сурвалж болгон доор хадгалсан. Бодит AI, browser E2E, арилжааны эрх баталгаажаагүй.

# MY STORY AI — локал туршилтын систем

**Release: LOCAL_PILOT / FULL_SYSTEM_ACCEPTED = false.** Бодит хүүхдийн мэдээлэл, бодит төлбөр, production ашиглалт хориглоно. V4-ийн үндсэн эх код хэвээр; шинэ нэгдсэн entrypoint нь `studio.py`.

## Windows
1. ZIP-ийг тусдаа шинэ хавтаст задал. DUBMN болон CINEMA хавтаст бүү байрлуул.
2. Python 3.13 (64-bit), Python Launcher (`py`) суусан эсэхийг шалга. `START_STUDIO_WINDOWS.bat` ажиллуул. Анхны dependency суулгалтад интернет шаардагдаж болно; нэмэлт AI үйлчилгээ авахгүй.
3. Edge эсвэл браузерт http://127.0.0.1:8770/ нээгдэнэ. Энэ нь зөвхөн тухайн компьютерт ажиллах хаяг. Хэрэв порт ашиглагдаж байвал `studio.py --port 8771` гэж өөрчилж болно.
4. Бүртгэл үүсгээд зохиомол хоч, нас оруулж туршина. Админ үүсгэхийн тулд серверийг Ctrl+C-ээр зогсоож `CREATE_ADMIN_WINDOWS.bat` ажиллуул; өөрийн 12+ тэмдэгттэй нууц үг өг. Дараа нь үндсэн launcher дахин ажиллуул.
5. Админ зөвшөөрөл нь туршилтынх, төлбөр баталгаажуулсан баримт биш. Номын файлууд READY болсон үед хэрэглэгч татаж авна.

## Linux / macOS
```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.lock
export STORY_ENABLE_AI=0
python studio.py --init-admin localadmin
python studio.py --open-browser
```
Кирилл фонт илрэхгүй бол системийн хууль ёсны TTF фонтын замыг `STORY_FONT` болон `STORY_BOLD_FONT` хувьсагчаар өг. Фонтын файл багцад ороогүй.

## Docker (бэлтгэсэн, build NOT_RUN)
`docker build -t my-story-ai:local .`.
Linux дээр зөвхөн локал хаягаар ашиглах жишээ: `docker run --rm --network host -v story-data:/app/data my-story-ai:local`. Windows/macOS дээр native launcher ашиглана; host networking дэмжлэгийг тусад нь баталгаажуулаагүй. Нийтийн порт бүү нээ.

## Шалгалт
`python -m unittest discover -s tests -p 'test_*.py'` болон `python tests/http_e2e.py`. Сүүлийнх түр хавтаст зохиомол хэрэглэгч, захиалга үүсгэж устгана; AI API дууддаггүй. Flipbook browser тестэд Playwright болон Chromium шаардлагатай (`python flipbook/test_reader.py samples/integrated_fixture/FIXTURE_FLIPBOOK.html evidence/reader-local`). Бүрэн браузерийн `tests/browser_e2e.py` тест энэ орчинд localhost navigation policy-оор BLOCKED.

## Мэдээлэл
Default `data/` хавтас private локал; `STORY_DATA_DIR` өөрчилж тусгаарлана. Нэгдсэн сервер ажиллаж байхад V4 `server.py`-г ижил өгөгдөлтэй зэрэг ажиллуулахгүй. Датаг ZIP, Git эсвэл олон нийтэд бүү нийтэл. Нууц түлхүүргүйгээр default fixture ажиллана. `requirements.lock` нь одоогийн туршсан dependency хувилбар; fresh internet install, Windows launcher, Docker runtime хараахан хараат бусаар батлагдаагүй.
