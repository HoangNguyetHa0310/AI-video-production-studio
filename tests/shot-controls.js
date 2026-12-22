// Run through playwright-cli run-code --filename on the isolated local fixture.
async page => {
  await page.goto('http://127.0.0.1:18927/?verify=shots#project/ui-fixture');
  const shot = page.locator('[data-shot="1.5"]');
  const source = shot.getByRole('combobox', { name: 'Nguồn hình' });
  await page.getByText('Chưa có khóa tạo ảnh. Dùng vector 2D.').waitFor();
  await shot.getByText('Kiểm tra nguồn hình cảnh 1.5.').waitFor();
  for (const value of ['control_room', 'signal_network', 'orbital_system']) {
    if (!await source.locator('option[value="' + value + '"]').count()) throw Error('Missing ' + value);
  }
  await shot.getByText(/2 nhịp máy/).click();
  await shot.getByText(/Chuyển dần sang cận cảnh/).waitFor();
  if (await page.locator('[data-shot="1.6"] select').count()) throw Error('Graphic has a template picker');
  await shot.screenshot({ path: 'beats.png' });
  await shot.getByRole('button', { name: 'Khóa cảnh', exact: true }).click();
  await shot.getByText(/Đã khóa/).waitFor();
  await page.reload();
  await shot.getByText(/Đã khóa/).waitFor();
  if (!await source.isDisabled() || await source.inputValue() !== 'none') {
    throw Error('Template or lock was lost after reload');
  }
  await shot.screenshot({ path: 'shot-locked.png' });
  await shot.getByRole('button', { name: 'Mở khóa' }).click();
  const response = page.waitForResponse(r => r.url().endsWith('/shots/1.5') && r.request().method() === 'PUT');
  await source.selectOption('parallax_city_walk');
  const updated = await response;
  if (!updated.ok() || (await updated.json()).shots[0].scene_template !== 'parallax_city_walk') {
    throw Error('Template change was not saved');
  }
  await shot.getByText(/Hoạt hình 2D/).waitFor();
  if (!await shot.getByRole('button', { name: 'Khóa cảnh', exact: true }).isDisabled()) {
    throw Error('Locking a shot with pending assets must be disabled');
  }
  await source.selectOption('none');
  await shot.getByText(/2 nhịp máy/).waitFor();
  await shot.getByRole('button', { name: 'Tạo lại ảnh' }).waitFor();
  const saved = page.waitForResponse(r => r.url().endsWith('/shots/1.5') && r.request().method() === 'PUT');
  await source.selectOption('signal_network');
  const dialog = page.locator('.studio-dialog');
  await dialog.locator('input.swal2-input').fill('street');
  await dialog.getByRole('button', { name: 'Áp dụng' }).click();
  await dialog.getByText(/Nhập từ 2 đến 6/).waitFor();
  await dialog.locator('input.swal2-input').fill('street, lights');
  await dialog.getByRole('button', { name: 'Áp dụng' }).click();
  const network = (await (await saved).json()).shots[0];
  if (network.scene_template !== 'signal_network' || network.scene_content.labels.join(',') !== 'street,lights') {
    throw Error('Network labels were not saved');
  }
  await shot.getByText('Hoạt hình 2D · Mạng liên kết').waitFor();
  await shot.getByText('street · lights').waitFor();
  await shot.screenshot({ path: 'signal-network.png' });
  await source.selectOption('none');
  await shot.getByText(/2 nhịp máy/).waitFor();
  return 'PASS: notices, template, lock, reload, illustration, beat recovery and network labels';
}
