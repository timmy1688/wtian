import { onMounted, ref } from 'vue';
import http from '../api/request';

/** 读取某个广告位的当前广告；没有或接口异常时保持空，不影响页面。 */
export function useAd(slot) {
  const ad = ref(null);
  onMounted(async () => {
    try {
      const { data } = await http.get(`/ads/${slot}`);
      if (data && data.status === 'success' && data.ad) {
        ad.value = data.ad;
      }
    } catch (error) {
      // 广告加载失败不提示
    }
  });
  const click = () => {
    if (!ad.value?.slot) {
      return;
    }
    http.post(`/ads/${ad.value.slot}/click`).catch(() => {});
  };
  return { ad, click };
}
