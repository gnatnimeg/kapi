/** What Kapi is doing: drawn as one animated pixel-art state. */
export type KapiMood = 'idle' | 'working' | 'success' | 'error' | 'roam'

/** How big Kapi is drawn: 1.5, 2 or 3 CSS pixels to a sprite pixel. */
export type KapiSize = 'small' | 'medium' | 'large'

declare module 'claude-code' {
  interface PluginState {
    kapi: {
      mood: KapiMood
      size: KapiSize
      isOn: boolean
    }
  }
}
