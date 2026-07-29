import { createApp } from 'vue'
import {
  Alert,
  Button,
  Card,
  Empty,
  Layout,
  Menu,
  Spin,
  Tag,
  Tooltip,
} from 'ant-design-vue'
import 'ant-design-vue/dist/reset.css'

import App from './App.vue'
import router from './router'
import './styles/main.css'

const app = createApp(App)

app.use(router)
app.use(Alert)
app.use(Button)
app.use(Card)
app.use(Empty)
app.use(Layout)
app.use(Menu)
app.use(Spin)
app.use(Tag)
app.use(Tooltip)
app.mount('#app')
