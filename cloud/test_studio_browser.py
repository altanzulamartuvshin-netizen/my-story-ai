from pathlib import Path
from subprocess import Popen, PIPE
import os
from playwright.sync_api import sync_playwright, expect
from base64 import b64decode

png = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
server = Popen(["node","studio_test_server.mjs"], cwd=Path(__file__).parent, stdout=PIPE, text=True)
try:
    port = int(server.stdout.readline())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        page = browser.new_page(viewport={"width":390,"height":840})
        page.set_default_timeout(3500)
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("dialog",lambda d:d.accept())

        def proxy(route):
            req=route.request
            if not req.url.startswith("https://studio.test/"):
                route.abort()
                return
            response=route.fetch(url=req.url.replace("https://studio.test",f"http://127.0.0.1:{port}"))
            route.fulfill(response=response)

        page.route("**/*",proxy)
        page.goto("https://studio.test/studio")
        def click(name):
            page.get_by_role("button",name=name,exact=True).click()
        def fill(name,value):
            page.get_by_label(name).fill(value)
        def account():
            fill("Имэйл","mock@example.invalid")
            fill("Нууц үг","synthetic-password")
        account()
        click("Бүртгүүлэх")
        click("Шинэ бүтээл үүсгэх")
        fill("Хүүхдийн нэр","Мөнхнаран")
        fill("Нас ·","5")
        fill("Үлгэрийн санаа","Сарны гүүр")
        click("Дүр нэмэх")
        fill("Дүрийн нэр","Шидэт цагаан туулай")
        fill("Тайлбар","Тусч")
        click("Хадгалах")
        page.locator("input[type=file]").first.set_input_files(dict(name="test.png",mimeType="image/png",buffer=png))
        page.get_by_role("button",name="Зураг оруулах").first.click()
        expect(page.locator("#msg")).to_contain_text("Зургийг хадгаллаа")
        click("Гарах")
        account()
        click("Нэвтрэх")
        page.get_by_role("button",name="Нээх ·").click()
        expect(page.get_by_label("Хүүхдийн нэр")).to_have_value("Мөнхнаран")
        expect(page.locator("img").first).to_have_attribute("src",__import__("re").compile("/api/projects/.*"))
        fill("Төрөл","Адал явдал")
        fill("Сургамж","Нөхөрлөл")
        page.get_by_role("checkbox").check()
        click("Үлгэр зохиох")
        click("Ном нээх")
        expect(page.locator("article")).to_have_count(12)
        expect(page.locator("article:visible")).to_have_count(1)
        click("Дараах")
        expect(page.locator("article:visible")).to_have_text("Туулайн чихнээс бяцхан од унах нь тэр!")
        click("Өмнөх")
        expect(page.get_by_role("button",name="Өмнөх")).to_be_disabled()
        page.set_viewport_size({"width":1280,"height":800})
        fill("Гарчиг","Сарны гүүр ба туулай")
        click("Засварыг хадгалах")
        expect(page.locator("section h2")).to_have_text("Сарны гүүр ба туулай")
        with page.expect_download() as f:
            page.get_by_text("EPUB · бичвэр").click()
        assert f.value.path().read_bytes().startswith(b"PK")
        assert page.pdf().startswith(b"%PDF")
        assert not errors,errors
        browser.close()
        print("PASS Chromium studio flow")
finally:
    server.terminate()
    server.wait()
