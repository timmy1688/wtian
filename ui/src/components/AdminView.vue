<template>
  <div class="page admin-page">
    <PageHero title="后台" subtitle="访问数据、会员与广告位管理" seal="管理" />

    <!-- 未登录 -->
    <section v-if="!isAdmin" class="panel admin-login">
      <template v-if="auth.status === 'success'">
        <p class="admin-login__hint">
          当前已登录为 {{ auth.displayName || auth.username }}（{{ auth.role === 'member' ? '会员' : auth.role }}），
          后台需要使用管理员账号登录。
        </p>
        <a-button class="btn-ghost" size="large" @click="handleLogout">退出当前账号</a-button>
      </template>
      <template v-else>
        <h2 class="admin-login__title">管理员登录</h2>
        <a-form layout="vertical" :model="loginForm" @finish="handleLogin" class="admin-login__form">
          <a-form-item label="账号" name="username" :rules="[{ required: true, message: '请输入账号' }]">
            <a-input v-model:value="loginForm.username" autocomplete="username" placeholder="管理员账号" />
          </a-form-item>
          <a-form-item label="密码" name="password" :rules="[{ required: true, message: '请输入密码' }]">
            <a-input-password v-model:value="loginForm.password" autocomplete="current-password" placeholder="密码" />
          </a-form-item>
          <a-button type="primary" html-type="submit" size="large" block :loading="loggingIn">登录</a-button>
        </a-form>
      </template>
    </section>

    <!-- 已登录：管理员 -->
    <template v-else>
      <div class="admin-bar">
        <div class="admin-bar__who">
          <span class="admin-bar__dot" aria-hidden="true"></span>
          <span>已登录管理员</span>
          <strong class="admin-bar__name">{{ auth.username }}</strong>
        </div>
        <span class="admin-bar__hint">退出请点击页面右上角「退出」</span>
      </div>

      <nav class="admin-nav" aria-label="后台导航">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          type="button"
          class="admin-nav__item"
          :class="{ 'admin-nav__item--active': activeTab === tab.key }"
          :aria-current="activeTab === tab.key ? 'page' : undefined"
          @click="activeTab = tab.key"
        >
          <span class="admin-nav__label">{{ tab.label }}</span>
          <span v-if="tab.count !== null" class="admin-nav__count">{{ tab.count }}</span>
        </button>
      </nav>

      <!-- 访问数据 -->
      <section v-show="activeTab === 'stats'" class="panel admin-panel">
        <div class="section-heading">
          <h2 class="section-heading__title">访问数据</h2>
          <span class="section-heading__hint">今日与近三十日概览</span>
        </div>
        <OpsView endpoint="/admin/stats" :show-head="false" heading="访问数据" />
      </section>

      <!-- 会员管理 -->
      <section v-show="activeTab === 'members'" class="panel admin-panel">
        <div class="section-heading">
          <h2 class="section-heading__title">会员</h2>
          <a-button type="primary" @click="openCreate">新增会员</a-button>
        </div>
        <p class="admin-note">会员登录后 AI 解读不限次数；停用或到期后立即失效。</p>
        <div class="table-wrap">
          <table class="admin-table">
            <thead>
              <tr>
                <th>账号</th>
                <th>显示名</th>
                <th>状态</th>
                <th>到期</th>
                <th>备注</th>
                <th>创建时间</th>
                <th class="admin-table__ops-head">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in members" :key="row.id">
                <td class="admin-table__user">{{ row.username }}</td>
                <td>{{ row.display_name || '—' }}</td>
                <td>
                  <span class="status" :class="memberActive(row) ? 'status--on' : 'status--off'">
                    <i aria-hidden="true"></i>
                    {{ memberActive(row) ? '有效' : (row.enabled ? '已到期' : '已停用') }}
                  </span>
                </td>
                <td>{{ row.expires_at || '长期' }}</td>
                <td class="admin-table__note">{{ row.note || '—' }}</td>
                <td class="admin-table__time">{{ row.created_at }}</td>
                <td class="admin-table__ops">
                  <a-button size="small" class="btn-ghost" @click="openEdit(row)">编辑</a-button>
                  <a-button size="small" class="btn-ghost" @click="toggleMember(row)">
                    {{ row.enabled ? '停用' : '启用' }}
                  </a-button>
                  <a-popconfirm title="确定删除该会员？" ok-text="删除" cancel-text="取消" @confirm="removeMember(row)">
                    <a-button size="small" danger>删除</a-button>
                  </a-popconfirm>
                </td>
              </tr>
              <tr v-if="members.length === 0">
                <td colspan="7" class="admin-table__empty">暂无会员</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 广告位 -->
      <section v-show="activeTab === 'ads'" class="panel admin-panel">
        <div class="section-heading">
          <h2 class="section-heading__title">广告位</h2>
          <a-button class="btn-ghost" @click="loadAds">刷新</a-button>
        </div>
        <p class="admin-note">启用且在起止时间内的广告才会展示；留空起止时间为长期有效。</p>

        <div v-for="ad in ads" :key="ad.slot" class="ad-card">
          <div class="ad-card__head">
            <div class="ad-card__title-row">
              <strong class="ad-card__name">{{ ad.name }}</strong>
              <span class="status" :class="ad.enabled ? 'status--on' : 'status--off'">
                <i aria-hidden="true"></i>{{ ad.enabled ? '已启用' : '未启用' }}
              </span>
            </div>
            <div class="ad-card__meta">
              <code class="ad-card__slot">{{ ad.slot }}</code>
              <span class="ad-card__where">{{ ad.where }}</span>
            </div>
            <div class="ad-card__stats">
              <span class="ad-stat"><b>{{ ad.impressions }}</b> 展示</span>
              <span class="ad-stat"><b>{{ ad.clicks }}</b> 点击</span>
            </div>
          </div>
          <a-form layout="vertical" :model="drafts[ad.slot]" class="ad-card__form" @finish="saveAd(ad.slot)">
            <div class="ad-card__row">
              <a-form-item label="标题">
                <a-input v-model:value="drafts[ad.slot].title" :maxlength="128" placeholder="标题（可选）" />
              </a-form-item>
              <a-form-item label="启用">
                <a-switch v-model:checked="drafts[ad.slot].enabled" />
              </a-form-item>
            </div>
            <a-form-item label="内容">
              <a-textarea v-model:value="drafts[ad.slot].content" :rows="2" :maxlength="500" placeholder="一句话说明（可选）" />
            </a-form-item>
            <div class="ad-card__row ad-card__row--three">
              <a-form-item label="图片地址">
                <a-input v-model:value="drafts[ad.slot].image_url" :maxlength="500" placeholder="https://...（可选）" />
              </a-form-item>
              <a-form-item label="链接地址">
                <a-input v-model:value="drafts[ad.slot].link_url" :maxlength="500" placeholder="https://...（可选）" />
              </a-form-item>
              <a-form-item label="起止时间">
                <div class="ad-card__dates">
                  <a-input v-model:value="drafts[ad.slot].starts_at" placeholder="开始 YYYY-MM-DD" />
                  <a-input v-model:value="drafts[ad.slot].ends_at" placeholder="结束 YYYY-MM-DD" />
                </div>
              </a-form-item>
            </div>
            <div class="ad-card__foot">
              <span class="ad-card__updated">
                {{ ad.updated_at ? `上次保存 ${ad.updated_at}${ad.updated_by ? ` · ${ad.updated_by}` : ''}` : '尚未配置' }}
              </span>
              <a-button type="primary" html-type="submit" :loading="savingSlot === ad.slot">保存</a-button>
            </div>
          </a-form>
        </div>
      </section>
    </template>

    <!-- 会员编辑弹窗 -->
    <a-modal
      v-model:open="memberModal.open"
      :title="memberModal.editing ? '编辑会员' : '新增会员'"
      :confirm-loading="memberModal.saving"
      ok-text="保存"
      cancel-text="取消"
      @ok="submitMember"
    >
      <a-form ref="memberFormRef" layout="vertical" :model="memberForm" :rules="memberRules" class="member-form">
        <a-form-item label="账号" name="username">
          <a-input v-model:value="memberForm.username" :disabled="memberModal.editing" :maxlength="32" placeholder="3-32 位字母、数字或 _ . -" />
        </a-form-item>
        <a-form-item :label="memberModal.editing ? '重置密码（留空不改）' : '密码'" name="password">
          <a-input-password v-model:value="memberForm.password" autocomplete="new-password" placeholder="至少 6 位" />
        </a-form-item>
        <a-form-item label="显示名" name="display_name">
          <a-input v-model:value="memberForm.display_name" :maxlength="64" placeholder="可选" />
        </a-form-item>
        <a-form-item label="到期时间" name="expires_at">
          <a-input v-model:value="memberForm.expires_at" placeholder="YYYY-MM-DD，留空为长期" />
        </a-form-item>
        <a-form-item label="备注" name="note">
          <a-input v-model:value="memberForm.note" :maxlength="255" placeholder="可选" />
        </a-form-item>
        <a-form-item v-if="memberModal.editing" label="启用" name="enabled">
          <a-switch v-model:checked="memberForm.enabled" />
        </a-form-item>
      </a-form>
    </a-modal>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue';
