"""W03 flow plugged into the existing isolated Studio browser harness."""
import copy
import json
from playwright.sync_api import expect
import test_scene_contract as w02


def exercise(page, card, context, base, fixture, width, output):
    overview = card.locator('details').filter(has=page.locator('summary', has_text='Бүх зургийг зэрэгцүүлж шалгах')).first
    editor = overview.locator('.scene-contract-editor')

    def open_details(locator):
        if not locator.evaluate('(element) => element.open'):
            locator.locator(':scope > summary').focus()
            page.keyboard.press('Enter')

    open_details(overview);open_details(editor)
    if width == 390:
        editor.get_by_role('button', name='Үзэгдлийн гэрээний ноорог үүсгэх').click()
        expect(editor.get_by_label('Гэрээний JSON өгөгдөл')).not_to_have_value('{}')
    open_details(overview);open_details(editor)
    current = context.request.get(base + f'/api/orders/{fixture.i}').json()
    contract = copy.deepcopy(w02.FIXTURE['contract'])
    contract.update(revision=current['revision'],plan_sha256=current['story_sha256'])
    action = f'Ээж нь наалддаг цаасны тууз авчирна. Операторын засвар {width}.'
    contract['pages'][6]['scene']['action'] = action
    editor.get_by_label('Гэрээний JSON өгөгдөл').fill(json.dumps(contract, ensure_ascii=False, indent=2))
    editor.get_by_role('button', name='Үзэгдлийн гэрээ хадгалах').focus()
    page.keyboard.press('Enter')
    page.wait_for_function('action => [...document.querySelectorAll(".scene-expectations p")].some(p => p.textContent === "Үйлдэл: "+action)', arg=action)
    # Reusing the old version must fail on the real HTTP endpoint.
    stale = context.request.post(base + f'/api/orders/{fixture.i}/action',headers={'X-Story-Local':'1'},data={
        'action':'save_scene_contract','revision':current['revision'],'story_sha256':current['story_sha256'],
        'contract_revision':current['scene_contract']['contract_revision'],'contract':contract})
    assert stale.status == 400
    open_details(overview)
    tile = overview.locator(':scope > .tiles > .tile').filter(has=page.get_by_text('Үлгэрийн хуудас 7',exact=True))
    expectations = tile.locator('.scene-expectations');open_details(expectations)
    qa = expectations.locator('.offline-visual-qa');open_details(qa)
    qa.get_by_role('button',name='Зургийг офлайн харьцуулах').click()
    expect(qa.locator('.qa-binding')).to_have_text('Одоогийн харьцуулалт')
    open_details(overview);open_details(expectations);open_details(qa)
    expect(qa).to_contain_text('Автомат утгын дүн: UNKNOWN')
    expect(qa).to_contain_text('Баталсан файлын хэш таарсан')
    qa.get_by_label('Шаардлагатай: Зохиомол ээж',exact=True).select_option('MISMATCH')
    note = f'Админы нууц дотоод тэмдэглэл {width}: <b>өгөгдөл</b>'
    qa.get_by_label('Админы дотоод тэмдэглэл',exact=True).fill(note)
    qa.get_by_role('button',name='Харааны ажиглалт хадгалах').focus()
    page.keyboard.press('Enter')
    page.wait_for_function('note => [...document.querySelectorAll(".offline-visual-qa textarea")].some(el => el.value === note)',arg=note)
    # Wait for the persisted status too, rather than matching the pre-submit input.
    expect(qa.locator('.qa-operator-status')).to_contain_text('Зөрүү ажигласан')
    open_details(overview);open_details(expectations);open_details(qa)
    expect(qa.get_by_label('Админы дотоод тэмдэглэл',exact=True)).to_have_value(note)
    assert qa.locator('b').count() == 0
    customer = page.context.browser.new_context()
    try:
        response = customer.request.post(base + '/api/login',headers={'X-Story-Local':'1'},data={
            'username':'customer_a','password':'synthetic-password-a'})
        assert response.ok
        for path in (f'/api/orders/{fixture.i}', '/api/orders'):
            response = customer.request.get(base + path)
            assert response.ok
            value = response.json()
            assert note not in json.dumps(value,ensure_ascii=False)
            rows = value if isinstance(value,list) else [value]
            assert all('offline_visual_qa' not in row and 'scene_contract' not in row for row in rows)
        denied = customer.request.post(base + f'/api/orders/{fixture.i}/action',headers={'X-Story-Local':'1'},data={'action':'run_offline_visual_qa'})
        assert denied.status == 403
    finally:customer.close()
    # Open every new control group to expose intrinsic-size overflow.
    page.locator('.scene-expectations,.offline-visual-qa,.scene-contract-editor').evaluate_all('(nodes)=>nodes.forEach(n=>n.open=true)')
    dimensions = page.evaluate('({viewport:innerWidth,document:document.documentElement.scrollWidth})')
    assert dimensions['document'] <= dimensions['viewport'],dimensions
    tile.scroll_into_view_if_needed();page.screenshot(path=str(output / f'w03-quality-{width}.png'))
    return {'status':'PASS','contract_create_edit_save':'PASS','stale_edit_rejected':'PASS',
            'offline_pixels_and_bound_operator_review':'PASS','automatic_semantics':'UNKNOWN',
            'customer_note_isolation':'PASS','keyboard_save':'PASS','dimensions':dimensions,
            'screenshot':f'w03-quality-{width}.png','provider_calls':0}
