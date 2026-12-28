export const EVA_PORTRAIT_URL = import.meta.env.BASE_URL + 'eva.png'

/** The roster backfill draws the classic SVG face at 160x160; uploads are 256. */
export function isBackfilledAvatarPng(dataUrl: null | string | undefined): boolean {
  if (!dataUrl || !dataUrl.startsWith('data:image/png;base64,')) {
    return false
  }

  try {
    const bin = atob(dataUrl.slice('data:image/png;base64,'.length).slice(0, 48))

    if (bin.length < 24) {
      return false
    }

    const width =
      (bin.charCodeAt(16) << 24) | (bin.charCodeAt(17) << 16) | (bin.charCodeAt(18) << 8) | bin.charCodeAt(19)

    const height =
      (bin.charCodeAt(20) << 24) | (bin.charCodeAt(21) << 16) | (bin.charCodeAt(22) << 8) | bin.charCodeAt(23)

    return width === 160 && height === 160
  } catch {
    return false
  }
}
