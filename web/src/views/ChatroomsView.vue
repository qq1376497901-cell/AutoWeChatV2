<template>
  <div class="chatrooms-page">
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

      <el-main class="main">
        <el-empty description="群聊功能开发中..." />
      </el-main>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'

const router = useRouter()
const route = useRoute()

const activeMenu = computed(() => route.path)

function handleMenuSelect(index: string) {
  router.push(index)
}
</script>

<style scoped>
.chatrooms-page {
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

.main {
  background: #f5f7fa;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
