import { readFileSync } from 'node:fs'
import path from 'node:path'
import { expect, it } from 'vitest'

const css = readFileSync(path.resolve(import.meta.dirname, '../index.css'), 'utf8')

it('backs Space Grotesk with a metrics-matched fallback, so the font swap does not shift the layout', () => {
  expect(css).toMatch(/font-family: 'Space Grotesk Fallback';[^}]*src: local\('Arial'\);[^}]*size-adjust: [\d.]+%;[^}]*ascent-override: [\d.]+%;[^}]*descent-override: [\d.]+%;[^}]*line-gap-override: [\d.]+%/)
  expect(css).toMatch(/--font-sans: 'Space Grotesk Variable', 'Space Grotesk Fallback',/)
})
