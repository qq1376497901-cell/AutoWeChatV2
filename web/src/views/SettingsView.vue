<template>
  <div class="settings-page">
    <el-container class="main-container">
      <el-header class="header">
        <div class="logo">AutoWeChat</div>
        <el-menu
          :default-active="activeMenu"
          mode="horizontal"
          :ellipsis="false"
          @select="handleMenuSelect"
        >
          <el-menu-item index="/conversations">会话</el-menu-item>
          <el-menu-item index="/contacts">联系人</el-menu-item>
          <el-menu-item index="/chatrooms">群聊</el-menu-item>
          <el-menu-item index="/settings">设置</el-menu-item>
        </el-menu>
      </el-header>

      <el-container class="content-container">
        <el-aside width="200px">
          <el-menu
            :default-active="activeSubMenu"
            @select="handleSubMenuSelect"
          >
            <el-menu-item index="/settings/ai">AI 配置</el-menu-item>
            <el-menu-item index="/settings/wechat">微信配置</el-menu-item>
            <el-menu-item index="/settings/sync">同步设置</el-menu-item>
          </el-menu>
        </el-aside>

        <el-main class="main">
          <router-view />
        </el-main>
      </el-container>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'

const router = useRouter()
const route = useRoute()

const activeMenu = computed(() => '/settings')
const activeSubMenu = computed(() => route.path)

function handleMenuSelect(index: string) {
  router.push(index)
}

function handleSubMenuSelect(index: string) {
  router.push(index)
}
</script>

<style scoped>
.settings-page {
  width: 100%;
  height: 100%;
}

.main-container {
  height: 100%;
}

.header {
  display: flex;
  align-items: center;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  padding: 0 20px;
}

.logo {
  font-size: 20px;
  font-weight: bold;
  margin-right: 40px;
}

.content-container {
  height: calc(100% - 60px);
}

.main {
  background: #f5f7fa;
}
</style>
