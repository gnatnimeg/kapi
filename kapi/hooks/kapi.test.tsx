import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'

const PANE = {
  plugin: 'kapi',
  component: 'Pane',
  requestId: 'kapi',
  props: {
    title: 'Kapi',
    isFocused: false,
    bodyColumns: 40,
    placement: 'widget',
    anchoredEdges: ['bottom', 'right'],
    scroll: { offset: 0, bodyRows: 20 },
    view: {},
  },
} as const

const DOCK = { ...PANE, props: { ...PANE.props, placement: 'dock', anchoredEdges: undefined } } as const

/** The engine beneath the mod: a widget seat, a store and a clock in memory. */
function engine(on: On, opens: unknown[] = [], writes: { path: string; text: string }[] = []) {
  mock.env(on, { USERPROFILE: 'C:\\Users\\kapi' })
  on('session.id', () => ({ value: 'one-session' }))
  on('fs.write', (_, e) => {
    writes.push({ path: e.path, text: e.text })

    return { value: undefined }
  })
  on('command.register', () => ({ value: { command: 'kapi' } }))
  on('ui.open', (_, e) => {
    opens.push(e)

    return { value: { isPlaced: true } }
  })
  on('ui.close', () => ({ value: undefined }))
  on('ui.toast', () => ({ value: undefined }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  mock.store(on)

  return mock.clock(on)
}

/** What /kapi <args> sends, as the person typing it at the prompt. */
const kapi = (args: string) => ({
  command: 'kapi',
  args,
  origin: { kind: 'composer' } as const,
  presentation: { isFullscreen: false, columns: 120 },
})

async function picture($: Engine, pane: typeof PANE | typeof DOCK = PANE) {
  const ui = await $.ui.mount({ ...pane, surface: 'desktop' })
  const svg = await ui.find({ type: 'Svg' })
  await ui.unmount()

  return svg
}

test('a session opens nothing by itself; /kapi shows her as a widget', async ($, on) => {
  const opens: unknown[] = []
  engine(on, opens)
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  expect(opens).toHaveLength(0)
  await $.command.run(kapi(''))

  expect(opens).toHaveLength(1)
  expect((opens[0] as { placement?: string }).placement).toBe('widget')
  const svg = await picture($)
  expect(svg?.props.alt).toBe('Kapi the capybara: relaxing')
  expect(String(svg?.props.source)).toContain('breathe')
  expect(svg?.props.width).toBe(136)
})

test('a tool that works makes her hop, then settle', async ($, on) => {
  const clock = engine(on)
  on('tool.call', () => ({ result: {} }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'ls' })

  expect(String((await picture($))?.props.source)).toContain('jump')
  await clock.advance(1300)
  expect((await picture($))?.props.alt).toBe('Kapi the capybara: relaxing')
})

test('a tool that fails makes her sulk under a cloud for three seconds', async ($, on) => {
  const clock = engine(on)
  on('tool.call', () => ({ result: {}, isError: true }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'false' })

  expect(String((await picture($))?.props.source)).toContain('cloud')
  await clock.advance(2900)
  expect((await picture($))?.props.alt).toBe('Kapi the capybara: oh no, it failed...')
  await clock.advance(200)
  expect((await picture($))?.props.alt).toBe('Kapi the capybara: relaxing')
})

test('after a long quiet spell she goes for a walk and comes back', async ($, on) => {
  const clock = engine(on)
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.command.run(kapi('on'))

  await clock.advance(60_000)
  expect((await picture($))?.props.alt).toBe('Kapi the capybara: out for a walk')
  await clock.advance(10_000)
  expect((await picture($))?.props.alt).toBe('Kapi the capybara: relaxing')
})

test('/kapi sets her size, and the expanded pane has the buttons', async ($, on) => {
  engine(on)
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.command.run(kapi('small'))
  expect((await picture($))?.props.width).toBe(102)

  const ui = await $.ui.mount({ ...DOCK, surface: 'desktop' })
  await ui.press({ key: 'size-large' })
  await ui.unmount()
  expect((await picture($))?.props.width).toBe(204)
})

test('called once, she does not come back by herself next session', async ($, on) => {
  const opens: unknown[] = []
  engine(on, opens)
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.command.run(kapi('on'))
  expect(opens).toHaveLength(1)

  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  expect(opens).toHaveLength(1)
})

test('the terminal gets one line of text', async ($, on) => {
  engine(on)
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

  for (const pane of [PANE, DOCK]) {
    const ui = await $.ui.mount({ ...pane, surface: 'terminal' })
    expect((await ui.find({ type: 'Text', text: /Kapi/ }))?.text).toBe('· Kapi relaxing')
    await ui.unmount()
  }
})

test('every mood goes to a file per session, which the desktop window reads', async ($, on) => {
  const writes: { path: string; text: string }[] = []
  engine(on, [], writes)
  on('tool.call', () => ({ result: {} }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.tool.call({ tool: 'Bash', command: 'ls' })

  expect(writes.map(w => JSON.parse(w.text).mood)).toEqual(['idle', 'working', 'success'])
  // The engine hands the path on in the platform's own spelling.
  expect(writes[0]?.path.replace(/\\/g, '/')).toBe('C:/Users/kapi/.claude/kapi/sessions/one-session.json')
})
