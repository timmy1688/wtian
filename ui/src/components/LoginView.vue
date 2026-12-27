<template>
  <div class="page login-page">
    <PageHero title="登录" :subtitle="subtitle" seal="入道" />

    <!-- 已登录 -->
    <section v-if="auth.status === 'success'" class="panel login-card">
      <p class="login-card__who">
        当前已登录：{{ auth.displayName || auth.username }}（{{ roleLabel }}）
      </p>
      <p v-if="auth.role === 'member'" class="login-card__hint">会员登录后 AI 解读不限次数。</p>
      <div class="login-card__actions">
        <router-link v-if="auth.role === 'admin'" :to="{ name: 'Admin' }" class="btn-main login-card__btn">
          进入后台
        </router-link>
        <a-button class="btn-ghost" size="large" @click="handleLogout">退出登录</a-button>
      </div>
    </section>

    <!-- 未登录 -->
    <section v-else class="panel login-card">
      <a-form layout="vertical" :model="form" @finish="handleLogin" class="login-card__form">
        <a-form-item label="账号" name="username" :rules="[{ required: true, message: '请输入账号' }]">
          <a-input
            v-model:value="form.username"
            size="large"
            autocomplete="username"
            placeholder="会员账号或管理员账号"
          />
        </a-form-item>
        <a-form-item label="密码" name="password" :rules="[{ required: true, message: '请输入密码' }]">
          <a-input-password
            v-model:value="form.password"
            size="large"
            autocomplete="current-password"
            placeholder="密码"
          />
        </a-form-item>
        <a-button type="primary" html-type="submit" size="large" block :loading="loggingIn">登录</a-button>
      </a-form>
      <p class="login-card__hint">
        会员账号由管理员开通；登录后 AI 解读不限次数。<br />
        还没有会员账号？请联系管理员，或自愿赞助后获取（详见首页「赞助说明」）。
      </p>
      <p class="login-card__hint login-card__hint--admin">
        管理员同样在此登录，成功后可在顶部进入后台。
      </p>
    </section>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue';
import { message } from 'ant-design-vue';
import { useRoute, useRouter } from 'vue-router';
import { auth, login, logout } from '../composables/useAuth';
import PageHero from './common/PageHero.vue';

const route = useRoute();
const router = useRouter();

const subtitle = '会员登录后 AI 解读不限次数';

const form = reactive({ username: '', password: '' });
const loggingIn = ref(false);

const roleLabel = computed(() => {
  if (auth.role === 'admin') {
    return '管理员';
  }
  return '会员 · 无限次';
});

const handleLogin = async () => {
  loggingIn.value = true;
  try {
    const result = await login(form.username.trim(), form.password);
    if (!result.ok) {
      message.warning(result.message);
      return;
    }
    form.password = '';
    message.success('登录成功');
    const target = typeof route.query.redirect === 'string' ? route.query.redirect : '';
    if (auth.role === 'admin') {
      router.push(target && target.startsWith('/') && !target.startsWith('/login') ? target : { name: 'Admin' });
    } else {
      router.push(target && target.startsWith('/') && !target.startsWith('/login') ? target : { name: 'Home' });
    }
  } finally {
    loggingIn.value = false;
  }
};

const handleLogout = async () => {
  await logout();
  message.success('已退出登录');
};
</script>

<style scoped>
.login-card {
  max-width: 380px;
  margin: 0 auto;
  padding: 32px 28px;
}

.login-card__form {
  margin-bottom: 8px;
}

.login-card__who {
  margin: 0 0 12px;
  text-align: center;
  font-size: 15px;
  color: var(--text);
}

.login-card__hint {
  margin: 16px 0 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-muted);
  text-align: center;
}

.login-card__hint--admin {
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-soft);
}

.login-card__actions {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  margin-top: 20px;
}

.login-card__btn {
  display: inline-flex;
  align-items: center;
  height: 40px;
  padding: 0 20px;
  text-decoration: none;
}
</style>
