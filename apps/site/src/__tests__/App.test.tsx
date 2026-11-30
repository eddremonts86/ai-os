import { act, fireEvent, render, screen, waitFor, within } from '@/test/render'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { showAllInView } from '@/test/browser-mocks'
import { createAiOsPackage } from '@/test/repo'
import { CLIS } from '@/lib/site'
import App from '../App'
import stats from '../stats.json'

const COMMAND = `npx ${createAiOsPackage.name}`
const REPO = 'https://github.com/eddremonts86/ai-os'

afterEach(() => {
  vi.restoreAllMocks()
  vi.useRealTimers()
})

describe('App page structure', () => {
  it('renders without React warnings or errors', () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {})
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    render(<App />)
    expect(error).not.toHaveBeenCalled()
    expect(warn).not.toHaveBeenCalled()
  })

  it('has one h1, one header, one main and one footer', () => {
    render(<App />)
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1)
    expect(screen.getAllByRole('banner')).toHaveLength(1)
    expect(screen.getAllByRole('main')).toHaveLength(1)
    expect(screen.getAllByRole('contentinfo')).toHaveLength(1)
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Your AI setup, booted like an operating system.')
  })

  it('gives every section heading a level of 2 and keeps h3s inside sections', () => {
    const { container } = render(<App />)
    expect(container.querySelectorAll('main section h2').length).toBeGreaterThanOrEqual(7)
    container.querySelectorAll('h3').forEach((h3) => expect(h3.closest('section')).toBeTruthy())
  })

  it('tells the story in order: hero, what, how, upkeep, method, proof, install, closing', () => {
    const { container } = render(<App />)
    expect([...container.querySelectorAll('main > section')].map((s) => s.id)).toEqual(['top', 'what', 'how', 'upkeep', 'method', 'proof', 'install', ''])
    expect([...container.querySelectorAll('main section > div > h2, main section > h2')].map((h) => h.textContent)).toEqual([
      'Everything AI in your workflow, in one git repo.',
      'One repo. Every CLI reads the same skills.',
      'It looks after itself.',
      'Every substantial task runs the same loop.',
      "The proof isn't a demo. It's a product that outgrew the framework.",
      'One command. You choose the rest.',
      'Reboot your workflow.',
    ])
  })

  it('points every in-page anchor at an element that exists', () => {
    const { container } = render(<App />)
    const anchors = [...container.querySelectorAll('a[href^="#"]')].map((a) => a.getAttribute('href')!)
    expect(anchors).toEqual(expect.arrayContaining(['#top', '#install', '#main', '#what', '#how', '#proof']))
    anchors.forEach((href) => expect(container.querySelector(href), href).toBeTruthy())
  })

  it('gives every image alt text and a size', () => {
    const { container } = render(<App />)
    container.querySelectorAll('img').forEach((img) => {
      expect(img.getAttribute('alt')).toBeTruthy()
      expect(img.getAttribute('width')).toBeTruthy()
      expect(img.getAttribute('height')).toBeTruthy()
    })
  })

  it('opens every new-tab link with rel="noopener"', () => {
    const { container } = render(<App />)
    container.querySelectorAll('a[target="_blank"]').forEach((a) => expect(a.getAttribute('rel')).toContain('noopener'))
  })

  it('links the GitHub button in the header to the repository', () => {
    render(<App />)
    const header = screen.getByRole('banner')
    expect(header.querySelector(`a[href="${REPO}"]`)!.textContent).toBe('GitHub')
  })
})

describe('App header', () => {
  it('keeps the install section one tap away with an Install link', () => {
    render(<App />)
    // The shadcn Button renders an anchor with role="button", so find it by its target
    const install = screen.getByRole('banner').querySelector('a[href="#install"]')!
    expect(install.textContent).toBe('Install')
  })

  it('is sticky, so the link is there on every screen', () => {
    render(<App />)
    expect(screen.getByRole('banner').className).toMatch(/\bsticky\b.*\btop-0\b/)
  })

  it('links the section names from the nav', () => {
    render(<App />)
    const nav = within(screen.getByRole('banner')).getByRole('navigation', { name: 'Sections' })
    expect([...nav.querySelectorAll('a')].map((a) => [a.textContent, a.getAttribute('href')])).toEqual([
      ['What you get', '#what'],
      ['How it works', '#how'],
      ['Proof', '#proof'],
    ])
  })

  it('sizes the hero text by rem, not ch, so the font swap cannot resize its boxes', () => {
    const { container } = render(<App />)
    const hero = container.querySelector('#top')!
    expect(hero.querySelector('h1')!.className).toContain('max-w-2xl')
    expect(hero.querySelector('h1 + p')!.className).toContain('max-w-xl')
    expect(hero.innerHTML).not.toMatch(/max-w-\[\d+ch\]/)
  })

  it('offers a skip link as the first thing, and it targets the focusable main', () => {
    const { container } = render(<App />)
    const skip = container.querySelector('a')!
    expect(skip.textContent).toBe('Skip to content')
    expect(skip.getAttribute('href')).toBe('#main')
    const main = screen.getByRole('main')
    expect(main.id).toBe('main')
    expect(main.getAttribute('tabindex')).toBe('-1')
  })
})

