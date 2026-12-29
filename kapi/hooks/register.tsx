// Kapi: a pixel-art capybara in a graduation cap who sits in the corner of the
// chat and reacts to tool calls. She types on her calculator while a tool runs,
// hops when it succeeds, sulks under a rain cloud when it fails, and strolls
// about after a long quiet spell.
//
// Her home is the desktop window (claude-pet/desktop), so nothing opens inside
// Claude by itself: each session only reports her mood. /kapi shows her in a
// widget for that session (a minimized pane, which the person can drag);
// expanded, the pane also has the size and off buttons. The terminal has no
// SVG, so there she is one line of text.
import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, Timer } from 'claude-code'

import type { KapiMood, KapiSize } from '../types'
import { CANVAS, SIZES, kapiSvg } from './sprite.js'

const PANE = 'kapi'
const TITLE = 'Kapi'

const mood = atom({ plugin: 'kapi', key: 'mood' } as const, 'idle' as KapiMood)
const size = atom({ plugin: 'kapi', key: 'size' } as const, 'medium' as KapiSize)
const isOn = atom({ plugin: 'kapi', key: 'isOn' } as const, false)

// How long each reaction shows before she settles again, and how long she
// sits still before she goes for a walk (one walk is one 10s animation).
const SUCCESS_MS = 1200
const ERROR_MS = 3000
const ROAM_AFTER_MS = 60_000
const ROAM_MS = 10_000

const SIZE_NAMES: readonly KapiSize[] = ['small', 'medium', 'large']
const isSize = (value: unknown): value is KapiSize =>
  typeof value === 'string' && (SIZE_NAMES as readonly string[]).includes(value)

const WORDS: Record<KapiMood, string> = {
  idle: 'relaxing',
  working: 'crunching numbers...',
  success: 'it worked!',
  error: 'oh no, it failed...',
  roam: 'out for a walk',
}
const GLYPH: Record<KapiMood, string> = {
  idle: '·',
  working: '…',
  success: '★',
  error: '☂',
  roam: '~',
}

// Tool calls running now (they may overlap), and the one pending timer.
let running = 0
let timer: Timer | undefined

function later($: EngineInterface, ms: number, fn: () => void) {
  timer?.cancel()
  timer = $.clock.after(ms, fn)
}

async function show($: EngineInterface, next: KapiMood) {
  await update($, mood, () => next)
  void publish($, next)
}

// Kapi's desktop window (claude-pet/desktop) floats outside Claude and
// follows her mood through one small file per session,
// ~/.claude/kapi/sessions/<session id>.json, so that several sessions at once
// each have their say: she works while any of them works.
let sessionsDir: string | undefined
let file: Promise<string | undefined> | undefined
let current: KapiMood = 'idle'

// While a tool runs the file is written again now and then, so the window can
// tell a long tool from a session that was closed in the middle of one.
const HEARTBEAT_MS = 60_000

async function stateFile($: EngineInterface, id?: string) {
  if (sessionsDir === undefined) {
    const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME'))
    if (home === undefined) {
      return undefined
    }
    sessionsDir = `${home.replace(/\\/g, '/')}/.claude/kapi/sessions`
  }

  return `${sessionsDir}/${id ?? (await $.session.id())}.json`
}

async function publish($: EngineInterface, next: KapiMood) {
  current = next
  try {
    file ??= stateFile($)
    const path = await file
    if (path !== undefined) {
      await $.fs.write(path, JSON.stringify({ mood: next }))
    }
  } catch {
    file = undefined
    // The desktop window is optional: a failed write only leaves it a beat behind.
  }
}

/** Back to idle, and out for a walk if nothing happens for a while. */
async function rest($: EngineInterface) {
  await show($, 'idle')
  later($, ROAM_AFTER_MS, () => void wander($))
}

async function wander($: EngineInterface) {
  if (running > 0 || !(await read($, isOn))) {
    return
  }
  await show($, 'roam')
  later($, ROAM_MS, () => void rest($))
}

async function turnOn($: EngineInterface) {
  await update($, isOn, () => true)
  void $.ui.open({ id: PANE, title: TITLE, placement: 'widget' })
  await rest($)
}

async function turnOff($: EngineInterface) {
  await update($, isOn, () => false)
  await $.ui.close({ id: PANE })
  // The desktop window still follows this session: leave no walk or hop behind.
  if (running === 0) {
    await rest($)
  }
}

