import { act, render, waitFor } from '@/test/render'
import { useRef } from 'react'
import { describe, expect, it } from 'vitest'
import { FakeIntersectionObserver } from '@/test/browser-mocks'
import { AnimatedBeam } from '../animated-beam'

// Beams drawn with packets loop forever; off screen they must rest at their start (idle main-thread cost, audit A17)
function Beam() {
  const container = useRef<HTMLDivElement>(null)
  const from = useRef<HTMLDivElement>(null)
  const to = useRef<HTMLDivElement>(null)
  return (
    <div ref={container}>
      <div ref={from} />
      <div ref={to} />
      <AnimatedBeam containerRef={container} fromRef={from} toRef={to} packets={[{ color: '#fff', duration: 0.05 }, { color: '#000', reverse: true, duration: 0.05 }]} />
    </div>
  )
}

const offsets = (c: HTMLElement) => [...c.querySelectorAll('path[stroke-dasharray]')].map((p) => p.getAttribute('stroke-dashoffset'))
const setInView = (visible: boolean) => act(() => FakeIntersectionObserver.instances.forEach((o) => o.trigger(visible)))

describe('AnimatedBeam visibility', () => {
  it('rests at its start while its container is out of view', async () => {
    const { container } = render(<Beam />)
    await new Promise((r) => setTimeout(r, 200))
    expect(offsets(container)).toEqual(['0.1', '-1'])
  })

  it('moves while in view and goes back to rest when scrolled away', async () => {
    const { container } = render(<Beam />)
    await setInView(true)
    await waitFor(() => expect(offsets(container)).not.toEqual(['0.1', '-1']))
    await setInView(false)
    await waitFor(() => expect(offsets(container)).toEqual(['0.1', '-1']))
  })

  it('keeps every packet path in the DOM either way', async () => {
    const { container } = render(<Beam />)
    await setInView(true)
    await setInView(false)
    expect(container.querySelectorAll('path[stroke-dasharray]')).toHaveLength(2)
  })
})
