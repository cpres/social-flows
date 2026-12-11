<template>
  <!-- Play / pause, always on the preview (over the picture, bottom right). -->
  <div class="playov" @click.stop @pointerdown.stop>
    <button
      v-if="fromTop" class="pbtn small" @click="$emit('top')"
      title="Back to the start and play (Shift+Space)" aria-label="Play from the start"
    >⏮</button>
    <button
      class="pbtn" :class="{ on: playing }" @click="$emit('toggle')"
      :title="playing ? 'Pause' : label" :aria-label="playing ? 'Pause' : label"
    >
      <svg v-if="playing" viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1" /><rect x="14" y="5" width="4" height="14" rx="1" /></svg>
      <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.2-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z" /></svg>
    </button>
  </div>
</template>

<script setup>
defineProps({
  playing: Boolean,
  label: { type: String, default: 'Play' },
  fromTop: Boolean,   // also a ⏮ (play from the start)
})
defineEmits(['toggle', 'top'])
</script>

<style scoped>
.playov {
  position: absolute; right: 12px; bottom: 12px; z-index: 6; display: flex; align-items: center; gap: 8px;
}
.pbtn {
  width: 52px; height: 52px; border-radius: 50%; border: 0; cursor: pointer; display: grid; place-items: center;
  background: rgb(20 26 20 / 62%); color: #fff; backdrop-filter: blur(6px); -webkit-backdrop-filter: blur(6px);
  box-shadow: 0 2px 10px rgb(0 0 0 / 35%); -webkit-tap-highlight-color: transparent; transition: transform 0.1s;
}
.pbtn:active { transform: scale(0.92); }
.pbtn svg { width: 24px; height: 24px; fill: currentColor; }
.pbtn.on { background: rgb(20 26 20 / 45%); }
.pbtn.small { width: 40px; height: 40px; font-size: 16px; }
</style>
