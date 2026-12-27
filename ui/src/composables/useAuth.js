import { reactive } from 'vue';
import http, { getServerMessage } from '../api/request';

/** 当前登录态，全站共享一份。 */
export const auth = reactive({
  loaded: false,
  status: 'guest',
  role: null,
  username: null,
  displayName: '',
  unlimited: false,
});

export async function loadAuth() {
  try {
    const { data } = await http.get('/auth/me');
    applyAuth(data);
  } catch (error) {
    // 接口不可用时按未登录处理，不影响排盘、起卦
  } finally {
    auth.loaded = true;
  }
}

function applyAuth(data) {
  auth.status = data && data.status === 'success' ? 'success' : 'guest';
  auth.role = data?.role || null;
  auth.username = data?.username || null;
  auth.displayName = data?.display_name || '';
  auth.unlimited = Boolean(data?.unlimited);
}

export async function login(username, password) {
  try {
    const { data } = await http.post('/auth/login', { username, password });
    if (data.status === 'success') {
      await loadAuth();
      return { ok: true };
    }
    return { ok: false, limited: data.status === 'limited', message: data.message || '登录失败' };
  } catch (error) {
    const message = getServerMessage(error?.response?.data) || '登录失败，请稍后再试';
    return { ok: false, message };
  }
}

export async function logout() {
  try {
    await http.post('/auth/logout');
  } catch (error) {
    // 忽略退出请求异常，本地状态仍然清空
  }
  applyAuth(null);
}
