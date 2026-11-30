import { act, fireEvent, render, screen, within } from '@/test/render'
import { describe, expect, it, vi } from 'vitest'
import { createAiOsPackage, readRepoFile, repoFileExists, sitePublicFileExists } from '@/test/repo'
import { Closing, Footer, Install, Method, OneRepo, Plansmith, RunsItself, WhatYouGet } from '../sections'
import stats from '../stats.json'

const REPO = 'https://github.com/eddremonts86/ai-os'
const BOOTSTRAP = `npx ${createAiOsPackage.name}`

describe('OneRepo', () => {
  it('names the six CLIs, the six repo folders and the runtime pieces', () => {
    render(<OneRepo />)
    for (const name of ['Claude Code', 'Codex', 'Gemini', 'Antigravity', 'MiniMax', 'Hermes']) {
      expect(screen.getByText(name)).toBeTruthy()
    }
    for (const dir of ['context/', 'rules/', 'workflows/', 'verifiers/', 'ai-config/', 'dev-env/']) {
      expect(screen.getByText(dir)).toBeTruthy()
    }
    expect(screen.getByText(`${stats.mcp_enabled} MCP servers`)).toBeTruthy()
    expect(screen.getByText('FalkorDB')).toBeTruthy()
  })

  it('is the section the page calls "how" and has an h2 heading', () => {
    const { container } = render(<OneRepo />)
    expect(container.querySelector('section#how')).toBeTruthy()
    expect(screen.getByRole('heading', { level: 2 }).textContent).toMatch(/One repo/)
  })

  it('draws one beam per link: CLIs to AI-OS, AI-OS to repo, repo to runtime', () => {
    const { container } = render(<OneRepo />)
    expect(container.querySelectorAll('svg.pointer-events-none')).toHaveLength(3)
  })

  it('hides the decorative beam ports from assistive technology', () => {
    const { container } = render(<OneRepo />)
    const ports = container.querySelectorAll('.rounded-full.border-primary')
    expect(ports).toHaveLength(6)
    ports.forEach((port) => expect(port.getAttribute('aria-hidden')).toBe('true'))
  })

  it('marks only the AI-OS node as the accent', () => {
    render(<OneRepo />)
    // the lead also names AI-OS, in a span: the node is the div
    const nodeOf = (name: string) => screen.getByText(name, { selector: 'div' }).parentElement!
    expect(nodeOf('AI-OS').className).toContain('border-primary')
    expect(nodeOf('Claude Code').className).not.toContain('border-primary')
    expect(nodeOf('Claude Code').className).toContain('border-border')
  })

  it('anchors each beam on the panel edge it leaves from or arrives at', () => {
    const { container } = render(<OneRepo />)
    const sides = [...container.querySelectorAll('.rounded-full.border-primary')].map((port) =>
      port.className.includes('-top-[5px]') ? 'top' : port.className.includes('-bottom-[5px]') ? 'bottom' : 'none',
    )
    // CLIs out, AI-OS in/out, repo in/out, runtime in
    expect(sides).toEqual(['bottom', 'top', 'bottom', 'top', 'bottom', 'top'])
  })

  it('sends three packets along each beam, the second one travelling the other way', () => {
    const { container } = render(<OneRepo />)
    const beams = [...container.querySelectorAll('svg.pointer-events-none')]
    expect(beams).toHaveLength(3)
    for (const beam of beams) {
      const packets = [...beam.querySelectorAll('path[stroke-dasharray]')]
      expect(packets.map((path) => path.getAttribute('stroke'))).toEqual(['#b3ee55', '#3bdfef', '#f4f5f9'])
      expect(packets.map((path) => path.getAttribute('stroke-dashoffset'))).toEqual(['0.1', '-1', '0.1'])
    }
  })

  it('keeps "AI-OS" on one line in the lead', () => {
    const { container } = render(<OneRepo />)
    expect(container.querySelector('section h2 + p span.whitespace-nowrap')!.textContent).toBe('AI-OS')
  })

  it('says Hermes reads skills in place while the other CLIs get symlinks', () => {
    render(<OneRepo />)
    expect(screen.getByText(/Hermes reads the skills in place.*symlinks \(junctions on Windows without admin\), never copies/)).toBeTruthy()
  })
})