async function resize($: EngineInterface, next: KapiSize) {
  await update($, size, () => next)
  await $.store.set('size', next)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'kapi',
      description: 'Kapi, the pet capybara: show or hide her inside Claude, or change her size',
      argumentHint: '[on|off|small|medium|large]',
    })
    $.clock.every(HEARTBEAT_MS, () => {
      if (current === 'working') {
        void publish($, 'working')
      }
    })
    const savedSize = await $.store.get('size')
    await update($, size, () => (isSize(savedSize) ? savedSize : 'medium'))
    await rest($)

    return next(e)
  })

  // The session is over: its say in the desktop window goes with it.
  on('session.end', async ($, e, next) => {
    file = undefined // after a /clear the session goes on under a new id
    try {
      const ended = await stateFile($, e.sessionId)
      if (ended !== undefined) {
        await $.fs.remove(ended)
      }
    } catch {
      // Already gone, or never written.
    }

    return next(e)
  })

  on('command.run', { command: 'kapi' }, async ($, e) => {
    const arg = e.args.trim().toLowerCase()
    if (arg === 'off') {
      await turnOff($)

      return { text: 'Kapi is taking a break. Call her back with /kapi on.' }
    }
    if (isSize(arg)) {
      await resize($, arg)
      await turnOn($)

      return { text: `Kapi is now ${arg}.` }
    }
    if (arg === '' || arg === 'on') {
      await turnOn($)

      return { text: 'Kapi is in the bottom-right corner. Drag her widget anywhere you like.' }
    }

    return { text: 'Use: /kapi on, /kapi off, /kapi small, /kapi medium, /kapi large' }
  })

  // Closed by hand, she stays away until /kapi calls her again.
  on('ui.close', { id: PANE }, async ($, e, next) => {
    const closed = await next(e)
    if (e.origin.kind === 'person') {
      void $.ui.toast('Kapi is hidden. Type /kapi to call her back.')
    }

    return closed
  })

  on('tool.call', async ($, e, next) => {
    running += 1
    timer?.cancel()
    await show($, 'working')
    let isFailed = true
    try {
      const ran = await next(e)
      isFailed = ran.deny !== undefined || ran.isError === true

      return ran
    } finally {
      running = Math.max(0, running - 1)
      if (running === 0) {
        await show($, isFailed ? 'error' : 'success')
        later($, isFailed ? ERROR_MS : SUCCESS_MS, () => void rest($))
      }
    }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const now = await read($, mood)
    const chosen = await read($, size)
    const elements = $.ui.resolve(e)
    const { Box, Text, Button } = elements
    const isWidget = e.props.placement === 'widget'

    const controls = (
      <Box flexDirection="row" gap={1}>
        {SIZE_NAMES.map(name => (
          <Button
            key={`size-${name}`}
            variant={name === chosen ? 'primary' : 'secondary'}
            onPress={() => resize($, name)}
          >
            {name}
          </Button>
        ))}
        <Button key="off" onPress={() => turnOff($)}>
          Turn off
        </Button>
      </Box>
    )

    // The terminal draws no SVG (its table may still name the element).
    if (e.surface === 'terminal' || !('Svg' in elements)) {
      return (
        <Box flexDirection="column">
          <Text>
            {GLYPH[now]} Kapi {WORDS[now]}
          </Text>
          {!isWidget && controls}
        </Box>
      )
    }

    const { Svg } = elements
    const scale = SIZES[chosen]
    const picture = (
      <Svg
        source={kapiSvg(now, scale)}
        alt={`Kapi the capybara: ${WORDS[now]}`}
        width={Math.round(CANVAS.w * scale)}
        height={Math.round(CANVAS.h * scale)}
      />
    )
    if (isWidget) {
      const isRight = e.props.anchoredEdges?.includes('right') ?? false

      return (
        <Box flexDirection="row" justifyContent={isRight ? 'flex-end' : 'flex-start'}>
          {picture}
        </Box>
      )
    }

    return (
      <Box flexDirection="column" alignItems="flex-start" gap={1}>
        {picture}
        <Text dimColor>Kapi {WORDS[now]}</Text>
        {controls}
      </Box>
    )
  })
}
