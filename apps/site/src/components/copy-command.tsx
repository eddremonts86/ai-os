/**
 * The install command with a copy control, shared by the hero, the closing and the install panel.
 * Success swaps the icon for a check and says "Copied"; a refused clipboard selects the text and says how to copy by hand.
 * The live region stays inside the button, so the accessible name is still the command itself.
 */
import { Check, Copy } from 'lucide-react'
import { type RefObject, useEffect, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { COMMAND } from '@/lib/site'

type Status = 'idle' | 'copied' | 'failed'
const MESSAGE: Record<Status, string> = { idle: '', copied: 'Copied', failed: 'Press Ctrl+C or ⌘C to copy' }
const CLEAR_AFTER: Record<Status, number> = { idle: 0, copied: 2000, failed: 4000 }

function useCopy(selectRef: RefObject<HTMLElement | null>) {
  const [status, setStatus] = useState<Status>('idle')
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  useEffect(() => () => clearTimeout(timer.current), [])
  const copy = async () => {
    let next: Status = 'copied'
    try {
      await navigator.clipboard.writeText(COMMAND)
    } catch {
      next = 'failed'
      if (selectRef.current) window.getSelection()?.selectAllChildren(selectRef.current)
    }
    setStatus(next)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setStatus('idle'), CLEAR_AFTER[next])
  }
  return { status, copy }
}

/** The entering icon fades and scales in (M3); `key` remounts it on each swap. */
function StateIcon({ status }: { status: Status }) {
  const Icon = status === 'copied' ? Check : Copy
  return <Icon key={status === 'copied' ? 'check' : 'copy'} className="icon-swap size-4" aria-hidden="true" />
}

/** The whole command is the button (hero and closing). */
export function CopyCommand() {
  const text = useRef<HTMLSpanElement>(null)
  const { status, copy } = useCopy(text)
  return (
    <Button size="lg" onClick={copy} className="h-12 w-full max-w-full justify-center gap-2.5 px-4 sm:w-auto font-mono text-[13px] sm:gap-3 sm:px-5 sm:text-[15px]">
      <span aria-hidden="true" className="hidden opacity-60 sm:inline">$</span>
      <span ref={text} className="select-text">{COMMAND}</span>
      <StateIcon status={status} />
      <span className="sr-only" aria-live="polite">{MESSAGE[status]}</span>
    </Button>
  )
}

/** The install panel's control: an icon button in the corner of the code block. `selectRef` is the command line to select if the clipboard is refused. */
export function CopyIconButton({ selectRef }: { selectRef: RefObject<HTMLElement | null> }) {
  const { status, copy } = useCopy(selectRef)
  return (
    <Button variant="ghost" size="icon" onClick={copy} aria-label="Copy the install command" className="size-11">
      <StateIcon status={status} />
      <span className="sr-only" aria-live="polite">{MESSAGE[status]}</span>
    </Button>
  )
}
