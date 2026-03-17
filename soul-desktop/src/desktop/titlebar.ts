import {
  inject,
  onBeforeUnmount,
  watchEffect,
  type InjectionKey,
  type ShallowRef,
} from 'vue'
import type { DesktopIconName } from './components/desktop-icon-names'

export interface DesktopTitlebarAction {
  id: string
  label: string
  icon?: DesktopIconName
  emphasis?: 'primary' | 'default' | 'danger'
  iconOnly?: boolean
  placement?: 'center' | 'right'
  disabled?: boolean
  loading?: boolean
  onClick: () => void | Promise<unknown>
}

interface DesktopTitlebarContextValue {
  actions: ShallowRef<DesktopTitlebarAction[]>
  setActions: (actions: DesktopTitlebarAction[]) => void
  clearActions: () => void
}

export const DesktopTitlebarContextKey: InjectionKey<DesktopTitlebarContextValue> = Symbol(
  'DesktopTitlebarContext',
)

export function useDesktopTitlebar() {
  const context = inject(DesktopTitlebarContextKey, null)
  if (!context) {
    throw new Error('DesktopTitlebarContext is not available')
  }
  return context
}

export function useDesktopTitlebarActions(resolveActions: () => DesktopTitlebarAction[]) {
  const context = useDesktopTitlebar()

  watchEffect(() => {
    context.setActions(resolveActions())
  })

  onBeforeUnmount(() => {
    context.clearActions()
  })
}
