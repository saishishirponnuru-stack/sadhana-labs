import { expect, test } from '@playwright/test'

const userId = '00000000-0000-4000-8000-000000000001'
const repoId = '90000000-0000-4000-8000-000000000001'
const token = 'github_pat_fixture_token_that_is_not_a_credential'

test('projects require opt-in authorization and show commit-grounded retrieval', async ({ page }) => {
  let connected = false
  let selected = false
  const jobStatus = 'completed'
  const fixtureRepo = {
    id: repoId,
    owner: 'fixture-owner',
    name: 'fixture-project',
    default_branch: 'main',
    private: true,
    indexed_sha: 'commit-fixture',
    status: 'indexed',
    last_indexed_at: '2027-01-01T00:00:00Z',
    file_count: 2,
    chunk_count: 3,
    excluded_count: 1,
  }

  await page.route('**/health/ready', async (route) => {
    await route.fulfill({
      json: {
        status: 'ready',
        app_env: 'test',
        providers: {
          database: true,
          supabase_auth: false,
          gemini: true,
          sandbox: false,
          leetcode: false,
          github_connect: true,
          embeddings: true,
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
    } else if (path === '/api/v1/github/status' && method === 'GET') {
      response = {
        connected,
        expires_at: connected ? '2027-02-01T23:59:59Z' : null,
        repositories: connected && selected ? [fixtureRepo] : [],
        note: 'Expiry date is declared by the user.',
      }
    } else if (path === '/api/v1/github/connect' && method === 'POST') {
      const body = request.postDataJSON() as { pat: string; expires_at: string }
      expect(body.pat).toBe(token)
      expect(body.expires_at).toMatch(/Z$/)
      connected = true
      response = {
        connected: true,
        login: 'fixture-owner',
        expires_at: body.expires_at,
        note: 'Token is encrypted and not returned.',
      }
    } else if (path === '/api/v1/github/available-repositories' && method === 'GET') {
      response = connected
        ? [{ ...fixtureRepo, id: '12345' }]
        : []
    } else if (path === '/api/v1/github/repositories' && method === 'POST') {
      const body = request.postDataJSON() as { owner: string; name: string }
      expect(body).toEqual({ owner: 'fixture-owner', name: 'fixture-project' })
      selected = true
      response = fixtureRepo
    } else if (path === `/api/v1/github/repositories/${repoId}/index` && method === 'POST') {
      expect(request.postDataJSON()).toEqual({ confirm_external_processing: true })
      response = {
        id: '90000000-0000-4000-8000-000000000002',
        status: jobStatus,
        started_at: null,
        finished_at: '2027-01-01T00:00:00Z',
        error: null,
        stats: { files_indexed: 2, chunks_indexed: 3 },
      }
    } else if (path === `/api/v1/github/jobs/90000000-0000-4000-8000-000000000002` && method === 'GET') {
      response = {
        id: '90000000-0000-4000-8000-000000000002',
        status: jobStatus,
        started_at: '2027-01-01T00:00:00Z',
        finished_at: '2027-01-01T00:00:00Z',
        error: null,
        stats: { files_indexed: 2, chunks_indexed: 3 },
      }
    } else if (path === '/api/v1/github/search' && method === 'POST') {
      const body = request.postDataJSON() as {
        query: string
        repo_id: string
        confirm_external_processing: boolean
      }
      expect(body.repo_id).toBe(repoId)
      expect(body.confirm_external_processing).toBe(true)
      response = {
        results: [{
          chunk_id: '90000000-0000-4000-8000-000000000010',
          repo_id: repoId,
          owner: 'fixture-owner',
          name: 'fixture-project',
          path: 'src/main.py',
          start_line: 10,
          end_line: 16,
          content: 'Fixture-only evidence for project initialization.',
          score: 0.02,
          commit_sha: 'commit-fixture',
        }],
        note: 'Fixture-only retrieval; not real repository data.',
      }
    } else if (path === `/api/v1/github/repositories/${repoId}` && method === 'DELETE') {
      selected = false
      response = { deleted: true }
    } else {
      await route.fulfill({ status: 404, json: { message: `Unmocked route: ${method} ${path}` } })
      return
    }

    await route.fulfill({ json: response })
  })

  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/login')
  await page.getByRole('button', { name: 'Continue with local DEMO' }).click()
  await page.goto('/app/projects')

  await expect(page.getByRole('heading', { name: 'Project defense' })).toBeVisible()
  await expect(page.getByText('No account or repository data is simulated here.')).toHaveCount(0)
  await page.getByLabel('Fine-grained GitHub token').fill(token)
  await page.getByLabel('Token expiry date').fill('2027-02-01')
  await page.getByRole('button', { name: 'Connect GitHub' }).click()
  await expect(page.getByText(/Connected fixture-owner/)).toBeVisible()
  await expect(page.locator('input[type="password"]')).toHaveCount(0)
  expect(await page.evaluate(() => JSON.stringify([localStorage, sessionStorage]))).not.toContain(token)

  await page.getByRole('button', { name: 'Select', exact: true }).click()
  await expect(page.getByRole('combobox', { name: 'Selected repository' })).toContainText(
    'fixture-owner/fixture-project',
  )
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: 'Index selected repository' }).click()
  await expect(page.getByText('Latest index job: completed')).toBeVisible()
  await expect(page.getByText(/Indexing was queued/)).toBeVisible()

  await page.getByLabel('Search indexed source').fill('How is the project initialized?')
  await page.getByRole('button', { name: 'Search with citations' }).click()
  await expect(page.getByText('Fixture-only evidence for project initialization.')).toBeVisible()
  await expect(page.getByRole('link', { name: 'View cited commit' })).toHaveAttribute(
    'href',
    /commit-fixture\/src\/main.py#L10-L16$/,
  )

  await page.getByRole('button', { name: 'Delete indexed repository' }).click()
  await page.getByRole('button', { name: 'Confirm repository purge' }).click()
  await expect(page.getByText('The selected repository and its indexed chunks were deleted.')).toBeVisible()
})