describe('WhatYouGet', () => {
  it('renders the four cards as h3 headings', () => {
    render(<WhatYouGet />)
    expect(screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual([
      'The same assistant in every CLI',
      'A memory that survives sessions',
      'MCP and dotfiles as code',
      'Your context stays yours',
    ])
  })

  it('takes its numbers from the published stats', () => {
    render(<WhatYouGet />)
    expect(screen.getByText(`One set of ${stats.skills_linked} skills, ${stats.agents} agents, rules and slash commands reaches all six CLIs, so they behave alike.`)).toBeTruthy()
    expect(screen.getByText(new RegExp(`^${stats.mcp_enabled} MCP servers as declarative YAML`))).toBeTruthy()
  })

  it('captions each card with a decorative trace', () => {
    const { container } = render(<WhatYouGet />)
    const traces = [...container.querySelectorAll('div[aria-hidden="true"].font-mono')]
    expect(traces.map((el) => el.textContent)).toEqual([
      'ai-config/skills',
      'graphiti · grepai',
      'ai-config/mcp/*.yaml',
      'context/personal/ · git-ignored',
    ])
  })

  it('fills the two wide cards from lg with decorative extras: the six CLIs and the context tree', () => {
    const { container } = render(<WhatYouGet />)
    const badges = container.querySelector('div.lg\\:flex[aria-hidden="true"]')!
    expect([...badges.children].map((b) => b.textContent)).toEqual(['Claude Code', 'Codex', 'Gemini', 'Antigravity', 'MiniMax', 'Hermes'])
    const tree = container.querySelector('pre[aria-hidden="true"]')!
    expect(tree.className).toContain('hidden')
    expect(tree.textContent).toBe('context/\n├─ global/     in the repo\n└─ personal/   git-ignored')
  })

  it('has no lead paragraph under a title that has none', () => {
    const { container } = render(<WhatYouGet />)
    expect(container.querySelector('section h2 + p')).toBeNull()
  })

  it('is the section the header nav calls "what" and carries the local-memory, no-API-key claim once', () => {
    const { container } = render(<WhatYouGet />)
    expect(container.querySelector('section#what')).toBeTruthy()
    expect(container.textContent!.match(/no API key/g)).toHaveLength(1)
  })

  it('links every card to a path inside the repo, twice (small screens and hover)', () => {
    const { container } = render(<WhatYouGet />)
    const hrefs = [...container.querySelectorAll('a')].map((a) => a.getAttribute('href')!)
    expect(hrefs).toHaveLength(8)
    hrefs.forEach((href) => expect(href.startsWith(`${REPO}/`)).toBe(true))
  })

  it('links only to repo paths that exist', () => {
    const { container } = render(<WhatYouGet />)
    const paths = new Set([...container.querySelectorAll('a')].map((a) => a.getAttribute('href')!.replace(/^.*\/(blob|tree)\/main\//, '')))
    expect(paths.size).toBe(4)
    paths.forEach((p) => expect(repoFileExists(p), p).toBe(true))
  })
})

describe('Section layout', () => {
  it('is full-bleed with the content in a max-w-7xl container, and only the content wrapper reveals', () => {
    const { container } = render(<Method />)
    const section = container.querySelector('section')!
    expect(section.className).not.toMatch(/max-w|mx-auto|px-/)
    const inner = section.firstElementChild!
    expect(inner.className).toContain('max-w-7xl')
    expect(container.querySelectorAll('.reveal')).toHaveLength(1)
    expect(container.querySelector('.reveal')!.parentElement).toBe(inner)
    expect(container.querySelector('h2')!.closest('.reveal')).toBeNull()
  })

  it('gives Closing and Footer the same full-bleed container, without the reveal', () => {
    const closing = render(<Closing />).container
    expect(closing.querySelector('section')!.firstElementChild!.className).toContain('max-w-7xl')
    const footer = render(<Footer />).container
    expect(footer.querySelector('footer')!.firstElementChild!.className).toContain('max-w-7xl')
    expect(document.querySelector('.reveal')).toBeNull()
  })
})

describe('Section lead', () => {
  it('is rendered under the title when given', () => {
    const { container } = render(<Method />)
    expect(container.querySelector('section h2 + p')!.textContent).toBe('Spec quality first, verifier passes second, runtime evidence third.')
  })
})

describe('Method', () => {
  it('is a numbered list of the four loop steps in order', () => {
    const { container } = render(<Method />)
    const items = [...container.querySelectorAll('ol > li')]
    expect(items.map((li) => li.querySelector('div')!.textContent)).toEqual(['1. Spec', '2. Plan', '3. Execute', '4. Verify'])
    items.forEach((li) => expect(li.querySelector('h3')!.textContent).not.toBe(''))
  })
})

describe('Plansmith', () => {
  it('shows the screenshot with alt text, intrinsic size and lazy loading', () => {
    render(<Plansmith />)
    const img = screen.getByRole('img')
    expect(img.getAttribute('src')).toBe('/img/plansmith-og.png')
    expect(img.getAttribute('alt')).toMatch(/Plansmith/)
    expect(img.getAttribute('width')).toBe('1200')
    expect(img.getAttribute('height')).toBe('630')
    expect(img.getAttribute('loading')).toBe('lazy')
  })

  it('serves a screenshot that exists in public/', () => {
    expect(sitePublicFileExists('img', 'plansmith-og.png')).toBe(true)
  })

  it('makes no claim it cannot back: three apps before the split, no "2 deployed", no unverifiable pace', () => {
    const { container } = render(<Plansmith />)
    expect(container.textContent).toMatch(/three apps under apps\//)
    expect(container.textContent).not.toMatch(/2 deployed|30-minute|verified green/)
  })

  it('tells the before, split and now timeline in order', () => {
    const { container } = render(<Plansmith />)
    const labels = [...container.querySelectorAll('.font-mono.text-muted-foreground')].map((el) => el.textContent)
    expect(labels).toEqual(['before', 'split', 'now'])
  })

  it('opens Plansmith in a new tab without leaking the opener', () => {
    const { container } = render(<Plansmith />)
    const link = container.querySelector('a[href="https://plans.eduardoinerarte.dk"]')!
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')).toContain('noopener')
  })
})

describe('RunsItself', () => {
  const COMMANDS = ['ai-os health', 'ai-os backup', 'ai-os secrets', 'setup/hooks/pre-push', 'ai-os update', 'ai-os skills']

  it('lists the six self-maintenance duties, each with its command', () => {
    const { container } = render(<RunsItself />)
    expect([...container.querySelectorAll('code')].map((c) => c.textContent)).toEqual(COMMANDS)
    expect(screen.getAllByRole('heading', { level: 3 })).toHaveLength(6)
  })

  it.each(COMMANDS.filter((c) => c.startsWith('ai-os ')))('"%s" is a real subcommand of the ai-os launcher', (command) => {
    const sub = command.split(' ')[1]
    expect(readRepoFile('ai-os')).toMatch(new RegExp(`^\\s+${sub}\\)`, 'm'))
  })

  it('says only what is true: macOS scheduling, restore-checked backups with encrypted off-site copies', () => {
    const { container } = render(<RunsItself />)
    const text = container.textContent!
    expect(text).toMatch(/Scheduling needs macOS or Windows/)
    expect(text).toMatch(/Restore-checked backups/)
    expect(text).toMatch(/Off-site copies .* are AES-256 encrypted/)
    expect(text).not.toMatch(/Encrypted backups|12K/)
  })

  it('names a pre-push hook that exists', () => {
    expect(repoFileExists('setup', 'hooks', 'pre-push')).toBe(true)
  })
})

describe('Install', () => {
  const tabs = () => screen.getAllByRole('tab')

  it('offers macOS, Windows and Linux tabs, with macOS selected first', () => {
    render(<Install />)
    expect(tabs().map((t) => t.textContent)).toEqual(['macOS', 'Windows', 'Linux'])
    expect(tabs()[0].getAttribute('aria-selected')).toBe('true')
    expect(tabs()[1].getAttribute('aria-selected')).toBe('false')
  })

  it('shows the macOS commands and not the Windows ones by default', () => {
    render(<Install />)
    expect(screen.getByText('bash setup/verify.sh')).toBeTruthy()
    expect(screen.queryByText(/powershell -ExecutionPolicy/)).toBeNull()
  })

  it('switches to the Windows commands when the Windows tab is chosen', () => {
    render(<Install />)
    fireEvent.click(tabs()[1])
    expect(tabs()[1].getAttribute('aria-selected')).toBe('true')
    expect(screen.getByText(/powershell -ExecutionPolicy Bypass/)).toBeTruthy()
    expect(screen.queryByText('bash setup/verify.sh')).toBeNull()
  })

  it.each([0, 1, 2])('tab %i bootstraps with the published package name', (index) => {
    render(<Install />)
    fireEvent.click(tabs()[index])
    expect(screen.getByText(BOOTSTRAP)).toBeTruthy()
  })

  it('styles comments as muted, the bootstrap line as primary and other lines plainly', () => {
    const { container } = render(<Install />)
    const line = (text: string) => screen.getByText(text, { selector: 'pre div' }) as HTMLElement
    expect(line('# bootstrap: clones and runs the Mac installer').className).toContain('text-muted-foreground')
    expect(line(BOOTSTRAP).className).toContain('text-primary')
    expect(line('cd ai-os').className).toBe('')
    expect(container.querySelectorAll('pre div')).toHaveLength(7)
  })

  it('verifies with scripts that exist', () => {
    expect(repoFileExists('setup', 'verify.sh')).toBe(true)
    expect(repoFileExists('setup', 'verify-windows.ps1')).toBe(true)
  })

  it('shows the Linux tab with its real limits and no Debian claim', () => {
    render(<Install />)
    fireEvent.click(tabs()[2])
    expect(screen.getByText(/needs Homebrew on Linux; no scheduled jobs or backups yet/)).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/Debian|Ubuntu/)
  })

  it('tells the visitor they choose every package, and that nothing installs before the summary is confirmed', () => {
    const { container } = render(<Install />)
    expect(screen.getByRole('heading', { level: 2 }).textContent).toBe('One command. You choose the rest.')
    expect(container.querySelector('section h2 + p')!.textContent).toMatch(/installs nothing until you confirm the summary/)
  })

  it('no longer carries the manifest counts, which moved under the hero', () => {
    const { container } = render(<Install />)
    expect(container.querySelector('ul')).toBeNull()
  })

  it('is the target of the hero "See what it installs" anchor', () => {
    const { container } = render(<Install />)
    expect(container.querySelector('section#install')).toBeTruthy()
  })
})

describe('Closing and Footer', () => {
  it('invites the visitor to the repository with a link that goes there', () => {
    const { container } = render(<Closing />)
    expect(screen.getByRole('heading', { level: 2 }).textContent).toBe('Reboot your workflow.')
    expect(container.querySelector('a')!.getAttribute('href')).toBe(REPO)
  })

  it('asks once more with the command, which copies', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } })
    const { container } = render(<Closing />)
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: new RegExp(BOOTSTRAP) })) })
    expect(writeText).toHaveBeenCalledExactlyOnceWith(BOOTSTRAP)
    expect(container.querySelector(`a[href="${REPO}"]`)!.textContent).toContain('View on GitHub')
  })

  it('states the MIT licence, which the repository actually carries', () => {
    render(<Footer />)
    expect(within(screen.getByRole('contentinfo')).getByText(/MIT licence/)).toBeTruthy()
    expect(readRepoFile('LICENSE')).toMatch(/^MIT License/)
  })
})
