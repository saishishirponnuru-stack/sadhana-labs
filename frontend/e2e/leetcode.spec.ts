import { expect, test } from '@playwright/test'

const userId = '00000000-0000-4000-8000-000000000001'

test('LeetCode metadata stays optional, imports are explicitly self-reported, and no credentials are collected', async ({ page }) => {
  let connected = false
  let submissions: {
    submission_id: string
    title_slug: string
    title: string
    difficulty: 'easy' | 'medium' | 'hard'
    accepted_at: string
    origin: 'sync' | 'manual' | 'import'
  }[] = []
  await page.setViewportSize({ width: 360, height: 800 })
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request()
    const method = request.method()
    const path = new URL(request.url()).pathname
    let response: unknown = {}

    if (path === '/api/v1/me' && method === 'GET') {
      response = {
        user_id: userId,
        display_name: null,
        timezone: 'Asia/Kolkata',
        target_graduation_year: null,
        onboarding_step: 'complete',
        settings: { daily_budget_minutes: 120 },
        created_at: '2027-01-01T00:00:00Z',
        updated_at: '2027-01-01T00:00:00Z',
      }
    } else if (path === '/api/v1/leetcode/status' && method === 'GET') {
      response = {
        connected,
        username: connected ? 'practice_user' : null,
        sync_status: connected ? 'degraded' : 'disconnected',
        last_synced_at: null,
        streak: 0,
        streak_timezone: 'Asia/Kolkata',
        latest_job: null,
        public_sync_enabled: false,
        evidence_note: 'Public sync does not verify username ownership.',
      }
    } else if (path === '/api/v1/leetcode/daily' && method === 'GET') {
      response = {
        state: 'disabled',
        enabled: false,
        challenge: null,
        completed: false,
        completion_origin: null,
        message: 'Public challenge metadata is disabled; no challenge data is fabricated.',
      }
    } else if (path === '/api/v1/leetcode/submissions' && method === 'GET') {
      response = submissions
    } else if (path === '/api/v1/leetcode/connect' && method === 'POST') {
      expect(request.postDataJSON()).toEqual({ username: 'practice_user' })
      connected = true
      response = {
        connected: true,
        username: 'practice_user',
        sync_status: 'degraded',
        last_synced_at: null,
        streak: 0,
        streak_timezone: 'Asia/Kolkata',
        latest_job: null,
        public_sync_enabled: false,
        evidence_note: 'Public sync does not verify username ownership.',
      }
    } else if (path === '/api/v1/leetcode/import' && method === 'POST') {
      const body = request.postDataJSON() as { format: string; content: string }
      expect(body.format).toBe('json')
      const rows = JSON.parse(body.content) as { confirmed: boolean; title: string }[]
      expect(rows).toHaveLength(1)
      expect(rows[0].confirmed).toBe(true)
      submissions = [{
        submission_id: 'submission-fixture-1',
        title_slug: 'two-sum',
        title: rows[0].title,
        difficulty: 'easy',
        accepted_at: '2027-01-01T00:00:00Z',
        origin: 'import',
      }]
      response = {
        received: 1,
        imported: 1,
        duplicates: 0,
        evidence_created: 1,
        evidence_label: 'self-reported',
      }
    } else if (path === '/api/v1/leetcode/disconnect' && method === 'DELETE') {
      connected = false
      submissions = []
      response = {
        disconnected: true,
        evidence_retained: true,
        message: 'Connection metadata and submission details were removed. Immutable evidence events remain.',
      }
    } else {
      await route.fulfill({ status: 404, json: { message: `Unmocked route: ${method} ${path}` } })
      return
    }

    await route.fulfill({ json: response })
  })

  await page.goto('/login')
  await page.getByRole('button', { name: 'Continue with local DEMO' }).click()
  await page.goto('/app/leetcode')

  await expect(page.getByRole('heading', { name: 'LeetCode practice' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
  await expect(page.getByRole('heading', { name: 'Challenge metadata is disabled' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Sync public metadata' })).toBeDisabled()
  await expect(page.getByText(/Never enter a LeetCode password, session cookie/)).toBeVisible()

  await page.getByLabel('LeetCode username').fill('practice_user')
  await page.getByRole('button', { name: 'Save username' }).click()
  await expect(page.getByText('Username saved. Public metadata sync does not verify account ownership.')).toBeVisible()

  await page.getByRole('textbox', { name: 'Metadata' }).fill(JSON.stringify([{
    submission_id: 'submission-fixture-1',
    title_slug: 'two-sum',
    title: 'Two Sum',
    difficulty: 'easy',
    accepted_at: '2027-01-01T00:00:00Z',
    confirmed: true,
  }]))
  await page.getByRole('button', { name: 'Import confirmed metadata' }).click()
  await expect(page.getByText(/Imported 1; 0 duplicate/)).toBeVisible()
  await expect(page.getByRole('link', { name: 'Two Sum' })).toBeVisible()
  await expect(page.getByText('Self-reported', { exact: true })).toBeVisible()

  await page.getByRole('button', { name: 'Disconnect LeetCode' }).click()
  await page.getByRole('button', { name: 'Confirm disconnect' }).click()
  await expect(page.getByText(/Immutable evidence events remain/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'No accepted submissions recorded' })).toBeVisible()
})
