import type { KapiMood, KapiSize } from '../types'

export declare const STATES: readonly KapiMood[]
/** CSS pixels per sprite pixel. */
export declare const SIZES: Record<KapiSize, number>
/** The drawing's size in sprite pixels. */
export declare const CANVAS: { w: number; h: number }
/** One state's SVG document, `scale` CSS pixels to a sprite pixel. */
export declare function kapiSvg(state: KapiMood, scale?: number): string
