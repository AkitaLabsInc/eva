import { readFileSync } from 'node:fs'
import { JSDOM } from 'jsdom'
import { afterEach, expect, it, vi } from 'vitest'

const html = readFileSync(new URL('../skills/productivity/amazon-price-watch/templates/amazon-price-watch.html', import.meta.url), 'utf8')
const key = 'eva-amazon-price-watch-v1'
const original = { name: 'Grinder', currency: 'CAD', target: 45, history: [{ at: '2026-01-01T12:00:00Z', price: 49 }] }
let win

function openWatchlist() {
  const dom = new JSDOM(html, {
    url: 'https://watch.test/',
    runScripts: 'dangerously',
    beforeParse(window) {
      window.localStorage.setItem(key, JSON.stringify([original]))
      window.confirm = vi.fn(() => true)
      window.alert = vi.fn()
      window.HTMLCanvasElement.prototype.getContext = () => null
    },
  })
  win = dom.window
}

const stored = () => JSON.parse(win.localStorage.getItem(key))
const find = selector => win.document.querySelector(selector)
async function importFile(data) {
  const input = find('#importFile')
  Object.defineProperty(input, 'files', { value: [{ text: async () => JSON.stringify(data) }], configurable: true })
  input.dispatchEvent(new win.Event('change'))
  await new Promise(resolve => setImmediate(resolve))
}

afterEach(() => win.close())

it('leaves the old ledger intact if any imported row or observation is invalid', async () => {
  openWatchlist()
  for (const bad of [null, { ...original, currency: 'dollars' }, { ...original, history: [null] },
    { ...original, history: [{ at: '2026-02-01', price: -2 }] }]) {
    await importFile([{ ...original, name: 'Other' }, bad])
    expect(stored()).toEqual([original])
    expect(find('tbody strong').textContent).toBe('Grinder')
  }
  expect(win.alert).toHaveBeenCalledTimes(4)
  expect(win.confirm).not.toHaveBeenCalled()
})

it('allows cancelling a replacement, accepts legacy exports and keeps the displayed price on write failure', async () => {
  openWatchlist()
  win.confirm.mockReturnValueOnce(false)
  await importFile([])
  expect(stored()).toEqual([original])
  const replacement = { ...original, name: 'Kettle' }
  await importFile([replacement])
  expect(find('tbody strong').textContent).toBe('Kettle')
  win.prompt = () => '19oops'
  find('[data-act=check]').click()
  expect(stored()).toEqual([replacement])
  win.Storage.prototype.setItem = () => { throw new Error('Storage full') }
  win.prompt = () => '19'
  find('[data-act=check]').click()
  expect(win.alert).toHaveBeenCalledTimes(2)
  expect(stored()).toEqual([replacement])
  expect(find('tbody tr td:nth-child(2)').textContent).toContain('49')
})

it('keeps a newer price saved in a second tab when a stale tab tries to delete', () => {
  openWatchlist()
  const latest = { ...original, history: [...original.history, { at: '2026-01-02', price: 46 }] }
  win.localStorage.setItem(key, JSON.stringify([latest]))
  find('[data-act=del]').click()
  expect(stored()).toEqual([latest])
  expect(win.alert).toHaveBeenCalledWith(expect.stringContaining('Reload'))
})

it('keeps distinct offers and a zero percent threshold when adding a watch', () => {
  openWatchlist()
  const offer = { marketplace: 'Amazon.ca', seller: 'Example', condition: 'New', variant: 'red' }
  for (const [field, value] of Object.entries({ ...offer, name: 'First', target: '10', current: '15', drop: '0' })) {
    find('#f' + field[0].toUpperCase() + field.slice(1)).value = value
  }
  find('#addForm').requestSubmit()
  expect(stored()[1]).toMatchObject({ ...offer, dropPct: 0 })
  expect(find('tbody tr:last-child').textContent).toContain('Example')
  expect(find('tbody tr:last-child').textContent).toContain('Watching')
})
