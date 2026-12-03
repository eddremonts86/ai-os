import { render, screen, waitFor } from '@/test/render'
import { expect, it, vi } from 'vitest'
import App from '../App'

// A lazy chunk that fails to load (offline, stale cache after a deploy) must not blank the page (audit A20)
vi.mock('../stageshow/InstallDemo', () => {
  throw new Error('chunk failed to load')
})

it('keeps the page standing and holds the demo box when the lazy demo cannot load', async () => {
  const caught = vi.spyOn(console, 'error').mockImplementation(() => {})
  const { container } = render(<App />)
  await waitFor(() => expect(caught).toHaveBeenCalled()) // React reports the error the boundary caught
  expect(screen.getByRole('heading', { level: 1 }).textContent).toContain('operating system')
  expect(container.querySelector('#top figure .ss-stage')).toBeNull()
  expect(container.querySelector('#top figure [class*="aspect-"]')).toBeTruthy()
  expect(container.querySelector('#facts')).toBeTruthy()
})
