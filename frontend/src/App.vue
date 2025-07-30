<template>
  <div class="app">
    <HomeView />
  </div>
</template>

<script setup lang="ts">
import HomeView from './views/HomeView.vue'
</script>

<style>
body {
  margin: 0;
  padding: 20px;
  background-color: #f5f5f5;
  color: #333;
}

.app {
  max-width: 100%;
  margin: 0 auto;
}
</style>
