import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import naive from 'naive-ui'
import './assets/main.css'

// 移除首屏骨架屏
function removeInitialSkeleton() {
  const skeleton = document.getElementById('initial-skeleton')
  if (skeleton) {
    skeleton.classList.add('hidden')
    setTimeout(() => skeleton.remove(), 300)
  }
}

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(naive)
app.mount('#app')

// 应用挂载后移除骨架屏
removeInitialSkeleton()
