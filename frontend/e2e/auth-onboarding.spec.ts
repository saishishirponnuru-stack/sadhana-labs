import { expect, test, type Page } from '@playwright/test'

const userId = '00000000-0000-4000-8000-000000000001'
const skillId = '10000000-0000-4000-8000-000000000001'

function profile() {
  return {
    user_id: userId,
    display_name: null,
    timezone: 'Asia/Kolkata',
    target_graduation_year: null,
    onboarding_step: 'welcome',
    settings: { daily_budget_minutes: 120 },
    created_at: '2027-01-01T00:00:00Z',
    updated_at: '2027-01-01T00:00:00Z',
  }
}

function skill(claimedLevel: number | null) {
  return {
    id: skillId,
    slug: 'dsa-arrays-hashing',
    name: 'Arrays and Hashing',
    category: 'dsa',
    half_life_days: 60,
    claimed_level: claimedLevel,
    claimed_at: claimedLevel === null ? null : '2027-01-01T00:00:00Z',
    demonstrated: null,
    confidence: 0,
    evidence_count: 0,
    last_evidence_at: null,
    gap: null,
    model_version: 'beta-v1',
    evidence_basis: 'insufficient_evidence',
  }
}

async function mockAPI(page: Page) {
  let currentProfile = profile()
  let currentSkill: ReturnType<typeof skill> | null = null
  let submittedClaims: { skill_id: string; claimed_level: number }[] | null = null
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request()
    const method = request.method()
    const path = new URL(request.url()).pathname
    let response: unknown = {}

    if (path === '/api/v1/me' && method === 'GET') {
      response = currentProfile
    } else if (path === '/api/v1/me' && method === 'PATCH') {
      currentProfile = { ...currentProfile, ...request.postDataJSON() }
      response = currentProfile
    } else if (path === '/api/v1/me/targets' && method === 'GET') {
      response = []
    } else if (path === '/api/v1/skills' && method === 'GET') {
      response = [{
        id: skillId,
        slug: 'dsa-arrays-hashing',
        name: 'Arrays and Hashing',
        category: 'dsa',
        half_life_days: 60,
      }]
    } else if (path === '/api/v1/me/onboarding/step' && method === 'POST') {
      currentProfile = { ...currentProfile, onboarding_step: request.postDataJSON().step }
      response = currentProfile
    } else if (path === '/api/v1/me/skills/claimed' && method === 'PUT') {
      submittedClaims = (
        request.postDataJSON() as {
          skills: { skill_id: string; claimed_level: number }[]
        }
      ).skills
      currentSkill = skill(submittedClaims[0].claimed_level)
      response = [currentSkill]
    } else if (path === '/api/v1/me/skills' && method === 'GET') {
      response = currentSkill ? [currentSkill] : []
    } else if (path === '/api/v1/me/plan/today' && method === 'GET') {
      response = {
        id: null,
        plan_date: '2027-01-01',
        generated_by: 'deterministic',
        rationale: 'No plan has been generated for today.',
        status: 'not_generated',
        budget_minutes: 120,
        total_minutes: 0,
        items: [],
        notices: ['No due revision cards are available.'],
      }
    } else if (path === '/api/v1/leetcode/status' && method === 'GET') {
      response = {
        connected: false,
        username: null,
        sync_status: 'disconnected',
        last_synced_at: null,
        streak: 0,
        streak_timezone: 'Asia/Kolkata',
        latest_job: null,
        public_sync_enabled: false,
        evidence_note: 'No LeetCode account data is connected.',
      }
    } else {
      await route.fulfill({ status: 404, json: { message: `Unmocked route: ${method} ${path}` } })
      return
    }

    await route.fulfill({ json: response })
  })

  return {
    submittedClaims: () => submittedClaims,
  }
}

test('local DEMO onboarding resumes into a data-backed shell without conflating claims and evidence', async ({ page }) => {
  const mocks = await mockAPI(page)
  await page.goto('/app')
  await expect(page).toHaveURL(/\/login$/)
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Sadhana Labs' })).toBeFocused()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Continue with local DEMO' })).toBeFocused()
  await page.goto('/login')
  await page.getByRole('button', { name: 'Continue with local DEMO' }).click()

  await expect(page.getByRole('heading', { name: 'A practice plan starts with your goals.' })).toBeVisible()
  await page.getByRole('button', { name: 'Set up my goals' }).click()
  await page.getByRole('button', { name: 'Continue without a target' }).click()
  await expect(page.getByRole('heading', { name: 'What skills do you claim today?' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'What skills do you claim today?' })).toBeVisible()

  await page.getByRole('checkbox', { name: 'Arrays and Hashing' }).check()
  await page.getByRole('button', { name: 'Save claims and continue' }).click()
  await page.getByRole('button', { name: 'Skip for now' }).click()
  await page.getByRole('button', { name: 'Continue without connecting' }).click()
  await page.getByRole('button', { name: 'Save and finish setup' }).click()

  await expect(page.getByRole('heading', { name: 'Your practice, grounded in evidence.' })).toBeVisible()
  await expect(page.getByText('Claimed: 3/5 (self-reported)')).toBeVisible()
  await expect(page.getByText('Demonstrated: Not yet assessed')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'No plan has been generated today' })).toBeVisible()
  expect(mocks.submittedClaims()).toEqual([{ skill_id: skillId, claimed_level: 3 }])
})
