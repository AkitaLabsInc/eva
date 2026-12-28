import { type RefObject, useEffect, useRef } from 'react'

import { BrandMark } from './brand-mark'
import { cn } from '../lib/utils'

// Only the glow follows the pointer. The portrait stays still.
const PULL = 0.04

function usePointerPull(ref: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const wing = ref.current

    if (!wing) {
      return
    }

    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')
    let frame = 0

    const rest = () => {
      cancelAnimationFrame(frame)
      delete wing.dataset.pulled
      wing.style.removeProperty('--wing-pull-x')
      wing.style.removeProperty('--wing-pull-y')
    }

    const move = ({ clientX, clientY }: PointerEvent) => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => {
        const box = wing.getBoundingClientRect()
        const reach = box.width * PULL
        const lean = (offset: number, span: number) => Math.max(-1, Math.min(1, offset / (span / 2))) * reach

        wing.dataset.pulled = ''
        wing.style.setProperty(
          '--wing-pull-x',
          `${lean(clientX - box.left - box.width / 2, window.innerWidth).toFixed(2)}px`
        )
        wing.style.setProperty(
          '--wing-pull-y',
          `${lean(clientY - box.top - box.height / 2, window.innerHeight).toFixed(2)}px`
        )
      })
    }

    // The preference can change while the wing is up, so follow it instead of reading it once.
    const follow = () => {
      if (reduced?.matches) {
        window.removeEventListener('pointermove', move)
        rest()
      } else {
        window.addEventListener('pointermove', move, { passive: true })
      }
    }

    follow()
    reduced?.addEventListener('change', follow)
    document.documentElement.addEventListener('pointerleave', rest)

    return () => {
      reduced?.removeEventListener('change', follow)
      window.removeEventListener('pointermove', move)
      document.documentElement.removeEventListener('pointerleave', rest)
      rest()
    }
  }, [ref])
}

export function Wing({ className, ...props }: React.ComponentProps<'div'>) {
  const ref = useRef<HTMLDivElement>(null)
  usePointerPull(ref)

  return (
    <div
      aria-label="Eva"
      className={cn('brand-wing', className)}
      ref={ref}
      role="img"
      {...props}
    >
      <BrandMark className="size-full" />
    </div>
  )
}
