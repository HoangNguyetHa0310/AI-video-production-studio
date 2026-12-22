// Run only against tests/preview_shots.py. Intercept DELETE even on the isolated fixture.
async page => {
  const base = 'http://127.0.0.1:18927';
  const errors = [];
  const onError = e => errors.push(e.message);
  const onDialog = dialog => { errors.push('Browser dialog'); void dialog.dismiss(); };
  page.on('pageerror', onError);
  page.on('dialog', onDialog);
  const check = (ok, msg) => { if (!ok) throw Error(msg); };
  const url = base + '/api/projects/delete-fixture';
  let requests = 0;
  const intercept = route => {
    if (route.request().method() !== 'DELETE') return route.continue();
    requests++;
    return route.fulfill({status: 409, json: { detail: 'Đang xử lý, hãy thử lại sau.' }});
  };
  await page.route(url, intercept);
  try {
    await page.setViewportSize({width: 1366, height: 850});
    await page.goto(base + '/?verify=studio#project/ui-fixture');
    const search = page.locator('#projectSearch');
    const dialog = page.locator('.studio-dialog');
    const trash = page.locator('[data-delete-project="delete-fixture"]');
    await trash.waitFor();
    await search.fill('ban nhap');
    check(await page.locator('.project-row').count() === 1, 'Search');
    await trash.click();
    await dialog.waitFor();
    check(await dialog.locator('strong').textContent() === 'Bản nháp <kiểm tra> & tên dự án rất dài trên màn hình điện thoại', 'Title changed');
    check(await page.locator('.swal2-cancel:focus').count() === 1, 'Unsafe focus');
    await page.keyboard.press('Escape');
    await dialog.waitFor({state:'hidden'});
    check(!requests, 'Cancelled deletion');
    await trash.click();
    await dialog.locator('.swal2-confirm').click();
    const toast = page.locator('.studio-toast.error');
    await toast.getByText('Đang xử lý, hãy thử lại sau.').waitFor();
    check(requests === 1, 'Repeated deletion');
    await toast.getByLabel('Đóng thông báo').click();
    await toast.waitFor({state:'hidden'});
    await page.locator('#newProjectBtn').click();
    await page.locator('#rawInput').fill('Kịch bản riêng');
    await page.locator('#loadSampleBtn').click();
    await dialog.locator('.swal2-cancel').click();
    check(await page.locator('#rawInput').inputValue() === 'Kịch bản riêng', 'Draft lost');
    await page.locator('#loadRaceSampleBtn').click();
    await dialog.locator('.swal2-confirm').click();
    check((await page.locator('#rawInput').inputValue()).includes('Video 2 phút'), 'Sample not applied');
    await page.setViewportSize({width:375, height:812});
    await page.locator('#toggleSidebar').click();
    await trash.click();
    await dialog.waitFor();
    check(await dialog.evaluate(e => e.getBoundingClientRect().right <= innerWidth), 'Mobile modal overflow');
    await page.keyboard.press('Escape');
    await dialog.waitFor({state:'hidden'});
    await page.locator('#closeSidebar').click();
    check(!await page.locator('#sidebar').isVisible(), 'Drawer remained open');
    check(!errors.length, errors.join(', '));
    return 'PASS: filtered projects, title escaping, keyboard, cancel, one mocked DELETE, error toast, sample switch and mobile';
  } finally {
    await page.unroute(url, intercept);
    page.off('pageerror', onError);
    page.off('dialog', onDialog);
  }
}