describe('App hero', () => {
  it('quotes the published skill and MCP counts', () => {
    render(<App />)
    expect(screen.getByText(new RegExp(`${stats.skills_linked} skills and ${stats.mcp_enabled} MCP servers across six AI CLIs`))).toBeTruthy()
  })

  it('answers the trust objection beside the command', () => {
    render(<App />)
    expect(screen.getByText(/You choose every package before anything installs\./)).toBeTruthy()
  })

  it('describes the install demo with the published skills count and all six CLIs', async () => {
    const { container } = render(<App />)
    const demo = container.querySelector('#top figure')!
    expect(demo.getAttribute('role')).toBe('img')
    expect(demo.getAttribute('aria-label')).toContain(`${stats.skills_linked} skills`)
    expect(CLIS).toHaveLength(6)
    CLIS.forEach((name) => expect(demo.getAttribute('aria-label')).toContain(name))
    // The demo is lazy-loaded: its card arrives after the first render
    await waitFor(() => expect(demo.textContent).toContain(`${stats.skills_linked}skills`))
  })

  it('shows the bootstrap command that matches the published package', () => {
    const { container } = render(<App />)
    expect(within(container.querySelector<HTMLElement>('#top')!).getByRole('button', { name: new RegExp(COMMAND) })).toBeTruthy()
  })

  it('shows three chips on one row: licence, platforms and the preview flag', () => {
    const { container } = render(<App />)
    const chips = container.querySelector('#top h1 ~ div:last-of-type')!
    expect([...chips.children].map((c) => c.textContent)).toEqual(['MIT licence', 'macOS · Windows · Linux', '--dry-run to preview'])
  })
})

describe('App facts', () => {
  const KEYS = ['skills_linked', 'agents', 'mcp_enabled', 'brew_total', 'pip_packages'] as const

  it('is the last thing in the hero and lists the five published counts, from stats.json', () => {
    const { container } = render(<App />)
    const facts = container.querySelector('#top ul#facts')!
    expect(facts.getAttribute('aria-label')).toBe('AI-OS in numbers')
    expect(facts.parentElement!.lastElementChild).toBe(facts)
    expect(facts.parentElement!.closest('#top')).toBeTruthy()
    // sub-labels stay one line: the Agents one names the four CLIs the agents are rendered for
    expect([...facts.querySelectorAll('li')][1].textContent).toContain('rendered for four CLIs')
    const shown = [...facts.querySelectorAll('li')].map((li) => li.querySelector('.sr-only')!.textContent)
    expect(shown).toEqual(KEYS.map((k) => stats[k].toLocaleString('en-US')))
  })

  it('counts up from zero when scrolled into view', () => {
    const { container } = render(<App />)
    act(() => showAllInView())
    const visible = [...container.querySelectorAll('#facts li [aria-hidden="true"]')]
    expect(visible.map((el) => el.textContent)).toEqual(visible.map(() => '0'))
  })

  it('no longer shows the counts that read as bugs or cannot be verified here', () => {
    const { container } = render(<App />)
    expect(container.querySelector('#facts')!.textContent).not.toMatch(/Global Node packages|Global commands/)
  })
})

describe.each([
  ['hero', '#top'],
  ['closing', 'main > section:last-of-type'],
])('Copy command button in the %s', (_where, scope) => {
  let writeText: ReturnType<typeof vi.fn>

  beforeEach(() => {
    writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } })
  })

  const button = (container: HTMLElement) => within(container.querySelector<HTMLElement>(scope)!).getByRole('button', { name: new RegExp(COMMAND) })
  const live = (container: HTMLElement) => button(container).querySelector('[aria-live="polite"]')!

  it('copies the command, announces it, then goes back to idle', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    const { container } = render(<App />)
    await act(async () => { fireEvent.click(button(container)) })
    expect(writeText).toHaveBeenCalledExactlyOnceWith(COMMAND)
    expect(live(container).textContent).toBe('Copied')

    await act(async () => { vi.advanceTimersByTime(1999) })
    expect(live(container).textContent).toBe('Copied')
    await act(async () => { vi.advanceTimersByTime(1) })
    expect(live(container).textContent).toBe('')
  })

  it('selects the command and says how to copy it by hand when the clipboard is refused', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    writeText.mockRejectedValue(new Error('insecure context'))
    const { container } = render(<App />)
    await act(async () => { fireEvent.click(button(container)) })
    expect(live(container).textContent).toBe('Press Ctrl+C or ⌘C to copy')
    expect(window.getSelection()!.toString()).toBe(COMMAND)
    expect(button(container).textContent).toContain(COMMAND)

    await act(async () => { vi.advanceTimersByTime(3999) })
    expect(live(container).textContent).toBe('Press Ctrl+C or ⌘C to copy')
    await act(async () => { vi.advanceTimersByTime(1) })
    expect(live(container).textContent).toBe('')
  })

  it('says the same when there is no clipboard API at all', async () => {
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined })
    const { container } = render(<App />)
    await act(async () => { fireEvent.click(button(container)) })
    expect(live(container).textContent).toBe('Press Ctrl+C or ⌘C to copy')
  })

  it('does not announce anything before it is used', () => {
    const { container } = render(<App />)
    expect(live(container).textContent).toBe('')
  })
})
