/**
 * AI-OS landing: every section after the hero, built from proven pieces only:
 * shadcn (Card, Tabs, Badge, Button, Separator) and Magic UI (AnimatedBeam, BentoGrid).
 * Every number comes from stats.json (ai-os stats --write).
 */
import {
  Activity,
  ArrowUpRight,
  Database,
  FileCode2,
  GitBranch,
  HardDriveDownload,
  KeyRound,
  Layers,
  Lock,
  RefreshCcw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { useRef } from 'react'
import { AnimatedBeam } from '@/components/ui/animated-beam'
import { Badge } from '@/components/ui/badge'
import { BentoCard, BentoGrid } from '@/components/ui/bento-grid'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { CopyCommand, CopyIconButton } from '@/components/copy-command'
import { CLIS, COMMAND, REPO } from '@/lib/site'
import stats from './stats.json'

function Section({ id, title, lead, children }: { id?: string; title: string; lead?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section id={id} className="border-t border-border">
      <div className="mx-auto max-w-7xl px-5 py-20 md:px-8 md:py-28">
        <h2 className="max-w-[24ch] text-balance text-3xl font-semibold tracking-tight md:text-5xl">{title}</h2>
        {lead && <p className="mt-5 max-w-[60ch] text-lg leading-relaxed text-muted-foreground">{lead}</p>}
        <div className="reveal mt-12">{children}</div>
      </div>
    </section>
  )
}

/* ---------- one repo, every CLI (Magic UI AnimatedBeam), with the old system map's detail ---------- */

const REPO_DIRS = ['context/', 'rules/', 'workflows/', 'verifiers/', 'ai-config/', 'dev-env/']
const RUNTIME = [`${stats.mcp_enabled} MCP servers`, 'FalkorDB', 'Ollama', 'Code indexers']

function Node({ title, accent = false }: { title: string; accent?: boolean }) {
  return (
    <div className={`flex min-h-12 flex-col justify-center rounded-lg border px-3 py-2 text-center ${accent ? 'border-primary bg-primary/10' : 'border-border bg-card'}`}>
      <div className={`text-sm font-semibold ${accent ? 'text-primary' : ''}`}>{title}</div>
    </div>
  )
}

/** A dot on a panel edge: beams start and end here, so they never cross a panel's content. */
function Port({ ref, side }: { ref: React.Ref<HTMLDivElement>; side: 'top' | 'bottom' }) {
  return (
    <div
      ref={ref}
      aria-hidden="true"
      className={`absolute left-1/2 z-20 size-2.5 -translate-x-1/2 rounded-full border-2 border-primary bg-background ${side === 'top' ? '-top-[5px]' : '-bottom-[5px]'}`}
    />
  )
}

function Group({ label, note, children, className = '' }: { label: string; note: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={`relative rounded-xl border border-border bg-background p-4 ${className}`}>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 font-mono text-[11px]">
        <span className="text-foreground">{label}</span>
        <span className="text-muted-foreground">{note}</span>
      </div>
      {children}
    </div>
  )
}

/** Three requests per link, so it reads as two-way traffic: acid down, cyan up, ink down. */
const traffic = (offset: number) => [
  { color: '#b3ee55', delay: offset, duration: 2.2 },
  { color: '#3bdfef', reverse: true, delay: offset + 1.1, duration: 2.6 },
  { color: '#f4f5f9', delay: offset + 2, duration: 3 },
]

export function OneRepo() {
  const container = useRef<HTMLDivElement>(null)
  const cliOut = useRef<HTMLDivElement>(null)
  const osIn = useRef<HTMLDivElement>(null)
  const osOut = useRef<HTMLDivElement>(null)
  const repoIn = useRef<HTMLDivElement>(null)
  const repoOut = useRef<HTMLDivElement>(null)
  const rtIn = useRef<HTMLDivElement>(null)
  const beam = { containerRef: container, pathOpacity: 0.3 }
  return (
    <Section
      id="how"
      title="One repo. Every CLI reads the same skills."
      lead={<>Every AI CLI reads the same git-versioned repo for skills, rules and context. <span className="whitespace-nowrap">AI-OS</span> links it in and runs the local runtime: MCP servers and memory.</>}
    >
      <div ref={container} className="relative grid gap-12 rounded-xl border border-border bg-card/40 p-4 md:gap-16 md:p-8">
        <Group label="Your AI CLIs" note="same skills everywhere">
          <div className="grid grid-cols-2 gap-2 md:grid-cols-3 lg:grid-cols-6">
            {CLIS.map((title) => <Node key={title} title={title} />)}
          </div>
          <Port ref={cliOut} side="bottom" />
        </Group>

        <div className="relative mx-auto w-full max-w-xs">
          <Port ref={osIn} side="top" />
          <Node title="AI-OS" accent />
          <Port ref={osOut} side="bottom" />
        </div>

        <Group label="ai-os repo" note="the source of truth, git-versioned">
          <Port ref={repoIn} side="top" />
          <div className="grid grid-cols-2 gap-2 md:grid-cols-3 lg:grid-cols-6">
            {REPO_DIRS.map((title) => <Node key={title} title={title} />)}
          </div>
          <Port ref={repoOut} side="bottom" />
        </Group>

        <Group label="Runtime" note="MCP servers + memory">
          <Port ref={rtIn} side="top" />
          <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
            {RUNTIME.map((title) => <Node key={title} title={title} />)}
          </div>
        </Group>

        <AnimatedBeam {...beam} fromRef={cliOut} toRef={osIn} packets={traffic(0)} />
        <AnimatedBeam {...beam} fromRef={osOut} toRef={repoIn} packets={traffic(0.6)} />
        <AnimatedBeam {...beam} fromRef={repoOut} toRef={rtIn} packets={traffic(1.1)} />
      </div>
      <p className="mt-4 text-sm text-muted-foreground">Hermes reads the skills in place (external_dirs); every other CLI gets symlinks (junctions on Windows without admin), never copies.</p>
    </Section>
  )
}

/* ---------- what you get (Magic UI BentoGrid) ---------- */

function Trace({ children }: { children: string }) {
  return (
    <div className="absolute left-20 right-4 top-4 truncate text-right font-mono text-xs text-muted-foreground/70" aria-hidden="true">
      {children}
    </div>
  )
}

export function WhatYouGet() {
  const cards = [
    {
      name: 'The same assistant in every CLI',
      description: `One set of ${stats.skills_linked} skills, ${stats.agents} agents, rules and slash commands reaches all six CLIs, so they behave alike.`,
      Icon: Layers, href: `${REPO}/tree/main/ai-config/skills`, cta: 'Browse the skills', className: 'md:col-span-2',
      background: (
        <>
          <Trace>ai-config/skills</Trace>
          <div className="absolute right-4 top-12 hidden max-w-64 flex-wrap justify-end gap-2 lg:flex" aria-hidden="true">
            {CLIS.map((name) => <Badge key={name} variant="outline">{name}</Badge>)}
          </div>
        </>
      ),
    },
    {
      name: 'A memory that survives sessions',
      description: 'A local knowledge graph remembers decisions, and every project\'s code is indexed for search. It runs on your machine, with no API key.',
      Icon: Database, href: `${REPO}/tree/main/memory`, cta: 'See the memory stack', className: 'md:col-span-1',
      background: <Trace>graphiti · grepai</Trace>,
    },
    {
      name: 'MCP and dotfiles as code',
      description: `${stats.mcp_enabled} MCP servers as declarative YAML, generated at install. zsh, Warp, Brewfile and git config live in the same repo.`,
      Icon: FileCode2, href: `${REPO}/tree/main/ai-config/mcp`, cta: 'See the config', className: 'md:col-span-1',
      background: <Trace>ai-config/mcp/*.yaml</Trace>,
    },
    {
      name: 'Your context stays yours',
      description: 'Your profile and preferences live in a git-ignored folder that is never published. Each folder scope has its own git identity and a guard against pushing confidential work.',
      Icon: Lock, href: `${REPO}/blob/main/context/README.md`, cta: 'How context works', className: 'md:col-span-2',
      background: (
        <>
          <Trace>ai-os scope</Trace>
          <pre className="absolute right-4 top-12 hidden font-mono text-xs leading-relaxed text-muted-foreground lg:block" aria-hidden="true">{`context/
├─ global/     in the repo
└─ personal/   git-ignored`}</pre>
        </>
      ),
    },
  ]
  return (
    <Section id="what" title="Everything AI in your workflow, in one git repo.">
      <BentoGrid className="auto-rows-auto grid-cols-1 md:grid-cols-3 lg:auto-rows-52">
        {cards.map((c) => (
          <BentoCard key={c.name} {...c} />
        ))}
      </BentoGrid>
    </Section>
  )
}

/* ---------- the method (real sequence, so numbered) ---------- */

const STEPS = [
  { k: 'Spec', t: 'Define the objective', d: 'For work over about 2 hours or across repos: one active spec with objective, acceptance criteria, non-goals and risks.' },
  { k: 'Plan', t: 'Break into steps', d: 'Small, checkable steps, dispatched in parallel when independent.' },
  { k: 'Execute', t: 'Step by step', d: 'Verify after each step. Sub-agents self-report; you check the handles.' },
  { k: 'Verify', t: 'Gates per task', d: 'A fresh reviewer, the runtime gate, evidence before "done".' },
]

export function Method() {
  return (
    <Section id="method" title="Every substantial task runs the same loop." lead="Spec quality first, verifier passes second, runtime evidence third.">
      <ol className="grid gap-px overflow-hidden rounded-xl border border-border bg-border md:grid-cols-4">
        {STEPS.map((s, i) => (
          <li key={s.k} className="bg-background p-6">
            <div className="font-mono text-sm text-primary">
              {i + 1}. {s.k}
            </div>
            <h3 className="mt-3 text-lg font-semibold">{s.t}</h3>
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{s.d}</p>
          </li>
        ))}
      </ol>
    </Section>
  )
}

/* ---------- built with it (shadcn Card + the real screenshot) ---------- */

export function Plansmith() {
  const timeline = [
    ['before', 'One repo, with three apps under apps/ and a corpus growing daily.'],
    ['split', 'Extracted with fresh history and the same internal paths.'],
    ['now', 'A separate repo, its own deploy pipeline and 3 live services. AI-OS is one product lighter.'],
  ]
  return (
    <Section id="proof" title="The proof isn't a demo. It's a product that outgrew the framework.">
      <Card className="grid overflow-hidden p-0 lg:grid-cols-2">
        <div className="bg-background p-4 md:p-6">
          <picture>
            <source srcSet="/img/plansmith-og.avif" type="image/avif" />
            <source srcSet="/img/plansmith-og.webp" type="image/webp" />
            <img
              src="/img/plansmith-og.png"
              alt="Plansmith: search and filters over 900+ product-idea plans, each scored for money, learning and fun."
              width={1200}
              height={630}
              loading="lazy"
              decoding="async"
              className="h-full w-full rounded-lg border border-border object-cover object-left-top"
            />
          </picture>
        </div>
        <div className="p-6 md:p-8">
          <CardHeader className="p-0">
            <CardTitle className="text-2xl">Plansmith</CardTitle>
            <CardDescription className="text-base">
              Started as one more directory under apps/ and ran the same loop until it needed its own release
              cadence.
            </CardDescription>
          </CardHeader>
          <CardContent className="mt-6 grid gap-4 p-0">
            {timeline.map(([k, v]) => (
              <div key={k} className="grid grid-cols-[4.5rem_1fr] gap-3 text-sm">
                <span className="font-mono text-muted-foreground">{k}</span>
                <span>{v}</span>
              </div>
            ))}
            <Button variant="outline" className="mt-2 h-11 w-fit" nativeButton={false} render={<a href="https://plans.eduardoinerarte.dk" target="_blank" rel="noopener" />}>
              Visit Plansmith <ArrowUpRight className="size-4" aria-hidden="true" />
            </Button>
          </CardContent>
        </div>
      </Card>
    </Section>
  )
}

/* ---------- runs itself ---------- */

const OPS = [
  { Icon: Activity, t: 'Health, twice a day', d: '15 functional checks at 09:30 and 15:30 on macOS, with a desktop notification if one fails.', cmd: 'ai-os health' },
  { Icon: HardDriveDownload, t: 'Restore-checked backups', d: 'Memory graph, secrets and Claude memory, snapshotted daily and restore-checked. Off-site copies to iCloud or your own private repo are AES-256 encrypted.', cmd: 'ai-os backup' },
  { Icon: KeyRound, t: 'Secrets never pushed', d: 'The pre-push hook refuses any commit that contains a value from your .env.', cmd: 'ai-os secrets' },
  { Icon: ShieldCheck, t: 'A gate on every push', d: 'Syntax, skill frontmatter, unit tests, a security scan and install dry-runs on the exact commit being pushed.', cmd: 'setup/hooks/pre-push' },
  { Icon: RefreshCcw, t: 'Updates that roll back', d: 'Nothing upgrades on its own; bump one component and it reverts if its checks fail.', cmd: 'ai-os update' },
  { Icon: Sparkles, t: 'A skill budget', d: 'Lint caps each skill description, flags near-duplicates, and replays a prompt bank to check that requests still reach the right skill.', cmd: 'ai-os skills' },
]

export function RunsItself() {
  return (
    <Section id="upkeep" title="It looks after itself." lead="Each of these runs on a schedule or on every push, and is one command you can also run by hand. Scheduling needs macOS or Windows.">
      <div className="grid gap-x-10 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
        {OPS.map(({ Icon, t, d, cmd }) => (
          <div key={t}>
            <Icon className="size-5 text-primary" aria-hidden="true" />
            <h3 className="mt-4 font-semibold">{t}</h3>
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{d}</p>
            <code className="mt-3 inline-block font-mono text-xs text-muted-foreground">{cmd}</code>
          </div>
        ))}
      </div>
    </Section>
  )
}

/* ---------- install (shadcn Tabs, Card, Button) ---------- */

const INSTALL = {
  mac: ['# clones the repo and opens the selector', COMMAND, 'cd ai-os', '', '# verify', 'bash setup/verify.sh', 'ai-os health'],
  windows: ['# PowerShell as Admin', COMMAND, 'cd ai-os', '', 'powershell -ExecutionPolicy Bypass -File .\\setup\\verify-windows.ps1'],
  linux: ['# needs Homebrew on Linux; no scheduled reindex or backups yet', COMMAND, 'cd ai-os', '', 'bash setup/verify.sh'],
}
const OS_LABEL: Record<keyof typeof INSTALL, string> = { mac: 'macOS', windows: 'Windows', linux: 'Linux' }

const SHOTS = [
  {
    name: 'installer-packages',
    alt: "The installer's package list: every package with a checkbox, grouped by section, the ones AI-OS needs marked required.",
    caption: 'Every package, grouped as in the Brewfile. The ones AI-OS runs on are marked required.',
  },
  {
    name: 'installer-summary',
    alt: "The installer's summary: chosen CLIs and components, packages counted per tier, a confirmation before anything is installed.",
    caption: <>One summary, one confirmation. The choice is saved, so <code className="font-mono text-foreground">ai-os install</code> starts from it next time.</>,
  },
]

const QUESTIONS = [
  { q: 'What does it need?', a: 'git and Node 18 or newer to start; the installer brings everything else. On macOS and Linux, Homebrew. On Windows, PowerShell as Admin.' },
  { q: 'Will it change my shell or dotfiles?', a: <>Only if you opt in. The shell and terminal look are off by default, even with <code className="font-mono text-foreground">--full</code>.</> },
  { q: 'Can I run it again?', a: 'Yes. The installer is idempotent and never upgrades a pinned version on its own.' },
  { q: 'Which systems are covered?', a: 'macOS is complete. Windows has the installer, skills, MCP, scheduled tasks and local backups. Linux has the installer, skills, MCP and scheduled maintenance; the scheduled reindex and backups are not there yet.' },
]

function InstallPanel({ os, lines }: { os: keyof typeof INSTALL; lines: string[] }) {
  const command = useRef<HTMLDivElement>(null)
  return (
    <TabsContent value={os} className="mt-4 rounded-xl">
      <div className="relative">
        <pre
          aria-label={`${OS_LABEL[os]} install commands`}
          className="overflow-x-auto rounded-xl border border-border bg-card p-5 pr-16 font-mono text-[13px] leading-relaxed"
          tabIndex={0}
        >
          {lines.map((l, i) => (
            <div
              key={i}
              ref={l === COMMAND ? command : undefined}
              className={l.startsWith('#') ? 'whitespace-pre-wrap text-muted-foreground' : l === COMMAND ? 'text-primary' : ''}
            >
              {l || ' '}
            </div>
          ))}
        </pre>
        <div className="absolute right-2 top-2">
          <CopyIconButton selectRef={command} />
        </div>
      </div>
    </TabsContent>
  )
}

export function Install() {
  return (
    <Section id="install" title="One command. You choose the rest." lead="The installer lists every CLI, component and package, and installs nothing until you confirm the summary. A first run takes 30 to 60 minutes, mostly downloads.">
      <Tabs defaultValue="mac">
        <TabsList className="group-data-horizontal/tabs:h-fit">
          {(Object.keys(INSTALL) as (keyof typeof INSTALL)[]).map((os) => (
            <TabsTrigger key={os} value={os} className="h-11 px-4">{OS_LABEL[os]}</TabsTrigger>
          ))}
        </TabsList>
        {(Object.entries(INSTALL) as [keyof typeof INSTALL, string[]][]).map(([os, lines]) => (
          <InstallPanel key={os} os={os} lines={lines} />
        ))}
      </Tabs>
      <p className="mt-4 text-sm text-muted-foreground">
        Preview first: <code className="font-mono text-foreground">{COMMAND} --dry-run</code> shows what it would do without installing.
      </p>

      <div className="mt-12 grid gap-6 md:grid-cols-2">
        {SHOTS.map(({ name, alt, caption }) => (
          <Card key={name} className="p-0">
            <figure className="m-0">
              <picture>
                <source srcSet={`/img/${name}.avif`} type="image/avif" />
                <img src={`/img/${name}.webp`} alt={alt} width={1200} height={984} loading="lazy" decoding="async" className="h-auto w-full" />
              </picture>
              <figcaption className="p-4 text-sm text-muted-foreground">{caption}</figcaption>
            </figure>
          </Card>
        ))}
      </div>

      <h3 className="mt-12 text-xl font-semibold tracking-tight">Before you run it</h3>
      <dl className="mt-6 grid gap-x-10 gap-y-8 md:grid-cols-2">
        {QUESTIONS.map(({ q, a }) => (
          <div key={q}>
            <dt className="font-semibold">{q}</dt>
            <dd className="mt-2 text-sm leading-relaxed text-muted-foreground">{a}</dd>
          </div>
        ))}
      </dl>
    </Section>
  )
}

/* ---------- close ---------- */

export function Closing() {
  return (
    <section className="border-t border-border">
      <div className="mx-auto max-w-7xl px-5 py-24 text-center md:px-8 md:py-32">
        <h2 className="text-balance text-4xl font-semibold tracking-tight md:text-6xl">Reboot your workflow.</h2>
        <p className="mx-auto mt-5 max-w-[52ch] text-lg text-muted-foreground">
          Stop reconfiguring six CLIs by hand. Put the method, the skills and the environment in one repo.
        </p>
        <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
          <CopyCommand />
          <Button variant="outline" size="lg" className="h-12 px-6" nativeButton={false} render={<a href={REPO} />}>
            <GitBranch className="size-4" aria-hidden="true" /> View on GitHub
          </Button>
        </div>
      </div>
    </section>
  )
}

const FOOTER_LINKS = [
  ['GitHub', REPO],
  ['npm', 'https://www.npmjs.com/package/@edd_remonts/create-ai-os'],
  ['Getting started', `${REPO}/blob/main/docs/getting-started.md`],
  ['Platforms', `${REPO}/blob/main/docs/cross-platform.md`],
]

export function Footer() {
  return (
    <footer className="border-t border-border">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-sm text-muted-foreground md:px-8">
        <span>AI-OS. MIT licence.</span>
        <nav aria-label="Project links" className="flex flex-wrap gap-x-4">
          {FOOTER_LINKS.map(([label, href]) => (
            <a key={label} href={href} className="inline-flex min-h-11 items-center px-1.5 transition-colors duration-150 hover:text-foreground">
              {label}
            </a>
          ))}
        </nav>
      </div>
    </footer>
  )
}
