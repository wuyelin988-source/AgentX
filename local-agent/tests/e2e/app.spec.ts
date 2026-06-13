import { expect, test } from '@playwright/test'

test('home page exposes core Agent X entry points', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('你的全能工作伙伴')).toBeVisible()
  await expect(page.getByRole('button', { name: '定时任务：设好规则自动执行，不用你管' })).toBeVisible()
  await expect(page.getByPlaceholder('输入问题，或粘贴图片分析...')).toBeVisible()
})

test('sidebar opens skill market and cron manager', async ({ page }) => {
  await page.goto('/')

  await page.getByRole('button', { name: /技能/ }).first().click()
  await expect(page.getByRole('heading', { name: '技能' })).toBeVisible()
  await page.getByRole('button', { name: '关闭', exact: true }).click()

  await page.getByRole('button', { name: /定时任务/ }).first().click()
  await expect(page.getByRole('heading', { name: '定时任务' })).toBeVisible()
  await expect(page.getByLabel('定时任务类型')).toBeVisible()
  await page.getByLabel('关闭定时任务').click()
})

test('settings exposes memory and WPS controls', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('打开设置').click()
  await expect(page.getByRole('heading', { name: '设置', exact: true })).toBeVisible()

  await page.getByRole('button', { name: '频道' }).first().click()
  await expect(page.getByText('管理 WPS 协作频道与消息推送')).toBeVisible()
  await expect(page.getByRole('button', { name: '即将推出' })).toBeVisible()

  await page.getByRole('button', { name: '记忆' }).first().click()
  await expect(page.getByText('USER.md 用户画像')).toBeVisible()
  await expect(page.getByLabel('USER.md 用户画像内容')).toBeVisible()

  await page.getByRole('button', { name: '诊断' }).first().click()
  await expect(page.getByRole('heading', { name: '系统诊断' })).toBeVisible()
  await expect(page.getByText('后端服务')).toBeVisible()
  await expect(page.getByText('Python 环境')).toBeVisible()
  await expect(page.getByText('浏览器自动化')).toBeVisible()
  await expect(page.getByRole('button', { name: '重新检查' })).toBeVisible()
  await expect(page.getByRole('button', { name: /复制报告/ })).toBeVisible()
})

test('diagnostics still shows actionable state when backend is offline', async ({ page }) => {
  await page.route('**/api/health', (route) => route.abort())
  await page.route('**/api/diagnostics', (route) => route.abort())

  await page.goto('/')
  await page.getByLabel('打开设置').click()
  await page.getByRole('button', { name: '诊断' }).first().click()

  await expect(page.getByRole('heading', { name: '系统诊断' })).toBeVisible()
  await expect(page.getByText('后端暂不可用')).toBeVisible()
  await expect(page.getByText('backend_unreachable')).toBeVisible()
  await expect(page.getByText('建议：复制诊断报告后重启应用')).toBeVisible()
  await expect(page.getByRole('button', { name: /复制报告/ })).toBeEnabled()
})
