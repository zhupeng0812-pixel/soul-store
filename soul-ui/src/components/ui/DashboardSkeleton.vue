<script setup lang="ts">
import AppSkeleton from './AppSkeleton.vue'
</script>

<template>
  <div class="space-y-6 p-6">
    <!-- Breadcrumb -->
    <AppSkeleton type="text" width="120px" />
    
    <!-- Stats Grid -->
    <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <AppSkeleton v-for="i in 4" :key="i" type="card" height="100px" />
    </div>
    
    <!-- Quick Actions -->
    <AppSkeleton type="card" height="80px" />
    
    <!-- Content Cards -->
    <AppSkeleton type="card" height="200px" />
    <AppSkeleton type="card" height="200px" />
  </div>
</template>
