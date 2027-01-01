import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

declare global {
  interface Window {
    __sadhanaLongTasks: number[]
  }
}

const screenshotDirectory = fileURLToPath(
  new URL('../../docs/screenshots/', import.meta.url),
)

test('desktop Practice Loop remains readable and keyboard-operable', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 980 })
  await page.goto('/')
  await expect(
    page.getByRole('heading', { name: /practice that proves itself/i }),
  ).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Practice Loop stages' }).getByRole('link')).toHaveCount(5)
  await expect(page.getByText(/Illustrative visual only · no user data/i)).toBeVisible()
  await expect.poll(async () =>
    (await page.locator('.practice-canvas').count()) +
    (await page.locator('.loop-poster').count()),
  ).toBeGreaterThan(0)
  if (await page.locator('.practice-canvas').count()) {
    await expect(page.locator('.scene-holder.is-ready')).toBeVisible({ timeout: 10000 })
  } else {
    await expect(page.getByRole('img', { name: /hollow cream claimed-skill nodes/i })).toBeVisible()
  }
  await mkdir(screenshotDirectory, { recursive: true })
  await page.screenshot({
    path: `${screenshotDirectory}practice-loop-desktop.png`,
    animations: 'disabled',
  })

  const demonstrated = page.getByRole('button', { name: /demonstrated · eligible evidence/i })
  await demonstrated.focus()
  await demonstrated.press('Enter')
  await expect(page.locator('.node-explainer')).toContainText(/not a user score/i)
  await page.getByRole('button', { name: 'Close skill state explanation' }).press('Enter')
  await expect(page.locator('.node-explainer')).toHaveCount(0)
})

test('desktop Practice Loop meets the frame budget @perf', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 980 })
  await page.goto('/?debug=motion')
  const overlay = page.locator('.motion-debug')
  await expect(overlay).toContainText(/[1-9]\d* fps/, { timeout: 10000 })

  const frameStats = await page.evaluate(
    () =>
      new Promise<{ medianFps: number; p95FrameMs: number }>((resolve) => {
        const intervals: number[] = []
        const startedAt = performance.now()
        let lastFrameAt = startedAt
        const sample = (now: number) => {
          intervals.push(now - lastFrameAt)
          lastFrameAt = now
          if (now - startedAt < 7000) {
            requestAnimationFrame(sample)
            return
          }
          intervals.sort((a, b) => a - b)
          const median = intervals[Math.floor(intervals.length / 2)]
          const p95 = intervals[Math.ceil(intervals.length * 0.95) - 1]
          resolve({ medianFps: 1000 / median, p95FrameMs: p95 })
        }
        requestAnimationFrame(sample)
      }),
  )
  const renderStats = await overlay.textContent()
  console.info(
    `Practice Loop desktop: median ${frameStats.medianFps.toFixed(1)} fps, ` +
      `p95 ${frameStats.p95FrameMs.toFixed(1)} ms; ${renderStats}`,
  )
  expect(frameStats.medianFps).toBeGreaterThanOrEqual(55)
  expect(frameStats.p95FrameMs).toBeLessThanOrEqual(22)
})

test('desktop scroll interactions avoid long main-thread tasks @perf-interaction', async ({ page }) => {
  await page.addInitScript(() => {
    window.__sadhanaLongTasks = []
    const observer = new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) window.__sadhanaLongTasks.push(entry.duration)
    })
    observer.observe({ type: 'longtask', buffered: true })
  })
  await page.setViewportSize({ width: 1440, height: 980 })
  await page.goto('/?debug=motion')
  await expect(page.locator('.scene-holder.is-ready')).toBeVisible({ timeout: 10000 })
  await page.evaluate(() => { window.__sadhanaLongTasks = [] })
  for (let index = 0; index < 5; index += 1) {
    await page.mouse.wheel(0, 850)
    await page.waitForTimeout(250)
  }
  await page.mouse.wheel(0, -4250)
  await page.waitForTimeout(1000)
  const longTasks = await page.evaluate(() => window.__sadhanaLongTasks)
  console.info(`Practice Loop scroll interaction long tasks >50ms: ${longTasks.length}`)
  expect(longTasks).toEqual([])
})

test('360px landing uses the complete static equivalent without horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 })
  await page.goto('/?debug=motion')
  await expect(page.getByRole('img', { name: /hollow cream claimed-skill nodes/i })).toBeVisible()
  await expect(page.locator('.practice-canvas')).toHaveCount(0)
  await expect(page.getByRole('navigation', { name: 'Practice Loop stages' })).toBeVisible()
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360)
  await mkdir(screenshotDirectory, { recursive: true })
  await page.screenshot({
    path: `${screenshotDirectory}practice-loop-mobile.png`,
    animations: 'disabled',
    fullPage: true,
  })
})

test('reduced motion and explicit no-WebGL mode preserve the static experience', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/?debug=motion')
  await expect(page.getByRole('img', { name: /hollow cream claimed-skill nodes/i })).toBeVisible()
  await expect(page.locator('.practice-canvas')).toHaveCount(0)

  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await page.addInitScript(() => {
    const getContext = HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext = new Proxy(getContext, {
      apply(target, thisArg, argumentsList) {
        if (argumentsList[0] === 'webgl2' || argumentsList[0] === 'webgl') return null
        return Reflect.apply(target, thisArg, argumentsList)
      },
    })
  })
  await page.goto('/?debug=motion')
  await expect(page.getByRole('img', { name: /hollow cream claimed-skill nodes/i })).toBeVisible()
  await expect(page.locator('.practice-canvas')).toHaveCount(0)
  await expect(page.getByText('static fallback')).toBeVisible()
})

test.describe('coarse pointer fallback', () => {
  test.use({
    hasTouch: true,
    isMobile: true,
    viewport: { width: 390, height: 844 },
  })

  test('keeps the Practice Loop accessible without initializing WebGL', async ({ page }) => {
    await page.goto('/?debug=motion')
    await expect(page.getByRole('img', { name: /hollow cream claimed-skill nodes/i })).toBeVisible()
    await expect(page.locator('.practice-canvas')).toHaveCount(0)
    await expect(page.getByRole('navigation', { name: 'Practice Loop stages' })).toBeVisible()
  })

  test('static mobile fallback meets its frame budget @perf-mobile', async ({ page }) => {
    await page.goto('/?debug=motion')
    await expect(page.getByText('static fallback')).toBeVisible()
    const frameStats = await page.evaluate(
      () =>
        new Promise<{ medianFps: number; p95FrameMs: number }>((resolve) => {
          const intervals: number[] = []
          const startedAt = performance.now()
          let lastFrameAt = startedAt
          const sample = (now: number) => {
            intervals.push(now - lastFrameAt)
            lastFrameAt = now
            if (now - startedAt < 5000) {
              requestAnimationFrame(sample)
              return
            }
            intervals.sort((a, b) => a - b)
            const median = intervals[Math.floor(intervals.length / 2)]
            const p95 = intervals[Math.ceil(intervals.length * 0.95) - 1]
            resolve({ medianFps: 1000 / median, p95FrameMs: p95 })
          }
          requestAnimationFrame(sample)
        }),
    )
    console.info(
      `Practice Loop mobile static fallback: median ${frameStats.medianFps.toFixed(1)} fps, ` +
        `p95 ${frameStats.p95FrameMs.toFixed(1)} ms; no WebGL draw calls or triangles`,
    )
    expect(frameStats.medianFps).toBeGreaterThanOrEqual(30)
    expect(frameStats.p95FrameMs).toBeLessThanOrEqual(40)
  })
})
