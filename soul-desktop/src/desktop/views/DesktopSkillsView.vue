<template>
  <div class="desktop-page">
    <!-- 规划路线 -->
    <div class="grid gap-3 sm:grid-cols-2">
      <div class="desktop-panel-strong p-5">
        <div class="desktop-kicker">Sprint C</div>
        <div class="mt-2 text-[15px] font-semibold tracking-[-0.02em]">远程实例能力接线</div>
        <div class="mt-2 text-[13px] leading-6 text-[var(--desktop-muted)]">
          登录云端账号、获取实例上下文、绑定远程工作区，为后续技能安装做上下文准备。
        </div>
      </div>
      <div class="desktop-panel-strong p-5">
        <div class="desktop-kicker">Sprint D</div>
        <div class="mt-2 text-[15px] font-semibold tracking-[-0.02em]">远程技能中心</div>
        <div class="mt-2 text-[13px] leading-6 text-[var(--desktop-muted)]">
          安装、启停、卸载远程实例技能，补充失败诊断、状态反馈和回归测试。
        </div>
      </div>
    </div>

    <!-- 占位说明 -->
    <div class="desktop-panel-muted flex flex-1 flex-col items-center justify-center gap-3 p-8 text-center">
      <div class="text-[32px] opacity-20">⚡</div>
      <div class="text-sm font-medium text-[var(--desktop-muted)]">技能功能即将到来</div>
      <div class="max-w-xs text-xs leading-6 text-[var(--desktop-soft)]">
        当前版本已完成产品架构预留。等 Sprint D 完成后，这里将呈现完整的技能安装与管理界面。
      </div>
    </div>
  </div>
</template>