import { message } from 'ant-design-vue';
import dayjs from 'dayjs';
import http, { getServerMessage } from '../api/request';
import { auth, loadAuth, login, logout } from '../composables/useAuth';
import OpsView from './OpsView.vue';
import PageHero from './common/PageHero.vue';

const activeTab = ref('stats');

const isAdmin = computed(() => auth.status === 'success' && auth.role === 'admin');

/* ---------- 登录 ---------- */
const loginForm = reactive({ username: '', password: '' });
const loggingIn = ref(false);

const handleLogin = async () => {
  loggingIn.value = true;
  try {
    const result = await login(loginForm.username.trim(), loginForm.password);
    if (!result.ok) {
      message.warning(result.message);
      return;
    }
    loginForm.password = '';
    if (auth.role !== 'admin') {
      message.info('该账号不是管理员账号');
    }
  } finally {
    loggingIn.value = false;
  }
};

const handleLogout = async () => {
  await logout();
  message.success('已退出');
};

/* ---------- 自动加载 ---------- */
onMounted(async () => {
  if (!auth.loaded) {
    await loadAuth();
  }
  if (isAdmin.value) {
    await Promise.all([loadMembers(), loadAds()]);
  }
});

watch(isAdmin, (admin) => {
  if (admin) {
    loadMembers();
    loadAds();
  }
});

