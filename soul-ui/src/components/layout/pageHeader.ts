import { readonly, ref } from 'vue'

export interface BreadcrumbItem {
  label: string
  path?: string
}

const breadcrumbs = ref<BreadcrumbItem[]>([])

export function usePageBreadcrumbs() {
  return readonly(breadcrumbs)
}

export function setPageBreadcrumbs(items: BreadcrumbItem[]) {
  breadcrumbs.value = [...items]
}

export function clearPageBreadcrumbs() {
  breadcrumbs.value = []
}
