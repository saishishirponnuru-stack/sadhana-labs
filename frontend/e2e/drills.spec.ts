import { expect, test } from '@playwright/test'

const userId = '00000000-0000-4000-8000-000000000001'
const attemptId = '00000000-0000-4000-8000-000000000011'
const cardId = '00000000-0000-4000-8000-000000000021'

test('authored drills separate visible runs from judged evidence and support spaced review', async ({ page }) => {
  let reviewCount = 0
  await page.route('**/health/ready', async (route) => {
    await route.fulfill({
      json: {
        status: 'ready',
        app_env: 'test',
        providers: {
          database: true,
          supabase_auth: false,
          gemini: false,
          sandbox: true,
          leetcode: false,
        },
      },
    })
  })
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
    } else if (path === '/api/v1/drills' && method === 'GET') {
      response = [{
        slug: 'longest-rising-streak',
        title: 'Longest Rising Streak',
        difficulty: 'easy',
        tags: ['arrays'],
      }]
    } else if (path === '/api/v1/drills/longest-rising-streak' && method === 'GET') {
      response = {
        id: '00000000-0000-4000-8000-000000000012',
        slug: 'longest-rising-streak',
        title: 'Longest Rising Streak',
        difficulty: 'easy',
        tags: ['arrays'],
        prompt_md: 'Return the longest contiguous increasing run.',
        starter_code: { python: 'def solve(data):\n    return None' },
        visible_tests: [{ input: [1, 2], expected: 2 }],
      }
    } else if (path === '/api/v1/drills/longest-rising-streak/start' && method === 'POST') {
      response = {
        attempt_id: attemptId,
        code: 'def solve(data):\n    return 2',
        hints_used: 0,
        solution_viewed: false,
      }
    } else if (path === '/api/v1/drills/longest-rising-streak/run' && method === 'POST') {
      response = {
        attempt_id: attemptId,
        status: 'passed',
        judged: false,
        passed: true,
        passed_count: 1,
        total: 1,
        output: '',
        duration_ms: 10,
        cases: [{ passed: true, actual: '2', error: null }],
        evidence_created: false,
        evidence_skills: [],
      }
    } else if (path === '/api/v1/drills/longest-rising-streak/submit' && method === 'POST') {
      expect(request.headers()['idempotency-key']).toBeTruthy()
      response = {
        attempt_id: attemptId,
        status: 'passed',
        judged: true,
        passed: true,
        passed_count: 3,
        total: 3,
        output: '',
        duration_ms: 18,
        cases: [],
        evidence_created: true,
        evidence_skills: ['dsa-arrays-hashing', 'dsa-problem-solving'],
      }
    } else if (path === '/api/v1/drills/longest-rising-streak/hint' && method === 'POST') {
      response = { index: 1, hint: 'Track the current run length.' }
    } else if (path === '/api/v1/drills/longest-rising-streak/solution' && method === 'POST') {
      response = {
        solution_md: 'Scan once and track the best length.',
        integrity_note: 'Viewing the solution is recorded and reduces later drill evidence weight.',
      }
    } else if (path === '/api/v1/revision/due' && method === 'GET') {
      response = reviewCount === 0
        ? [{
            id: cardId,
            problem_id: '00000000-0000-4000-8000-000000000012',
            skill_id: null,
            due_at: '2027-01-01T00:00:00Z',
            problem_slug: 'longest-rising-streak',
            problem_title: 'Longest Rising Streak',
            difficulty: 'easy',
            skill_name: null,
          }]
        : []
    } else if (path === `/api/v1/revision/${cardId}/review` && method === 'POST') {
      expect(request.postDataJSON()).toEqual({ rating: 'Good' })
      reviewCount += 1
      response = {
        card_id: cardId,
        rating: 'Good',
        reviewed_at: '2027-01-01T00:00:00Z',
        due_at: '2027-01-02T00:00:00Z',
      }
    } else {
      await route.fulfill({ status: 404, json: { message: `Unmocked route: ${method} ${path}` } })
      return
    }

    await route.fulfill({ json: response })
  })

  await page.goto('/login')
  await page.getByRole('button', { name: 'Continue with local DEMO' }).click()
  await page.goto('/app/dsa')
  await page.getByRole('link', { name: 'Longest Rising Streak' }).click()

  await expect(page.getByRole('heading', { name: 'Your solution' })).toBeVisible()
  await page.getByRole('button', { name: 'Run visible tests' }).click()
  await expect(page.getByText(/Visible tests: 1 of 1 passed/)).toBeVisible()
  await expect(page.getByText(/This run does not create demonstrated-skill evidence/)).toBeVisible()
  await page.getByRole('button', { name: 'Submit for judging' }).click()
  await expect(page.getByText(/Judged pass recorded evidence for/)).toBeVisible()
  await page.getByRole('button', { name: 'Reveal next' }).click()
  await expect(page.getByText('Track the current run length.')).toBeVisible()
  await page.getByRole('button', { name: 'View solution' }).click()
  await expect(page.getByText('Scan once and track the best length.')).toBeVisible()

  await page.getByRole('link', { name: 'Revision' }).click()
  await expect(page.getByRole('heading', { name: 'Revision queue' })).toBeVisible()
  await page.getByRole('button', { name: 'Good' }).click()
  await expect(page.getByText(/Good recorded. Next review:/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'No revision cards are due' })).toBeVisible()
})
