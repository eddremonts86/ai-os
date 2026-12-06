import { readFileSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'
import stats from '../stats.json'

const html = readFileSync(path.resolve(import.meta.dirname, '../../index.html'), 'utf8')
const jsonLd = JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)![1])

describe('index.html', () => {
  it('names no person: no author meta, no author in the structured data', () => {
    expect(html).not.toMatch(/name="author"/)
    expect(JSON.stringify(jsonLd)).not.toMatch(/"author"/)
    expect(html).not.toMatch(/Eduardo/)
  })

  it('gives the structured data the install and source links', () => {
    const app = jsonLd['@graph'].find((n: { '@type': string }) => n['@type'] === 'SoftwareApplication')
    expect(app.downloadUrl).toBe('https://www.npmjs.com/package/@edd_remonts/create-ai-os')
    expect(app.sameAs).toEqual(['https://github.com/eddremonts86/ai-os'])
  })

  it('states the skills count once, in the description that `ai-os stats --write` keeps current', () => {
    expect(html.match(/\b\d{3} skills\b/g)).toEqual([`${stats.skills_linked} skills`])
    expect(html).toContain(`restores ${stats.skills_linked} skills`)
  })
})
