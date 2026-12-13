import { useEffect, useId, useState } from 'react'
import { createPortal } from 'react-dom'
import { helpFor } from './context-help'

const targetSelector = '[data-help],button,a,summary,th,td,dt,label,input,select,textarea,h1,h2,h3'
const controlSelector = 'button,a,summary,input,select,textarea'
type Hint = { target: HTMLElement, text: string, x: number, y: number }

function findHint(node: EventTarget | null): { target: HTMLElement, text: string } | undefined {
  if (!(node instanceof Element)) return
  const target = node.closest<HTMLElement>(targetSelector)
  if (!target) return
  const label = target.matches('input,select,textarea')
    ? Array.from((target as HTMLInputElement).labels ?? []).map(item => (item.firstChild?.nodeType === Node.TEXT_NODE ? item.firstChild.textContent : item.textContent)?.trim() ?? '').join(' ')
    : target.matches('td,th[scope=row]') && target instanceof HTMLTableCellElement
      ? target.closest('table')?.tHead?.rows[0]?.cells[target.cellIndex]?.textContent
      : target.firstChild?.nodeType === Node.TEXT_NODE ? target.firstChild.textContent : target.textContent
  const description = target.dataset.help || helpFor(target.getAttribute('aria-label') || label || '')
  if (description) return { target, text: description }
  if (target.matches(controlSelector)) return
  const parent = target.parentElement?.closest<HTMLElement>('[data-help]')
  if (parent?.dataset.help) return { target: parent, text: parent.dataset.help }
}

export function ContextHelp() {
  const id = useId()
  const [hint, setHint] = useState<Hint>()
  useEffect(() => {
    let hovered: HTMLElement | undefined
    let focused: HTMLElement | undefined
    let shown: HTMLElement | undefined
    let showTimer: number | undefined
    let hideTimer: number | undefined
    function clear() {
      window.clearTimeout(showTimer)
      window.clearTimeout(hideTimer)
      if (shown) {
        const descriptions = (shown.getAttribute('aria-describedby') ?? '').split(/\s+/).filter(value => value && value !== id)
        if (descriptions.length) shown.setAttribute('aria-describedby', descriptions.join(' '))
        else shown.removeAttribute('aria-describedby')
      }
      shown = undefined
      setHint(undefined)
    }
    function show(item: NonNullable<ReturnType<typeof findHint>>, delay: number) {
      window.clearTimeout(hideTimer)
      if (shown === item.target) return
      clear()
      showTimer = window.setTimeout(() => {
        if (!item.target.isConnected) return
        shown = item.target
        const rect = item.target.getBoundingClientRect()
        shown.setAttribute('aria-describedby', [shown.getAttribute('aria-describedby'), id].filter(Boolean).join(' '))
        setHint({ ...item, x: rect.left + rect.width / 2, y: rect.bottom })
      }, delay)
    }
    function overTooltip(event: PointerEvent) {
      const rect = document.getElementById(id)?.getBoundingClientRect()
      return !!rect && event.clientX >= rect.left && event.clientX <= rect.right &&
        event.clientY >= rect.top && event.clientY <= rect.bottom
    }
    function move(event: PointerEvent) {
      if (event.pointerType === 'touch') return
      if (shown?.isConnected && overTooltip(event)) {
        window.clearTimeout(hideTimer)
        return
      }
      const item = findHint(event.target)
      if (item?.target === hovered) return
      hovered = item?.target
      if (item) show(item, 320)
      else if (focused !== shown || !shown?.isConnected) clear()
    }
    function leave(event: PointerEvent) {
      if (event.relatedTarget !== null) return
      hovered = undefined
      window.clearTimeout(showTimer)
      hideTimer = window.setTimeout(() => { if (!focused || focused !== shown) clear() }, 130)
    }
    function focus(event: FocusEvent) {
      const item = findHint(event.target)
      if (item) { focused = item.target; show(item, 0) }
    }
    function blur() { focused = undefined; if (!hovered) clear() }
    function tap(event: PointerEvent) {
      if (event.pointerType !== 'touch') return
      const item = findHint(event.target)
      if (item && (!item.target.matches(controlSelector) || item.target.matches('input,select,textarea'))) {
        if (shown === item.target) clear()
        else show(item, 0)
      } else clear()
    }
    function dismiss(event: KeyboardEvent) { if (event.key === 'Escape') clear() }
    document.addEventListener('pointerout', leave)
    document.addEventListener('pointermove', move)
    document.addEventListener('pointerup', tap)
    document.addEventListener('focusin', focus)
    document.addEventListener('focusout', blur)
    document.addEventListener('keydown', dismiss)
    window.addEventListener('scroll', clear, true)
    window.addEventListener('resize', clear)
    return () => {
      document.removeEventListener('pointerout', leave)
      document.removeEventListener('pointermove', move)
      document.removeEventListener('pointerup', tap)
      document.removeEventListener('focusin', focus)
      document.removeEventListener('focusout', blur)
      document.removeEventListener('keydown', dismiss)
      window.removeEventListener('scroll', clear, true)
      window.removeEventListener('resize', clear)
      clear()
    }
  }, [id])
  if (!hint) return null
  const width = Math.min(300, window.innerWidth - 24)
  const anchor = hint.target.getBoundingClientRect()
  const rightSide = window.innerWidth - anchor.right >= width + 20
  const leftSide = !rightSide && anchor.left >= width + 20
  const beside = rightSide || leftSide
  const left = rightSide ? anchor.right + 7 : leftSide ? anchor.left - width - 7
    : Math.min(window.innerWidth - width - 12, Math.max(12, hint.x - width / 2))
  const above = !beside && hint.y > window.innerHeight - 110
  const y = beside ? Math.min(anchor.top, window.innerHeight - 112)
    : above ? anchor.top - 7 : hint.y + 7
  return createPortal(<div id={id} role="tooltip" className="context-help"
    style={{ width, left, top: y, transform: above ? 'translateY(-100%)' : undefined }}>{hint.text}</div>,
  hint.target.closest('dialog') ?? document.body)
}
