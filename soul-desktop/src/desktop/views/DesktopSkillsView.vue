<template>
  <div class="desktop-page">
    <div class="desktop-panel-strong p-6">
      <div class="desktop-section-title">技能中心</div>
      <div class="mt-3 max-w-3xl text-sm leading-7 text-[var(--desktop-muted)]">
        技能中心保留在信息架构中，但正式能力不进入 Sprint A。本轮只冻结导航位置和页面容器，避免后续再重排产品结构。
      </div>
    </div>

    <div class="grid gap-4 xl:grid-cols-2">
      <div class="desktop-panel-strong p-6">
        <div class="desktop-kicker">Sprint C</div>
        <div class="mt-3 text-lg font-semibold tracking-[-0.03em]">远程实例能力接线</div>
        <div class="mt-3 text-sm leading-7 text-[var(--desktop-muted)]">
          登录云端账号、获取实例上下文、绑定远程工作区，为后续技能安装做上下文准备。
        </div>
      </div>
      <div class="desktop-panel-strong p-6">
        <div class="desktop-kicker">Sprint D</div>
        <div class="mt-3 text-lg font-semibold tracking-[-0.03em]">远程技能中心</div>
        <div class="mt-3 text-sm leading-7 text-[var(--desktop-muted)]">
          安装、启停、卸载远程实例技能，并补充失败诊断、状态反馈和回归测试。
        </div>
      </div>
    </div>
  </div>
</template>