/* ---------- 会员 ---------- */
const members = ref([]);

const tabs = computed(() => [
  { key: 'stats', label: '访问数据', count: null },
  { key: 'members', label: '会员管理', count: members.value.length },
  { key: 'ads', label: '广告位', count: ads.value.length },
]);

const memberActive = (row) => {
  if (!row.enabled) {
    return false;
  }
  if (!row.expires_at) {
    return true;
  }
  return dayjs(row.expires_at).isAfter(dayjs());
};

const loadMembers = async () => {
  try {
    const { data } = await http.get('/admin/members');
    if (data.status === 'success') {
      members.value = data.members;
    } else {
      message.error(data.message || '读取会员失败');
    }
  } catch (error) {
    message.error(getServerMessage(error?.response?.data) || '读取会员失败');
  }
};

const memberModal = reactive({ open: false, editing: false, saving: false, id: null });
const memberForm = reactive({
  username: '', password: '', display_name: '', expires_at: '', note: '', enabled: true,
});
const memberFormRef = ref(null);

const memberRules = computed(() => ({
  username: memberModal.editing ? [] : [
    { required: true, message: '请输入账号' },
    { pattern: /^[a-zA-Z0-9_.-]{3,32}$/, message: '3-32 位字母、数字或 _ . -' },
  ],
  password: [
    {
      validator: (_, value) => {
        if (memberModal.editing && !value) {
          return Promise.resolve();
        }
        if (!value || value.length < 6) {
          return Promise.reject(new Error('密码至少 6 位'));
        }
        return Promise.resolve();
      },
    },
  ],
}));

const resetMemberForm = () => {
  Object.assign(memberForm, {
    username: '', password: '', display_name: '', expires_at: '', note: '', enabled: true,
  });
};

const openCreate = () => {
  resetMemberForm();
  Object.assign(memberModal, { open: true, editing: false, id: null });
};

const openEdit = (row) => {
  Object.assign(memberForm, {
    username: row.username,
    password: '',
    display_name: row.display_name || '',
    expires_at: row.expires_at ? row.expires_at.slice(0, 10) : '',
    note: row.note || '',
    enabled: row.enabled,
  });
  Object.assign(memberModal, { open: true, editing: true, id: row.id });
};

