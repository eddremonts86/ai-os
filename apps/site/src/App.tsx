/**
 * AI-OS landing: header and hero, built from proven pieces (aios-ui-design step 4/5):
 * shadcn Button + Badge, Magic UI GridPattern + NumberTicker, and a Stageshow install demo (src/stageshow, MIT kit).
 * Brand tokens from context/global/06_brand.md (index.css).
 */
import { lazy, Suspense } from 'react'
import { CopyCommand } from '@/components/copy-command'
import { ErrorBoundary } from '@/components/error-boundary'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { GridPattern } from '@/components/ui/grid-pattern'
import { NumberTicker } from '@/components/ui/number-ticker'
import { CLIS, REPO } from '@/lib/site'
import stats from './stats.json'
import { Closing, Footer, Install, Method, OneRepo, Plansmith, RunsItself, WhatYouGet } from './sections'

// Loaded after first paint: the kit would push first-load JS+CSS past the e2e gzip budget
const InstallDemo = lazy(() => import('./stageshow/InstallDemo'))

// The same box as the demo's 600x380 design size, so nothing below moves when it arrives (or if it never does)
const DemoBox = () => <div className="mx-auto aspect-[600/380] w-full max-w-[600px] bg-background" />

const NAV = [
  ['What you get', '#what'],
  ['How it works', '#how'],
  ['Proof', '#proof'],
]

const FACTS = [
  { n: stats.skills_linked, l: 'AI skills', s: 'one copy, linked into six CLIs' },
  { n: stats.agents, l: 'Agents', s: 'rendered for four CLIs' },
  { n: stats.mcp_enabled, l: 'MCP servers', s: 'generated from YAML at install' },
  { n: stats.brew_total, l: 'Homebrew packages', s: 'CLI tools, runtimes and apps' },
  { n: stats.pip_packages, l: 'Python packages', s: 'isolated uv venv' },
]

export default function App() {
  return (
    <div className="min-h-dvh bg-background text-foreground">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground">
        Skip to content
      </a>
      <header className="site-header sticky top-0 z-40 border-b border-border bg-background">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-5 md:px-8">
          <a href="#top" className="inline-flex min-h-11 items-center gap-1.5 font-semibold tracking-tight">
            <span className="text-primary" aria-hidden="true">◆</span> AI-OS
          </a>
          <nav aria-label="Sections" className="hidden items-center gap-6 md:flex">
            {NAV.map(([label, href]) => (
              <a key={href} href={href} className="inline-flex min-h-11 items-center text-sm font-medium text-muted-foreground transition-colors duration-150 hover:text-foreground">
                {label}
              </a>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" className="h-9" nativeButton={false} render={<a href={REPO} />}>
              GitHub
            </Button>
            <Button size="sm" className="h-9" nativeButton={false} render={<a href="#install" />}>
              Install
            </Button>
          </div>
        </div>
      </header>

      <main id="main" tabIndex={-1} className="outline-none">
        <section id="top" className="relative isolate overflow-hidden">
          <GridPattern width={44} height={44} className="hero-grid" />
          <div className="hero-glow" aria-hidden="true" />
          <div className="mx-auto flex max-w-7xl flex-col px-5 py-14 md:px-8 md:py-20 xl:py-24">
            <div className="grid flex-1 items-center gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] lg:gap-14 [&>*]:min-w-0">
              <div>
                <h1 className="max-w-[18ch] text-balance text-display font-semibold lg:max-w-none lg:text-5xl xl:text-6xl">
                  Your AI setup, booted like an <span className="text-primary">operating system</span>.
                </h1>
                <p className="mt-6 max-w-[46ch] text-lg leading-relaxed text-muted-foreground md:text-xl">
                  One command restores your context, {stats.skills_linked} skills and {stats.mcp_enabled} MCP servers across six AI CLIs. You choose every package before anything installs.
                </p>
                <div className="mt-9 flex flex-wrap items-center gap-x-6 gap-y-2">
                  <CopyCommand />
                  <a href="#install" className="inline-flex min-h-11 items-center text-sm font-medium text-muted-foreground underline-offset-4 transition-colors duration-150 hover:text-foreground hover:underline">
                    See what it installs
                  </a>
                </div>
                <div className="mt-8 flex flex-wrap gap-2">
                  <Badge variant="outline">MIT licence</Badge>
                  <Badge variant="outline">macOS · Windows · Linux</Badge>
                  <Badge variant="outline" className="font-mono">--dry-run to preview</Badge>
                </div>
              </div>

              {/* data-ss-fill: the stage grows to the column instead of stopping at its 600px design size */}
              <figure
                data-ss-fill
                role="img"
                className="m-0 overflow-hidden rounded-xl border border-border bg-card shadow-stage"
                aria-label={`Installing AI-OS: ${stats.skills_linked} skills linked into ${CLIS.join(', ')}, then Ready.`}
              >
                <ErrorBoundary fallback={<DemoBox />}>
                  <Suspense fallback={<DemoBox />}>
                    <InstallDemo />
                  </Suspense>
                </ErrorBoundary>
              </figure>
            </div>

            <ul id="facts" aria-label="AI-OS in numbers" className="mt-14 grid grid-cols-2 gap-x-8 gap-y-8 border-t border-border pt-8 sm:grid-cols-3 lg:grid-cols-5">
              {FACTS.map((f) => (
                <li key={f.l}>
                  <div className="text-3xl font-semibold tracking-tight md:text-4xl">
                    <NumberTicker value={f.n} className="text-foreground" />
                  </div>
                  <div className="mt-2 text-sm">{f.l}</div>
                  <div className="text-xs text-muted-foreground">{f.s}</div>
                </li>
              ))}
            </ul>
          </div>
        </section>
        <WhatYouGet />
        <OneRepo />
        <RunsItself />
        <Method />
        <Plansmith />
        <Install />
        <Closing />
      </main>
      <Footer />
    </div>
  )
}
