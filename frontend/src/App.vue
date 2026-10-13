<template>
  <div class="app-shell">
    <header class="app-header">
      <div class="header-content">
        <div>
          <h1>Guidely</h1>

          <p>Internal Knowledge Assistant</p>
        </div>

        <nav class="main-navigation">
          <RouterLink to="/"> Search </RouterLink>

          <RouterLink to="/admin"> Admin </RouterLink>
        </nav>
      </div>
    </header>

    <RouterView />
  </div>
</template>
<script setup>
import { RouterLink, RouterView } from 'vue-router'
</script>