const submitMember = async () => {
  try {
    await memberFormRef.value?.validate();
  } catch (error) {
    return;
  }
  const payload = {
    display_name: memberForm.display_name.trim(),
    expires_at: memberForm.expires_at.trim() || null,
    note: memberForm.note.trim(),
    enabled: memberForm.enabled,
  };
  if (memberForm.password) {
    payload.password = memberForm.password;
  }
  memberModal.saving = true;
  try {
    let data;
    if (memberModal.editing) {
      ({ data } = await http.patch(`/admin/members/${memberModal.id}`, payload));
    } else {
      payload.username = memberForm.username.trim();
      ({ data } = await http.post('/admin/members', payload));
    }
    if (data.status === 'success') {
      message.success('已保存');
      memberModal.open = false;
      await loadMembers();
    } else {
      message.error(data.message || getServerMessage(data) || '保存失败');
    }
  } catch (error) {
    message.error(getServerMessage(error?.response?.data) || '保存失败');
  } finally {
    memberModal.saving = false;
  }
};

const toggleMember = async (row) => {
  try {
    const { data } = await http.patch(`/admin/members/${row.id}`, { enabled: !row.enabled });
    if (data.status === 'success') {
      await loadMembers();
    } else {
      message.error(data.message || '操作失败');
    }
  } catch (error) {
    message.error('操作失败');
  }
};

const removeMember = async (row) => {
  try {
    const { data } = await http.delete(`/admin/members/${row.id}`);
    if (data.status === 'success') {
      message.success('已删除');
      await loadMembers();
    } else {
      message.error(data.message || '删除失败');
    }
  } catch (error) {
    message.error('删除失败');
  }
};

/* ---------- 广告位 ---------- */
const ads = ref([]);
const drafts = reactive({});
const savingSlot = ref('');

const syncDrafts = (list) => {
  list.forEach((ad) => {
    drafts[ad.slot] = {
      title: ad.title || '',
      content: ad.content || '',
      image_url: ad.image_url || '',
      link_url: ad.link_url || '',
      enabled: Boolean(ad.enabled),
      starts_at: ad.starts_at ? ad.starts_at.slice(0, 10) : '',
      ends_at: ad.ends_at ? ad.ends_at.slice(0, 10) : '',
    };
  });
};

const loadAds = async () => {
  try {
    const { data } = await http.get('/admin/ads');
    if (data.status === 'success') {
      ads.value = data.ads;
      syncDrafts(data.ads);
    } else {
      message.error(data.message || '读取广告位失败');
    }
  } catch (error) {
    message.error(getServerMessage(error?.response?.data) || '读取广告位失败');
  }
};

const saveAd = async (slot) => {
  const draft = drafts[slot];
  if (!draft) {
    return;
  }
  savingSlot.value = slot;
  try {
    const { data } = await http.put(`/admin/ads/${slot}`, {
      title: draft.title.trim(),
      content: draft.content.trim(),
      image_url: draft.image_url.trim(),
      link_url: draft.link_url.trim(),
      enabled: draft.enabled,
      starts_at: draft.starts_at.trim() || null,
      ends_at: draft.ends_at.trim() || null,
    });
    if (data.status === 'success') {
      message.success('已保存');
      await loadAds();
    } else {
      message.error(data.message || '保存失败');
    }
  } catch (error) {
    message.error(getServerMessage(error?.response?.data) || '保存失败');
  } finally {
    savingSlot.value = '';
  }
};
</script>

<style scoped>
.admin-login {
  max-width: 380px;
  margin: 0 auto;
  padding: 32px 28px;
  text-align: center;
}

.admin-login__title {
  margin: 0 0 24px;
  font-family: var(--font-serif);
  font-size: 20px;
  letter-spacing: 4px;
}

.admin-login__hint {
  margin: 0 0 20px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-muted);
}

.admin-login__form {
  text-align: left;
}

/* 管理员身份条 */
.admin-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 16px;
  margin-bottom: 18px;
  padding: 10px 16px;
  border: 1px solid var(--line-soft);
  border-radius: var(--radius);
  background: var(--surface);
  font-size: 13px;
  color: var(--text-muted);
}

.admin-bar__who {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.admin-bar__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
}

.admin-bar__name {
  color: var(--text);
  font-weight: 500;
  letter-spacing: 1px;
}

.admin-bar__hint {
  font-size: 12px;
  color: var(--text-soft);
}

/* 分段导航 */
.admin-nav {
  display: flex;
  gap: 4px;
  margin-bottom: 24px;
  border-bottom: 1px solid var(--line-soft);
}

