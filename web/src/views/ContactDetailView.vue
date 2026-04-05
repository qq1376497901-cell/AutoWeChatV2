<template>
  <div class="page">
    <el-page-header @back="goBack" title="联系人详情" />
    <el-card style="margin-top: 16px;">
      <el-empty description="开发中..." />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'

const router = useRouter()

function goBack() {
  router.back()
}
</script>

<style scoped>
.page {
  padding: 20px;
}
</style>
