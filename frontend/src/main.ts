import { createApp } from 'vue'
import {
  Alert,
  Button,
  Card,
  ConfigProvider,
  Drawer,
  Dropdown,
  Empty,
  Form,
  Input,
  Layout,
  Menu,
  Modal,
  Popconfirm,
  Select,
  Space,
  Spin,
  Table,
  Tabs,
  Tag,
  Tooltip,
  Upload,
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
app.use(ConfigProvider)
app.use(Drawer)
app.use(Dropdown)
app.use(Empty)
app.use(Form)
app.use(Input)
app.use(Layout)
app.use(Menu)
app.use(Modal)
app.use(Popconfirm)
app.use(Select)
app.use(Space)
app.use(Spin)
app.use(Table)
app.use(Tabs)
app.use(Tag)
app.use(Tooltip)
app.use(Upload)
app.mount('#app')