.admin-nav__item {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 12px 20px 14px;
  border: none;
  background: transparent;
  font-family: var(--font-serif);
  font-size: 15px;
  letter-spacing: 3px;
  color: var(--text-muted);
  cursor: pointer;
  transition: color 0.3s var(--ease);
}

.admin-nav__item:hover {
  color: var(--text);
}

.admin-nav__item--active {
  color: var(--text);
}

.admin-nav__item::after {
  content: '';
  position: absolute;
  left: 16px;
  right: 16px;
  bottom: -1px;
  height: 2px;
  background: var(--accent);
  transform: scaleX(0);
  transition: transform 0.3s var(--ease);
}

.admin-nav__item--active::after {
  transform: scaleX(1);
}

.admin-nav__count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 9px;
  background: var(--accent-soft);
  font-family: var(--font-sans);
  font-size: 11px;
  letter-spacing: 0;
  color: var(--accent);
}

.admin-panel {
  padding: 32px 36px;
}

.admin-panel .section-heading {
  margin-bottom: 22px;
}

.admin-note {
  margin: 0 0 18px;
  font-size: 13px;
  color: var(--text-muted);
}

/* 状态圆点 */
.status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-muted);
  white-space: nowrap;
}

.status i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--text-muted);
}

.status--on {
  color: var(--accent);
}

.status--on i {
  background: var(--accent);
}

.status--off {
  color: var(--text-muted);
}

/* 会员表格 */
.table-wrap {
  overflow-x: auto;
  border: 1px solid var(--line-soft);
  border-radius: var(--radius);
}

.admin-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.admin-table th,
.admin-table td {
  padding: 12px 14px;
  text-align: left;
  white-space: nowrap;
  border-bottom: 1px solid var(--line-soft);
}

.admin-table tbody tr:last-child td {
  border-bottom: none;
}

.admin-table tbody tr {
  transition: background 0.2s var(--ease);
}

.admin-table tbody tr:hover {
  background: rgba(236, 230, 218, 0.025);
}

.admin-table th {
  font-size: 12px;
  font-weight: 500;
  letter-spacing: 2px;
  color: var(--text-muted);
  background: rgba(236, 230, 218, 0.02);
}

.admin-table__user {
  color: var(--text);
  font-weight: 500;
}

.admin-table__time {
  font-size: 12px;
  color: var(--text-muted);
}

.admin-table__note {
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--text-soft);
}

.admin-table__ops-head {
  width: 1%;
}

.admin-table__ops {
  display: flex;
  gap: 6px;
}

.admin-table__empty {
  text-align: center;
  color: var(--text-muted);
  padding: 32px 0;
}

/* 广告位卡片 */
.ad-card {
  margin-bottom: 18px;
  padding: 20px 22px;
  border: 1px solid var(--line-soft);
  border-radius: var(--radius);
  background: var(--surface-deep);
  transition: border-color 0.3s var(--ease);
}

.ad-card:hover {
  border-color: var(--line);
}

.ad-card:last-child {
  margin-bottom: 0;
}

.ad-card__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 20px;
  padding-bottom: 14px;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--line-soft);
}

.ad-card__title-row {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

.ad-card__name {
  font-family: var(--font-serif);
  font-size: 16px;
  letter-spacing: 2px;
}

.ad-card__meta {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--text-muted);
}

.ad-card__slot {
  padding: 1px 6px;
  border-radius: 2px;
  background: var(--accent-soft);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  color: var(--accent);
}

.ad-card__stats {
  display: inline-flex;
  gap: 16px;
  font-size: 12px;
  color: var(--text-muted);
}

.ad-stat b {
  margin-right: 2px;
  font-weight: 500;
  color: var(--text);
}

.ad-card__row {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 12px;
}

.ad-card__row--three {
  grid-template-columns: 1fr 1fr 1.2fr;
}

.ad-card__dates {
  display: flex;
  gap: 8px;
}

.ad-card__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--line-soft);
}

.ad-card__updated {
  font-size: 12px;
  color: var(--text-muted);
}

.member-form {
  padding-top: 8px;
}

@media (max-width: 768px) {
  .admin-panel {
    padding: 24px 18px;
  }

  .admin-nav__item {
    padding: 10px 12px 12px;
    font-size: 14px;
    letter-spacing: 2px;
  }

  .admin-bar__hint {
    display: none;
  }

  .ad-card {
    padding: 16px;
  }

  .ad-card__row,
  .ad-card__row--three {
    grid-template-columns: 1fr;
  }
}
</style>
