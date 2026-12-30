import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { TrayCard } from './tray-items'
import { safeQrUrl, TrayQrAttachment, TrayQrCode } from './tray-qr'

vi.mock('qrcode', () => ({
  toDataURL: vi.fn(async (url: string) => `data:image/png;base64,QR:${encodeURIComponent(url)}`)
}))

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('notification tray QR code', () => {
  it('accepts only https URLs without credentials', () => {
    expect(safeQrUrl('https://www.akitalabs.ca/')).toBe('https://www.akitalabs.ca/')
    expect(safeQrUrl('http://www.akitalabs.ca/')).toBeNull()
    expect(safeQrUrl('javascript:alert(1)')).toBeNull()
    expect(safeQrUrl('https://user:pass@www.akitalabs.ca/')).toBeNull()
  })

  it('suppresses rendering for non-https URLs across TrayQrCode and TrayQrAttachment', () => {
    const { container } = render(
      <>
        <TrayQrCode label="Bad" url="javascript:alert(1)" />
        <TrayQrAttachment qr={{ label: 'Bad', url: 'http://example.com' }} />
      </>
    )

    expect(container.textContent).toBe('')
    expect(container.querySelector('img')).toBeNull()
  })

  it('renders a reusable inline QR attachment inside any TrayCard when data.qr is provided', async () => {
    render(
      <TrayCard
        data={{
          category: 'mobile',
          headline: 'Connect your phone',
          qr: {
            caption: 'Scan to open on mobile',
            label: 'Mobile QR code',
            url: 'https://www.akitalabs.ca/'
          },
          summary: 'Use Eva anywhere'
        }}
        unseen={false}
      />
    )

    await waitFor(() => {
      expect(screen.getByRole('img', { name: 'Mobile QR code' })).toBeTruthy()
    })
    expect(screen.getByText('Scan to open on mobile')).toBeTruthy()
  })
})
