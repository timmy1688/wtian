<template>
  <aside v-if="ad" class="ad-slot" :aria-label="`广告位：${slot}`">
    <span class="ad-slot__tag">广告</span>
    <a
      v-if="ad.link_url"
      :href="ad.link_url"
      target="_blank"
      rel="noopener noreferrer sponsored"
      class="ad-slot__body ad-slot__body--link"
      @click="click"
    >
      <img v-if="ad.image_url" :src="ad.image_url" alt="" class="ad-slot__img" loading="lazy" />
      <span class="ad-slot__text">
        <strong v-if="ad.title" class="ad-slot__title">{{ ad.title }}</strong>
        <span v-if="ad.content" class="ad-slot__content">{{ ad.content }}</span>
      </span>
    </a>
    <div v-else class="ad-slot__body">
      <img v-if="ad.image_url" :src="ad.image_url" alt="" class="ad-slot__img" loading="lazy" />
      <span class="ad-slot__text">
        <strong v-if="ad.title" class="ad-slot__title">{{ ad.title }}</strong>
        <span v-if="ad.content" class="ad-slot__content">{{ ad.content }}</span>
      </span>
    </div>
  </aside>
</template>

<script setup>
import { useAd } from '../../composables/useAd';

const props = defineProps({
  slot: {
    type: String,
    required: true,
  },
});

const { ad, click } = useAd(props.slot);
</script>

<style scoped>
.ad-slot {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  max-width: 720px;
  margin: 0 auto 24px;
  padding: 10px 14px;
  border: 1px solid var(--line-soft);
  border-radius: 2px;
  background: rgba(236, 230, 218, 0.02);
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-muted);
}

.ad-slot__tag {
  flex: none;
  padding: 1px 5px;
  border: 1px solid var(--line);
  border-radius: 2px;
  font-size: 11px;
  letter-spacing: 1px;
  color: var(--text-soft);
}

.ad-slot__body {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  text-decoration: none;
  color: inherit;
}

.ad-slot__body--link {
  cursor: pointer;
}

.ad-slot__body--link:hover .ad-slot__title {
  color: var(--accent);
}

.ad-slot__img {
  flex: none;
  max-width: 96px;
  max-height: 56px;
  object-fit: cover;
  border-radius: 2px;
}

.ad-slot__text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.ad-slot__title {
  color: var(--text);
  font-weight: 600;
  letter-spacing: 1px;
}

.ad-slot__content {
  word-break: break-word;
}
</style>
