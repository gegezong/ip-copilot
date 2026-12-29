﻿<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">系统设置</h1>
        <p class="page-subtitle">
          统一管理字段字典、流程阶段与预警规则。左侧目录可快速定位，修改即时生效。
        </p>
      </div>
      <span class="page-meta">
        <AppIcon name="settings" :size="15" />
        {{ tocItems.length }} 个配置项
      </span>
    </section>

    <div v-if="loading" class="state-panel" role="status" aria-live="polite">
      正在加载…
    </div>
    <div v-else-if="error" class="state-panel" role="alert">
      <span>设置加载失败</span>
      <button class="btn btn-ghost btn-small" type="button" @click="load">
        重试
      </button>
    </div>
    <div v-else-if="!settings" class="state-panel" role="status">
      暂无设置数据
    </div>

    <template v-else>
      <div class="settings-layout">
        <!-- 目录导航 -->
        <aside class="settings-toc" aria-label="设置目录">
          <nav class="toc-nav">
            <div
              v-for="group in tocGroups"
              :key="group.label"
              class="toc-group"
            >
              <div class="toc-group-label">{{ group.label }}</div>
              <a
                v-for="item in group.items"
                :key="item.id"
                class="toc-link"
                :class="{ active: activeSection === item.id }"
                :href="`#${item.id}`"
                @click.prevent="jumpTo(item.id)"
              >
                <AppIcon :name="item.icon" :size="15" />
                <span>{{ item.title }}</span>
              </a>
            </div>
          </nav>
          <div class="toc-foot">共 {{ tocItems.length }} 个配置区块</div>
        </aside>

        <!-- 内容区 -->
        <div class="settings-main">
          <!-- 字段字典：字段取值字典 + 专利案件列表字段统一入口 -->
          <section id="sec-dict" class="card setting-card">
            <div class="card-head">
              <div class="card-heading">
                <span class="card-badge">
                  <AppIcon name="list" :size="17" />
                </span>
                <div>
                  <h2 class="card-title">字段字典</h2>
                  <p class="card-subtitle">
                    统一管理字段取值、流程阶段与专利案件列表字段；重命名会自动同步已有案件数据。
                  </p>
                </div>
              </div>
              <span class="tag tag-beige">
                {{
                  dictTab === "columns"
                    ? `${columnRows.length} 列`
                    : `${dictTab === "company" ? companyRows.length : dictRows.length} 项`
                }}
              </span>
            </div>

            <div class="seg-tabs" role="tablist">
              <button
                v-for="tab in dictTabs"
                :key="tab.key"
                class="seg-tab"
                :class="{ active: dictTab === tab.key }"
                type="button"
                role="tab"
                :aria-selected="dictTab === tab.key"
                @click="switchDictTab(tab.key)"
              >
                <AppIcon v-if="tab.icon" :name="tab.icon" :size="13" />
                {{ tab.label }}
              </button>
            </div>

            <div class="row-toolbar">
              <button
                v-if="dictTab !== 'owners'"
                class="btn btn-soft btn-small"
                type="button"
                @click="
                  dictTab === 'columns'
                    ? openFieldDialog()
                    : dictTab === 'stage'
                      ? addStageRow()
                      : addDictRow()
                "
              >
                <AppIcon name="plus" :size="13" />
                {{
                  dictTab === "columns"
                    ? "创建字段"
                    : dictTab === "stage"
                      ? "新增阶段"
                      : addButtonLabel
                }}
              </button>
              <span
                v-if="dictTab === 'stage'"
                class="tag tag-beige"
                >{{ stageRows.length }} 个阶段</span
              >
              <span class="row-note">{{ dictNote }}</span>
            </div>

            <!-- 列表字段：概览筛选 + 分组折叠 + 双列紧凑卡片，保留全部编辑能力 -->
            <template v-if="dictTab === 'columns'">
              <div class="column-overview">
                <div class="column-stats">
                  <span class="col-stat">
                    <strong>{{ columnStats.total }}</strong> 个字段
                  </span>
                  <span class="col-stat-dot" aria-hidden="true"></span>
                  <span class="col-stat used">
                    <strong>{{ columnStats.visible }}</strong> 显示中
                  </span>
                  <span class="col-stat-dot" aria-hidden="true"></span>
                  <span class="col-stat">
                    <strong>{{ columnStats.hidden }}</strong> 已隐藏
                  </span>
                  <span v-if="columnStats.custom" class="col-stat-dot" aria-hidden="true"></span>
                  <span v-if="columnStats.custom" class="col-stat custom">
                    <strong>{{ columnStats.custom }}</strong> 自定义
                  </span>
                </div>
                <div class="column-tools">
                  <div class="column-filters" role="group" aria-label="字段状态筛选">
                    <button
                      v-for="item in columnFilterOptions"
                      :key="item.key"
                      class="col-filter"
                      :class="{ active: columnFilter === item.key }"
                      type="button"
                      @click="columnFilter = item.key"
                    >
                      {{ item.label }}
                    </button>
                  </div>
                  <el-input
                    v-model="columnSearch"
                    size="small"
                    class="column-search"
                    placeholder="搜索字段名"
                    clearable
                  >
                    <template #prefix>
                      <AppIcon name="search" :size="13" />
                    </template>
                  </el-input>
                </div>
              </div>

              <div
                v-for="group in columnGroups"
                :key="group.key"
                class="column-group"
              >
                <button
                  class="column-group-head"
                  type="button"
                  :aria-expanded="!columnGroupCollapsed[group.key]"
                  @click="columnGroupCollapsed[group.key] = !columnGroupCollapsed[group.key]"
                >
                  <AppIcon
                    name="chevron-down"
                    :size="14"
                    class="group-chevron"
                    :class="{ collapsed: columnGroupCollapsed[group.key] }"
                  />
                  <span class="group-title">{{ group.title }}</span>
                  <span class="group-count">{{ group.entries.length }}</span>
                  <span class="group-hint">{{ group.hint }}</span>
                </button>
                <div v-if="!columnGroupCollapsed[group.key]" class="column-grid">
                  <div
                    v-for="entry in group.entries"
                    :key="entry.row.key || `new-${entry.index}`"
                    class="column-tile"
                    :class="{
                      'is-hidden': !entry.row.visible,
                      'is-custom': !entry.row.builtin,
                    }"
                  >
                    <span class="opt-index">{{ String(entry.index + 1).padStart(2, "0") }}</span>
                    <span
                      class="field-swatch"
                      :class="columnSwatchClass(entry.row)"
                      :title="entry.row.fixed ? '固定首列' : entry.row.builtin ? '内置字段' : '自定义字段'"
                    >
                      <AppIcon
                        :name="columnSwatchIcon(entry.row)"
                        :size="entry.row.fixed ? 14 : 12"
                        :stroke-width="entry.row.fixed ? 2.1 : 1.7"
                      />
                    </span>
                    <el-input
                      v-model="entry.row.label"
                      size="small"
                      class="col-label"
                      placeholder="字段显示名称"
                      maxlength="32"
                    />
                    <span
                      class="col-status"
                      :class="entry.row.visible ? 'is-on' : 'is-off'"
                    >
                      {{ entry.row.visible ? "显示中" : "已隐藏" }}
                    </span>
                    <el-switch
                      v-model="entry.row.visible"
                      size="small"
                      :disabled="entry.row.fixed"
                    />
                    <div class="stage-move">
                      <button
                        class="icon-action"
                        type="button"
                        :disabled="entry.index === 0"
                        title="上移"
                        @click="moveColumn(entry.index, -1)"
                      >
                        <AppIcon
                          name="chevron-down"
                          :size="14"
                          :stroke-width="2.6"
                          class="flip"
                        />
                      </button>
                      <button
                        class="icon-action"
                        type="button"
                        :disabled="entry.index === columnRows.length - 1"
                        title="下移"
                        @click="moveColumn(entry.index, 1)"
                      >
                        <AppIcon name="chevron-down" :size="14" :stroke-width="2.6" />
                      </button>
                    </div>
                    <button
                      v-if="!entry.row.builtin"
                      class="icon-action"
                      type="button"
                      title="删除自定义字段"
                      @click="removeColumnRow(entry.index)"
                    >
                      <AppIcon name="trash" :size="13" />
                    </button>
                  </div>
                  <div v-if="!group.entries.length" class="column-empty">
                    {{ columnSearch || columnFilter !== "all" ? "没有符合条件的字段" : "暂无字段" }}
                  </div>
                </div>
              </div>
              <div v-if="!columnRows.length" class="opt-empty">
                暂无列表字段，点击「创建字段」新增。
              </div>
            </template>

            <!-- 全部公司：一级公司 + 二级公司（申请中心） -->
            <template v-else-if="dictTab === 'company'">
              <ul class="company-list">
                <li
                  v-for="(company, index) in companyRows"
                  :key="company.key"
                  class="company-group"
                >
                  <div class="opt-row company-row">
                    <span class="opt-index">{{ index + 1 }}</span>
                    <el-input
                      v-model="company.name"
                      size="small"
                      class="opt-name"
                      placeholder="一级公司名称"
                      maxlength="64"
                      @focus="rememberCompanyName(company)"
                      @change="onCompanyRenamed(company)"
                    />
                    <span class="opt-usage child-count"
                      >{{ childrenOf(company).length }} 个二级公司</span
                    >
                    <span
                      class="opt-usage"
                      :class="{ used: company.usage_count > 0 }"
                    >
                      {{
                        company.usage_count > 0
                          ? `${company.usage_count} 件在用`
                          : "未被使用"
                      }}
                    </span>
                    <el-switch v-model="company.enabled" size="small" />
                    <button
                      class="btn btn-ghost btn-tiny"
                      type="button"
                      @click="addCenter(company)"
                    >
                      <AppIcon name="plus" :size="12" />
                      二级公司
                    </button>
                    <button
                      class="icon-action"
                      type="button"
                      :disabled="
                        company.usage_count > 0 ||
                        childrenOf(company).length > 0
                      "
                      :title="
                        company.usage_count > 0
                          ? '仍被案件引用，无法删除'
                          : childrenOf(company).length > 0
                            ? '请先删除其二级公司'
                            : '删除公司'
                      "
                      @click="removeCompany(index)"
                    >
                      <AppIcon name="trash" :size="14" />
                    </button>
                  </div>
                  <ul v-if="childrenOf(company).length" class="center-list">
                    <li
                      v-for="child in childrenOf(company)"
                      :key="child.key"
                      class="opt-row center-row"
                    >
                      <span class="opt-index child-index">└</span>
                      <el-input
                        v-model="child.name"
                        size="small"
                        class="opt-name"
                        placeholder="二级公司名称，如 AT"
                        maxlength="64"
                      />
                      <span
                        class="opt-usage"
                        :class="{ used: child.usage_count > 0 }"
                      >
                        {{
                          child.usage_count > 0
                            ? `${child.usage_count} 件在用`
                            : "未被使用"
                        }}
                      </span>
                      <el-switch v-model="child.enabled" size="small" />
                      <button
                        class="icon-action"
                        type="button"
                        :disabled="child.usage_count > 0"
                        :title="
                          child.usage_count > 0
                            ? '仍被案件引用，无法删除'
                            : '删除二级公司'
                        "
                        @click="removeCenter(child)"
                      >
                        <AppIcon name="trash" :size="14" />
                      </button>
                    </li>
                  </ul>
                  <div v-else class="center-empty">
                    暂无二级公司，点击「二级公司」添加。
                  </div>
                </li>
                <li v-if="!companyRows.length" class="opt-empty">
                  暂无公司，点击「新增公司」添加。
                </li>
              </ul>

              <div v-if="orphanCenters.length" class="orphan-block">
                <div class="orphan-title">
                  未归属的二级公司（导入产生，请选择所属一级公司）
                </div>
                <div
                  v-for="child in orphanCenters"
                  :key="child.key"
                  class="opt-row center-row"
                >
                  <el-input
                    v-model="child.name"
                    size="small"
                    class="opt-name"
                    maxlength="64"
                  />
                  <el-select
                    v-model="child.parent_name"
                    size="small"
                    class="orphan-select"
                    placeholder="选择一级公司"
                  >
                    <el-option
                      v-for="company in companyRows"
                      :key="company.key"
                      :label="company.name"
                      :value="company.name"
                    />
                  </el-select>
                  <span
                    class="opt-usage"
                    :class="{ used: child.usage_count > 0 }"
                  >
                    {{
                      child.usage_count > 0
                        ? `${child.usage_count} 件在用`
                        : "未被使用"
                    }}
                  </span>
                  <el-switch v-model="child.enabled" size="small" />
                  <button
                    class="icon-action"
                    type="button"
                    :disabled="child.usage_count > 0"
                    :title="
                      child.usage_count > 0
                        ? '仍被案件引用，无法删除'
                        : '删除二级公司'
                    "
                    @click="removeCenter(child)"
                  >
                    <AppIcon name="trash" :size="14" />
                  </button>
                </div>
              </div>
            </template>

            <!-- 流程阶段：原独立卡片并入，含排序 / 说明 / 流转规则 -->
            <template v-else-if="dictTab === 'stage'">
              <ul class="opt-list stage-list">
                <li
                  v-for="(row, index) in stageRows"
                  :key="row.key"
                  class="opt-row stage-row"
                >
                  <span class="opt-index">{{ index + 1 }}</span>
                  <div class="stage-move">
                    <button
                      class="icon-action"
                      type="button"
                      :disabled="index === 0"
                      title="上移"
                      @click="moveStage(index, -1)"
                    >
                      <AppIcon
                        name="chevron-down"
                        :size="15"
                        :stroke-width="2.6"
                        class="flip"
                      />
                    </button>
                    <button
                      class="icon-action"
                      type="button"
                      :disabled="index === stageRows.length - 1"
                      title="下移"
                      @click="moveStage(index, 1)"
                    >
                      <AppIcon
                        name="chevron-down"
                        :size="15"
                        :stroke-width="2.6"
                      />
                    </button>
                  </div>
                  <el-input
                    v-model="row.name"
                    size="small"
                    class="opt-name"
                    placeholder="阶段名称"
                    maxlength="64"
                  />
                  <el-input
                    v-model="row.hint"
                    size="small"
                    class="stage-hint"
                    placeholder="阶段说明（展示在流程看板）"
                    maxlength="128"
                  />
                  <span class="opt-usage" :class="{ used: row.usage_count > 0 }">
                    {{
                      row.usage_count > 0
                        ? `${row.usage_count} 件在用`
                        : "未被使用"
                    }}
                  </span>
                  <el-switch v-model="row.enabled" size="small" />
                  <button
                    class="icon-action"
                    type="button"
                    :disabled="row.usage_count > 0 || isProtectedStage(row.name)"
                    :title="
                      isProtectedStage(row.name)
                        ? '系统保留阶段，无法删除'
                        : row.usage_count > 0
                          ? '仍被案件引用，无法删除'
                          : '删除阶段'
                    "
                    @click="removeStageRow(index)"
                  >
                    <AppIcon name="trash" :size="14" />
                  </button>
                </li>
              </ul>

              <div class="rule-bar">
                <label class="rule-item">
                  <span class="rule-text">
                    <strong>允许阶段回退</strong>
                    <em>关闭后不能退回上一阶段</em>
                  </span>
                  <el-switch v-model="policyForm.allow_back" size="small" />
                </label>
                <label class="rule-item">
                  <span class="rule-text">
                    <strong>变更必须填写说明</strong>
                    <em>每次流转都要填写说明</em>
                  </span>
                  <el-switch v-model="policyForm.require_note" size="small" />
                </label>
              </div>
            </template>

            <!-- 负责人：来自团队成员名单，仅查看，在人员管理中维护 -->
            <template v-else-if="dictTab === 'owners'">
              <div v-if="ownersLoading && !ownersLoadedOnce" class="opt-empty">
                正在加载负责人名单…
              </div>
              <template v-else>
                <div class="owner-panel">
                  <div class="owner-chips">
                    <span
                      v-for="name in ownerNames"
                      :key="name"
                      class="owner-chip"
                    >
                      <AppIcon name="user" :size="13" />
                      {{ name }}
                    </span>
                    <span v-if="!ownerNames.length" class="opt-empty">
                      暂无启用的团队成员，请先在人员管理中添加成员。
                    </span>
                  </div>
                  <button
                    class="btn btn-soft btn-small"
                    type="button"
                    @click="router.push('/team')"
                  >
                    <AppIcon name="team" :size="13" />
                    前往人员管理维护
                  </button>
                </div>
              </template>
            </template>

            <!-- 产权类别 / 法律状态 / 代理公司：平铺列表 -->
            <ul
              v-else
              class="opt-list"
              :class="{ 'two-col': dictTab === 'legal_status' }"
            >
              <li
                v-for="(row, index) in dictRows"
                :key="row.key"
                class="opt-row"
              >
                <span class="opt-index">{{ index + 1 }}</span>
                <el-color-picker
                  v-if="dictTab === 'ip_type'"
                  v-model="row.color"
                  size="small"
                  :teleported="false"
                />
                <el-input
                  v-model="row.name"
                  size="small"
                  class="opt-name"
                  placeholder="选项名称"
                  maxlength="64"
                />
                <span class="opt-usage" :class="{ used: row.usage_count > 0 }">
                  {{
                    row.usage_count > 0
                      ? `${row.usage_count} 件在用`
                      : "未被使用"
                  }}
                </span>
                <el-switch v-model="row.enabled" size="small" />
                <button
                  class="icon-action"
                  type="button"
                  :disabled="row.usage_count > 0"
                  :title="
                    row.usage_count > 0 ? '仍被案件引用，无法删除' : '删除选项'
                  "
                  @click="removeDictRow(index)"
                >
                  <AppIcon name="trash" :size="14" />
                </button>
              </li>
              <li v-if="!dictRows.length" class="opt-empty">
                暂无选项，点击「{{ addButtonLabel }}」添加。
              </li>
            </ul>

            <div v-if="dictTab !== 'owners'" class="card-actions">
              <template v-if="dictTab === 'columns'">
                <button
                  class="btn btn-primary btn-small"
                  type="button"
                  :disabled="columnsSaving || !columnsDirty"
                  @click="saveColumns"
                >
                  {{ columnsSaving ? "保存中…" : "保存列表字段" }}
                </button>
                <button
                  class="btn btn-ghost btn-small"
                  type="button"
                  :disabled="columnsSaving"
                  @click="resetColumns"
                >
                  还原
                </button>
              </template>
              <template v-else-if="dictTab === 'stage'">
                <button
                  class="btn btn-primary btn-small"
                  type="button"
                  :disabled="stageSaving || !stageCardDirty"
                  @click="saveStages"
                >
                  {{ stageSaving ? "保存中…" : "保存流程设置" }}
                </button>
                <button
                  class="btn btn-ghost btn-small"
                  type="button"
                  :disabled="stageSaving"
                  @click="resetStages"
                >
                  还原
                </button>
              </template>
              <template v-else>
                <button
                  class="btn btn-primary btn-small"
                  type="button"
                  :disabled="dictSaving || !dictDirty"
                  @click="saveDict"
                >
                  {{ dictSaving ? "保存中…" : "保存字段字典" }}
                </button>
                <button
                  class="btn btn-ghost btn-small"
                  type="button"
                  :disabled="dictSaving"
                  @click="resetDict"
                >
                  还原
                </button>
              </template>
            </div>
          </section>

          <!-- 流程模板管理 -->
          <section id="sec-template" class="card setting-card">
            <div class="card-head">
              <div class="card-heading">
                <span class="card-badge">
                  <AppIcon name="grid" :size="17" />
                </span>
                <div>
                  <h2 class="card-title">流程模板</h2>
                  <p class="card-subtitle">
                    命名的阶段序列，可指定给专利生命周期；新建案件时选择模板，详情页将按模板展示流程。
                  </p>
                </div>
              </div>
              <div class="tpl-head-side">
                <span class="tag tag-beige">{{ templates.length + 1 }} 套</span>
                <button
                  class="btn btn-soft btn-small"
                  type="button"
                  @click="openTemplateDialog()"
                >
                  <AppIcon name="plus" :size="13" />
                  新建模板
                </button>
              </div>
            </div>

            <ul class="tpl-list">
              <li class="tpl-default">
                <div class="tpl-default-main">
                  <div class="tpl-default-title">
                    <span class="tpl-default-pin">
                      <AppIcon name="lock" :size="12" />
                    </span>
                    <span class="tpl-name">系统默认流程</span>
                    <span class="opt-usage">系统内置</span>
                  </div>
                  <p class="tpl-desc">
                    未选择流程模板的案件按此阶段序列流转，不可编辑或删除。
                  </p>
                </div>
                <div class="tpl-chips">
                  <span
                    v-for="stage in systemStages"
                    :key="stage"
                    class="tpl-chip"
                    >{{ stage }}</span
                  >
                </div>
              </li>
              <li v-for="tpl in templates" :key="tpl.id" class="tpl-card">
                <div class="tpl-card-head">
                  <div class="tpl-name">
                    {{ tpl.name }}
                    <span
                      class="opt-usage"
                      :class="{ used: tpl.usage_count > 0 }"
                    >
                      {{
                        tpl.usage_count > 0
                          ? `${tpl.usage_count} 件在用`
                          : "未被使用"
                      }}
                    </span>
                  </div>
                  <div class="tpl-actions">
                    <button
                      class="btn btn-ghost btn-small"
                      type="button"
                      @click="openTemplateDialog(tpl)"
                    >
                      编辑
                    </button>
                    <button
                      class="btn btn-danger-ghost btn-small"
                      type="button"
                      :disabled="tpl.usage_count > 0"
                      :title="
                        tpl.usage_count > 0
                          ? '仍被案件使用，无法删除'
                          : '删除模板'
                      "
                      @click="removeTemplate(tpl)"
                    >
                      删除
                    </button>
                  </div>
                </div>
                <div class="tpl-card-body">
                  <div v-if="tpl.description" class="tpl-desc">
                    {{ tpl.description }}
                  </div>
                  <ol class="tpl-steps">
                    <li
                      v-for="(stage, index) in tpl.stages"
                      :key="stage"
                      class="tpl-step"
                    >
                      <span class="tpl-step-dot">{{ index + 1 }}</span>
                      <span class="tpl-step-name">{{ stage }}</span>
                    </li>
                  </ol>
                </div>
              </li>
              <li v-if="!templates.length" class="opt-empty">
                暂无模板，点击「新建模板」创建。
              </li>
            </ul>
          </section>

          <!-- 年费预警规则 -->
          <section id="sec-fee" class="card setting-card fee-card">
            <div class="card-head">
              <div class="card-heading">
                <span class="card-badge">
                  <AppIcon name="clock" :size="17" />
                </span>
                <div>
                  <h2 class="card-title">年费预警规则</h2>
                  <p class="card-subtitle">
                    控制概览与期限页的年费提醒口径：提前天数、紧急阈值与逾期项处理。
                  </p>
                </div>
              </div>
              <el-switch v-model="feeForm.enabled" size="small" />
            </div>

            <div class="fee-grid">
              <label class="fee-field">
                <span class="fee-label">提前预警天数</span>
                <el-input-number
                  v-model="feeForm.warning_days"
                  :min="1"
                  :max="365"
                  size="small"
                />
                <span class="fee-desc">距离缴费截止还剩多少天时开始提醒</span>
              </label>
              <label class="fee-field">
                <span class="fee-label">紧急提醒阈值（天）</span>
                <el-input-number
                  v-model="feeForm.urgent_days"
                  :min="1"
                  :max="90"
                  size="small"
                />
                <span class="fee-desc"
                  >剩余天数低于该值时标记为紧急，需小于提前预警天数</span
                >
              </label>
              <div class="fee-field">
                <span class="fee-label">提醒渠道</span>
                <span class="fee-desc">
                  年费预警随「期限临期/逾期」事件，通过系统设置页底部的「群机器人提醒」渠道推送。
                </span>
              </div>
              <div class="fee-field">
                <span class="fee-label">逾期项处理</span>
                <el-switch
                  v-model="feeForm.include_overdue"
                  size="small"
                  active-text="在提醒中显示已逾期项"
                />
                <span class="fee-desc">关闭后概览仅展示未逾期与临期年费</span>
              </div>
            </div>

            <div class="card-actions">
              <button
                class="btn btn-primary btn-small"
                type="button"
                :disabled="feeSaving || !feeDirty"
                @click="saveFee"
              >
                {{ feeSaving ? "保存中…" : "保存预警规则" }}
              </button>
              <button
                class="btn btn-ghost btn-small"
                type="button"
                :disabled="feeSaving"
                @click="resetFee"
              >
                还原
              </button>
            </div>
          </section>

          <!-- 待办规则：案件驱动待办的自动生成规则 -->
          <TodoRulesPanel id="sec-todo" />

          <!-- 逾期自动清理：管理员配置启用与逾期天数 -->
          <OverdueCleanupPanel id="sec-cleanup" />

          <!-- 消息通知：企业微信 / 钉钉群机器人 -->
          <NotifySettingsPanel id="sec-notify" />

          <!-- 常用工具与网站：概览页快捷入口 -->
          <UsefulLinksPanel id="sec-links" />
        </div>
      </div>
    </template>

    <!-- 流程模板编辑对话框 -->
    <el-dialog
      v-model="tplDialogVisible"
      :title="tplEditingId ? '编辑流程模板' : '新建流程模板'"
      width="560px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="tpl-form">
        <div class="field">
          <label>模板名称</label>
          <el-input
            v-model="tplForm.name"
            placeholder="例如：PCT 国际申请流程"
            maxlength="64"
          />
        </div>
        <div class="field">
          <label>模板说明</label>
          <el-input
            v-model="tplForm.description"
            placeholder="适用范围或说明（可选）"
            maxlength="256"
          />
        </div>
        <div class="field">
          <label>阶段序列（按顺序排列）</label>
          <ul class="tpl-edit-list">
            <li
              v-for="(stage, index) in tplForm.stages"
              :key="stage"
              class="tpl-edit-row"
              :class="{
                dragging: dragIndex === index,
                'drop-target': dragOverIndex === index && dragIndex !== index,
              }"
              draggable="true"
              @dragstart="onStageDragStart(index, $event)"
              @dragover.prevent="onStageDragOver(index)"
              @drop.prevent="onStageDrop(index)"
              @dragend="onStageDragEnd"
            >
              <span class="opt-index">{{ index + 1 }}</span>
              <span class="drag-handle" aria-hidden="true">⋮⋮</span>
              <span class="tpl-edit-name">{{ stage }}</span>
              <span class="tpl-edit-move">
                <button
                  class="icon-action"
                  type="button"
                  :disabled="index === 0"
                  title="上移"
                  @click="moveTplStage(index, -1)"
                >
                  <AppIcon name="chevron-down" :size="13" class="flip" />
                </button>
                <button
                  class="icon-action"
                  type="button"
                  :disabled="index === tplForm.stages.length - 1"
                  title="下移"
                  @click="moveTplStage(index, 1)"
                >
                  <AppIcon name="chevron-down" :size="13" />
                </button>
              </span>
              <button
                class="icon-action"
                type="button"
                title="移除阶段"
                @click="removeTplStage(index)"
              >
                <AppIcon name="close" :size="13" />
              </button>
            </li>
            <li v-if="!tplForm.stages.length" class="opt-empty">
              尚未选择任何阶段。
            </li>
          </ul>
          <el-select
            v-model="tplStageDraft"
            class="tpl-add-select"
            placeholder="选择或输入自定义阶段名"
            size="small"
            filterable
            allow-create
            default-first-option
          >
            <el-option
              v-for="name in addableStages"
              :key="name"
              :label="name"
              :value="name"
            />
          </el-select>
          <button
            class="btn btn-soft btn-small"
            type="button"
            :disabled="!tplStageDraft"
            @click="appendTplStage"
          >
            追加阶段
          </button>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button
            class="btn btn-ghost"
            type="button"
            @click="tplDialogVisible = false"
          >
            取消
          </button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="
              tplSaving || !tplForm.name.trim() || !tplForm.stages.length
            "
            @click="saveTemplate"
          >
            {{ tplSaving ? "保存中…" : "保存模板" }}
          </button>
        </span>
      </template>
    </el-dialog>

    <!-- 创建列表字段表单 -->
    <el-dialog
      v-model="fieldDialogVisible"
      title="创建列表字段"
      width="460px"
      align-center
      :close-on-click-modal="!fieldCreating"
      class="field-dialog"
    >
      <div class="field-form">
        <label class="field-form-item">
          <span class="field-form-label">字段名称 <em>*</em></span>
          <el-input
            v-model="fieldForm.label"
            size="small"
            maxlength="32"
            placeholder="例如：技术分类、授权日、预算金额"
            @keyup.enter="submitCreateField"
          />
        </label>
        <div class="field-form-item">
          <span class="field-form-label">字段类型</span>
          <div class="field-type-choice" role="radiogroup" aria-label="字段类型">
            <button
              v-for="type in [
                { key: 'text', label: '文本' },
                { key: 'date', label: '日期' },
                { key: 'number', label: '数字' },
              ]"
              :key="type.key"
              class="type-choice"
              :class="{ active: fieldForm.field_type === type.key }"
              type="button"
              @click="fieldForm.field_type = type.key as 'text' | 'date' | 'number'"
            >
              {{ type.label }}
            </button>
          </div>
          <p class="field-form-hint">日期会统一格式化展示，数字在列表中右对齐。</p>
        </div>
        <div class="field-form-item field-form-inline">
          <div>
            <span class="field-form-label">立即显示</span>
            <p class="field-form-hint">创建后可在列表中随时启用或隐藏。</p>
          </div>
          <el-switch v-model="fieldForm.visible" size="small" />
        </div>
      </div>
      <template #footer>
        <div class="field-dialog-footer">
          <button
            class="btn btn-ghost btn-small"
            type="button"
            @click="fieldDialogVisible = false"
          >
            取消
          </button>
          <button
            class="btn btn-primary btn-small"
            type="button"
            :disabled="fieldCreating || !fieldForm.label.trim()"
            @click="submitCreateField"
          >
            {{ fieldCreating ? "创建中…" : "创建并同步" }}
          </button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { useRouter } from "vue-router";

import AppIcon from "@/components/AppIcon.vue";
import NotifySettingsPanel from "@/components/NotifySettingsPanel.vue";
import OverdueCleanupPanel from "@/components/OverdueCleanupPanel.vue";
import UsefulLinksPanel from "@/components/UsefulLinksPanel.vue";
import TodoRulesPanel from "@/components/todos/TodoRulesPanel.vue";
import { api } from "@/api/client";
import { useSettingsStore } from "@/stores/settings";
import type {
  AssetColumn,
  DictGroup,
  DictOption,
  SystemSettings,
  WorkflowPolicy,
  WorkflowTemplate,
} from "@/types/system";

const PROTECTED_STAGES = ["已授权", "已驳回", "已失效"];
const FALLBACK_COLOR = "#2e5b45";

interface EditableRow {
  key: string;
  id: number | null;
  name: string;
  color: string;
  hint: string;
  /** 二级公司所属一级公司名称 */
  parent_name: string;
  enabled: boolean;
  usage_count: number;
}

const settingsStore = useSettingsStore();
const settings = ref<SystemSettings | null>(null);
const loading = ref(true);
const error = ref(false);

// ---------------------------------------------------------------------------
// 目录导航：分组锚点 + 平滑跳转 + 滚动高亮
// ---------------------------------------------------------------------------
interface TocItem {
  id: string;
  title: string;
  icon: string;
}
interface TocGroup {
  label: string;
  items: TocItem[];
}

const tocGroups: TocGroup[] = [
  {
    label: "基础数据",
    items: [
      { id: "sec-dict", title: "字段字典", icon: "list" },
      { id: "sec-template", title: "流程模板", icon: "grid" },
    ],
  },
  {
    label: "规则与预警",
    items: [
      { id: "sec-fee", title: "年费预警规则", icon: "clock" },
      { id: "sec-todo", title: "待办规则", icon: "checkbox" },
      { id: "sec-cleanup", title: "逾期自动清理", icon: "trash" },
    ],
  },
  {
    label: "通知与工具",
    items: [
      { id: "sec-notify", title: "群机器人提醒", icon: "bell" },
      { id: "sec-push", title: "待推送内容", icon: "doc" },
      { id: "sec-log", title: "投递日志", icon: "list" },
      { id: "sec-links", title: "常用工具与网站", icon: "star" },
    ],
  },
];
const tocItems: TocItem[] = tocGroups.flatMap((group) => group.items);
const activeSection = ref<string>(tocItems[0]?.id ?? "");

function jumpTo(id: string) {
  activeSection.value = id;
  const el = document.getElementById(id);
  if (!el) return;
  const top = el.getBoundingClientRect().top + window.scrollY - 88;
  window.scrollTo({ top, behavior: "smooth" });
  history.replaceState(null, "", `#${id}`);
}

let lastScrollCheck = 0;
function onSettingsScroll() {
  const now = Date.now();
  if (now - lastScrollCheck < 80) return;
  lastScrollCheck = now;
  let current = tocItems[0]?.id ?? "";
  for (const item of tocItems) {
    const el = document.getElementById(item.id);
    if (el && el.getBoundingClientRect().top <= 140) current = item.id;
  }
  activeSection.value = current;
}

type DictTabKey = DictGroup | "columns" | "owners";

const dictTabs: { key: DictTabKey; label: string; icon: string }[] = [
  { key: "ip_type", label: "产权类别", icon: "tag" },
  { key: "company", label: "全部公司", icon: "group" },
  { key: "agency", label: "代理公司", icon: "globe" },
  { key: "owners", label: "负责人", icon: "team" },
  { key: "stage", label: "流程阶段", icon: "route" },
  { key: "legal_status", label: "法律状态", icon: "shield" },
  { key: "columns", label: "列表全字段", icon: "columns" },
];
const dictTab = ref<DictTabKey>("ip_type");
const dictRows = ref<EditableRow[]>([]);
// 公司分组是一级 / 二级结构：company 存一级，center 存二级并通过 parent_name 归属
const companyRows = ref<EditableRow[]>([]);
const centerRows = ref<EditableRow[]>([]);
const dictSaving = ref(false);

const router = useRouter();

// 负责人：来自团队成员（启用状态），仅查看，在人员管理中维护
const ownerNames = ref<string[]>([]);
const ownersLoading = ref(false);
const ownersLoadedOnce = ref(false);

async function loadOwners() {
  if (ownersLoading.value) return;
  ownersLoading.value = true;
  try {
    const team = await api.team();
    ownerNames.value = team.members
      .filter((member) => member.active !== false)
      .map((member) => member.name)
      .filter(Boolean);
    ownersLoadedOnce.value = true;
  } catch {
    /* 加载失败保留旧名单 */
  } finally {
    ownersLoading.value = false;
  }
}

// 专利案件列表字段：内置列开关/排序/改名 + 自定义列增删
const columnRows = ref<AssetColumn[]>([]);
const columnSnapshot = ref("");
const columnsSaving = ref(false);
const customColumnCount = computed(
  () => columnRows.value.filter((row) => !row.builtin).length,
);
const columnsDirty = computed(
  () => JSON.stringify(columnRows.value) !== columnSnapshot.value,
);

// 列表字段视图：状态筛选、名称搜索、分组折叠（均不改变字段真实顺序）
interface ColumnEntry {
  row: AssetColumn;
  index: number;
}
const columnFilter = ref<"all" | "visible" | "hidden">("all");
const columnFilterOptions: { key: "all" | "visible" | "hidden"; label: string }[] = [
  { key: "all", label: "全部" },
  { key: "visible", label: "显示中" },
  { key: "hidden", label: "已隐藏" },
];
const columnSearch = ref("");
const columnGroupCollapsed = reactive({ builtin: false, custom: false });

const columnStats = computed(() => {
  const rows = columnRows.value;
  return {
    total: rows.length,
    visible: rows.filter((row) => row.visible).length,
    hidden: rows.filter((row) => !row.visible).length,
    custom: rows.filter((row) => !row.builtin).length,
  };
});
function matchColumnView(row: AssetColumn): boolean {
  if (columnFilter.value === "visible" && !row.visible) return false;
  if (columnFilter.value === "hidden" && row.visible) return false;
  const keyword = columnSearch.value.trim().toLowerCase();
  if (keyword && !row.label.toLowerCase().includes(keyword)) return false;
  return true;
}
const columnGroups = computed(() => {
  const entries = columnRows.value
    .map((row, index) => ({ row, index }) as ColumnEntry)
    .filter((entry) => matchColumnView(entry.row));
  return [
    {
      key: "builtin" as const,
      title: "内置字段",
      hint: "可改名、调整顺序与显示",
      entries: entries.filter((entry) => entry.row.builtin),
    },
    {
      key: "custom" as const,
      title: "自定义字段",
      hint: "导入 Excel 或手动创建，可启停与删除",
      entries: entries.filter((entry) => !entry.row.builtin),
    },
  ];
});
function columnSwatchIcon(row: AssetColumn): string {
  if (!row.builtin) {
    if (row.field_type === "date") return "calendar";
    if (row.field_type === "number") return "hash";
    return "text";
  }
  return row.fixed ? "lock" : "list";
}
function columnSwatchClass(row: AssetColumn): string {
  if (row.fixed) return "swatch-fixed";
  return row.builtin ? "swatch-builtin" : "swatch-custom";
}
function setColumnRows(columns: AssetColumn[]) {
  columnRows.value = columns.map((col) => ({ ...col }));
  columnSnapshot.value = JSON.stringify(columnRows.value);
}
function addColumnRow() {
  columnRows.value.push({
    key: "",
    label: "",
    visible: true,
    fixed: false,
    builtin: false,
  });
}
function removeColumnRow(index: number) {
  columnRows.value.splice(index, 1);
}
function moveColumn(index: number, step: number) {
  const target = index + step;
  if (target < 0 || target >= columnRows.value.length) return;
  const [row] = columnRows.value.splice(index, 1);
  columnRows.value.splice(target, 0, row);
}
async function saveColumns() {
  if (!columnRows.value.length) {
    ElMessage.warning("至少需要保留一个列表字段");
    return;
  }
  const labels = columnRows.value.map((row) => row.label.trim());
  if (labels.some((label) => !label)) {
    ElMessage.warning("请填写每个字段的显示名称");
    return;
  }
  if (new Set(labels).size !== labels.length) {
    ElMessage.warning("字段名称不能重复");
    return;
  }
  columnsSaving.value = true;
  try {
    const result = await api.updateAssetColumns({
      columns: columnRows.value.map((row) => ({
        ...row,
        label: row.label.trim(),
      })),
    });
    setColumnRows(result.columns);
    settings.value = { ...(settings.value as SystemSettings), asset_columns: result };
    await settingsStore.load(true);
    ElMessage.success("列表字段已保存，专利案件列表已同步");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存列表字段失败");
  } finally {
    columnsSaving.value = false;
  }
}
function resetColumns() {
  setColumnRows(settings.value?.asset_columns?.columns ?? []);
}

// 创建列表字段弹窗
const fieldDialogVisible = ref(false);
const fieldCreating = ref(false);
const fieldForm = reactive({
  label: "",
  field_type: "text" as "text" | "date" | "number",
  visible: true,
});
function openFieldDialog() {
  fieldForm.label = "";
  fieldForm.field_type = "text";
  fieldForm.visible = true;
  fieldDialogVisible.value = true;
}
async function submitCreateField() {
  const label = fieldForm.label.trim();
  if (!label) {
    ElMessage.warning("请填写字段名称");
    return;
  }
  if (columnRows.value.some((row) => row.label.trim() === label)) {
    ElMessage.warning("字段名称已存在，请换一个名称");
    return;
  }
  fieldCreating.value = true;
  try {
    const result = await api.updateAssetColumns({
      columns: [
        ...columnRows.value.map((row) => ({ ...row, label: row.label.trim() })),
        {
          key: "",
          label,
          visible: fieldForm.visible,
          fixed: false,
          builtin: false,
          field_type: fieldForm.field_type,
        },
      ],
    });
    setColumnRows(result.columns);
    settings.value = { ...(settings.value as SystemSettings), asset_columns: result };
    await settingsStore.load(true);
    fieldDialogVisible.value = false;
    ElMessage.success("字段已创建并同步到专利案件列表");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "创建字段失败");
  } finally {
    fieldCreating.value = false;
  }
}

const stageRows = ref<EditableRow[]>([]);
const stageSaving = ref(false);

const feeForm = reactive({
  enabled: true,
  warning_days: 30,
  urgent_days: 7,
  include_overdue: true,
  notify_email: "",
});
const feeSaving = ref(false);

// 流转规则（管理员名单由后端按成员角色自动维护，前端不再展示；阶段→建议状态映射保留后端原值透传）
const policyForm = reactive({
  admins: [] as string[],
  allow_back: true,
  require_note: false,
  stage_status_map: {} as Record<string, string>,
});

function policySnapshot(): WorkflowPolicy {
  const policy = settings.value?.workflow_policy;
  return {
    admins: [...(policy?.admins ?? [])],
    allow_back: policy?.allow_back ?? true,
    require_note: policy?.require_note ?? false,
    stage_status_map: { ...(policy?.stage_status_map ?? {}) },
  };
}

function policyComparable(value: WorkflowPolicy) {
  return JSON.stringify({
    admins: [...value.admins]
      .map((item) => item.trim())
      .filter(Boolean)
      .sort(),
    allow_back: value.allow_back,
    require_note: value.require_note,
  });
}

const policyDirty = computed(
  () => policyComparable(policyForm) !== policyComparable(policySnapshot()),
);

function resetPolicy() {
  const snapshot = policySnapshot();
  policyForm.admins = [...snapshot.admins];
  policyForm.allow_back = snapshot.allow_back;
  policyForm.require_note = snapshot.require_note;
  policyForm.stage_status_map = { ...snapshot.stage_status_map };
}

// 流程模板
const templates = computed<WorkflowTemplate[]>(
  () => settings.value?.templates ?? [],
);
const systemStages = computed(() =>
  (settings.value?.dicts.stage ?? []).map((item) => item.name),
);
const tplDialogVisible = ref(false);
const tplEditingId = ref<number | null>(null);
const tplSaving = ref(false);
const tplStageDraft = ref("");
const tplForm = reactive({
  name: "",
  description: "",
  stages: [] as string[],
});

const addableStages = computed(() => {
  const all = (settings.value?.dicts.stage ?? []).map((item) => item.name);
  return all.filter((name) => !tplForm.stages.includes(name));
});

let rowSeq = 0;

function toEditable(item: DictOption): EditableRow {
  rowSeq += 1;
  return {
    key: `row-${rowSeq}`,
    id: item.id,
    name: item.name,
    color: item.color || "",
    hint: item.hint || "",
    parent_name: item.parent_name || "",
    enabled: item.enabled,
    usage_count: item.usage_count,
  };
}

function snapshot(group: DictGroup): EditableRow[] {
  const items = settings.value?.dicts[group] ?? [];
  return items.map(toEditable);
}

function sameRows(a: EditableRow[], b: EditableRow[]): boolean {
  if (a.length !== b.length) return false;
  return a.every((row, index) => {
    const other = b[index];
    return (
      row.id === other.id &&
      row.name === other.name &&
      row.color === other.color &&
      row.hint === other.hint &&
      row.parent_name === other.parent_name &&
      row.enabled === other.enabled
    );
  });
}

const dictSnapshot = computed(() =>
  dictTab.value === "columns" || dictTab.value === "owners"
    ? []
    : snapshot(dictTab.value),
);
const dictDirty = computed(() => {
  if (dictTab.value === "columns" || dictTab.value === "owners") return false;
  if (dictTab.value === "company") {
    return (
      !sameRows(companyRows.value, snapshot("company")) ||
      !sameRows(centerRows.value, snapshot("center"))
    );
  }
  return !sameRows(dictRows.value, dictSnapshot.value);
});

const addButtonLabel = computed(() => {
  if (dictTab.value === "columns") return "创建字段";
  if (dictTab.value === "company") return "新增公司";
  if (dictTab.value === "agency") return "新增代理公司";
  return "新增选项";
});
const dictNote = computed(() => {
  if (dictTab.value === "columns") {
    return "内置字段可调整显示与顺序；导入 Excel 识别到的新列名会自动登记，自定义字段可随时启停或删除。";
  }
  if (dictTab.value === "company") {
    return "一级公司下可挂多个二级公司（申请中心）；重命名公司会自动同步到二级公司与已有案件。";
  }
  if (dictTab.value === "agency") {
    return "管理案件录入与筛选可选择的代理机构；停用或删除仍被案件引用的代理公司会被拒绝。";
  }
  if (dictTab.value === "stage") {
    return "「已授权 / 已驳回 / 已失效」为系统保留的归档阶段，不可重命名，但可调整顺序与说明。";
  }
  if (dictTab.value === "owners") {
    return "负责人来自团队成员名单（仅显示启用成员），在人员管理中维护，此处仅查看。";
  }
  return "停用或删除仍被案件引用的选项时会被系统拒绝，请先迁移案件。";
});

/** 二级公司按所属一级公司归类；未匹配到一级公司的单独归到 orphan 组 */
const childrenByKey = computed(() => {
  const map = new Map<string, EditableRow[]>();
  for (const child of centerRows.value) {
    const parent = companyRows.value.find(
      (item) => item.name === child.parent_name,
    );
    const key = parent?.key ?? "__orphan__";
    const list = map.get(key) ?? [];
    list.push(child);
    map.set(key, list);
  }
  return map;
});
function childrenOf(company: EditableRow): EditableRow[] {
  return childrenByKey.value.get(company.key) ?? [];
}
const orphanCenters = computed(
  () => childrenByKey.value.get("__orphan__") ?? [],
);

const stageSnapshot = computed(() => snapshot("stage"));
const stageDirty = computed(
  () => !sameRows(stageRows.value, stageSnapshot.value),
);
const stageCardDirty = computed(() => stageDirty.value || policyDirty.value);

const feeSnapshot = computed(() => ({
  enabled: settings.value?.annual_fee.enabled ?? true,
  warning_days: settings.value?.annual_fee.warning_days ?? 30,
  urgent_days: settings.value?.annual_fee.urgent_days ?? 7,
  include_overdue: settings.value?.annual_fee.include_overdue ?? true,
  notify_email: settings.value?.annual_fee.notify_email ?? "",
}));
const feeDirty = computed(() => {
  const snap = feeSnapshot.value;
  return (
    feeForm.enabled !== snap.enabled ||
    feeForm.warning_days !== snap.warning_days ||
    feeForm.urgent_days !== snap.urgent_days ||
    feeForm.include_overdue !== snap.include_overdue ||
    feeForm.notify_email !== snap.notify_email
  );
});

function switchDictTab(group: DictTabKey) {
  if (group === dictTab.value) return;
  if (dictDirty.value || columnsDirty.value || stageCardDirty.value) {
    ElMessage.warning("当前分组有未保存的修改，请先保存或还原");
    return;
  }
  dictTab.value = group;
  if (group === "owners") {
    void loadOwners();
    return;
  }
  if (group !== "columns") resetDict();
}

function resetDict() {
  if (dictTab.value === "columns" || dictTab.value === "owners") return;
  if (dictTab.value === "stage") {
    stageRows.value = snapshot("stage");
    resetPolicy();
    return;
  }
  if (dictTab.value === "company") {
    companyRows.value = snapshot("company");
    centerRows.value = snapshot("center");
  } else {
    dictRows.value = snapshot(dictTab.value);
  }
}

function resetStages() {
  stageRows.value = snapshot("stage");
  resetPolicy();
}

function resetFee() {
  const snap = feeSnapshot.value;
  feeForm.enabled = snap.enabled;
  feeForm.warning_days = snap.warning_days;
  feeForm.urgent_days = snap.urgent_days;
  feeForm.include_overdue = snap.include_overdue;
  feeForm.notify_email = snap.notify_email;
}

function addDictRow() {
  if (dictTab.value === "company") {
    rowSeq += 1;
    companyRows.value.push({
      key: `row-${rowSeq}`,
      id: null,
      name: "",
      color: "",
      hint: "",
      parent_name: "",
      enabled: true,
      usage_count: 0,
    });
    return;
  }
  rowSeq += 1;
  dictRows.value.push({
    key: `row-${rowSeq}`,
    id: null,
    name: "",
    color: dictTab.value === "ip_type" ? FALLBACK_COLOR : "",
    hint: "",
    parent_name: "",
    enabled: true,
    usage_count: 0,
  });
}

function addCenter(company: EditableRow) {
  rowSeq += 1;
  centerRows.value.push({
    key: `row-${rowSeq}`,
    id: null,
    name: "",
    color: "",
    hint: "",
    parent_name: company.name,
    enabled: true,
    usage_count: 0,
  });
}

function removeCompany(index: number) {
  companyRows.value.splice(index, 1);
}

function removeCenter(child: EditableRow) {
  const index = centerRows.value.findIndex((item) => item.key === child.key);
  if (index >= 0) centerRows.value.splice(index, 1);
}

/** el-input 聚焦时记下旧名称，改名提交后同步子公司的 parent_name */
const companyNameBeforeEdit = new Map<string, string>();
function rememberCompanyName(company: EditableRow) {
  companyNameBeforeEdit.set(company.key, company.name);
}
function onCompanyRenamed(company: EditableRow) {
  const before = companyNameBeforeEdit.get(company.key);
  companyNameBeforeEdit.delete(company.key);
  if (!before || before === company.name) return;
  for (const child of centerRows.value) {
    if (child.parent_name === before) child.parent_name = company.name;
  }
}

function addStageRow() {
  rowSeq += 1;
  stageRows.value.push({
    key: `row-${rowSeq}`,
    id: null,
    name: "",
    color: "",
    hint: "",
    parent_name: "",
    enabled: true,
    usage_count: 0,
  });
}

function removeDictRow(index: number) {
  dictRows.value.splice(index, 1);
}

function removeStageRow(index: number) {
  stageRows.value.splice(index, 1);
}

function isProtectedStage(name: string): boolean {
  return PROTECTED_STAGES.includes(name);
}

function moveStage(index: number, delta: number) {
  const target = index + delta;
  if (target < 0 || target >= stageRows.value.length) return;
  const rows = stageRows.value;
  [rows[index], rows[target]] = [rows[target], rows[index]];
}

function payloadOf(rows: EditableRow[]) {
  return rows.map((row) => ({
    id: row.id,
    name: row.name.trim(),
    color: row.color || "",
    hint: row.hint.trim(),
    parent_name: row.parent_name || "",
    enabled: row.enabled,
  }));
}

function validateRows(rows: EditableRow[]): string {
  const names = rows.map((row) => row.name.trim());
  if (names.some((name) => !name)) return "选项名称不能为空";
  if (new Set(names).size !== names.length) return "选项名称不能重复";
  return "";
}

async function saveDict() {
  if (dictTab.value === "columns" || dictTab.value === "owners") return;
  const isCompany = dictTab.value === "company";
  const groups = isCompany
    ? [companyRows.value, centerRows.value]
    : [dictRows.value];
  for (const rows of groups) {
    const message = validateRows(rows);
    if (message) {
      ElMessage.warning(message);
      return;
    }
  }
  if (isCompany) {
    const names = new Set(companyRows.value.map((row) => row.name.trim()));
    const orphans = centerRows.value.filter(
      (row) => !names.has(row.parent_name),
    );
    if (orphans.length) {
      ElMessage.warning(
        `有 ${orphans.length} 个二级公司未归属一级公司，请先选择所属公司`,
      );
      return;
    }
  }
  dictSaving.value = true;
  try {
    if (isCompany) {
      const companies = await api.updateDict(
        "company",
        payloadOf(companyRows.value),
      );
      const centers = await api.updateDict(
        "center",
        payloadOf(centerRows.value),
      );
      if (settings.value) {
        settings.value.dicts.company = companies.items;
        settings.value.dicts.center = centers.items;
      }
      companyRows.value = companies.items.map(toEditable);
      centerRows.value = centers.items.map(toEditable);
    } else {
      const result = await api.updateDict(
        dictTab.value,
        payloadOf(dictRows.value),
      );
      if (settings.value) {
        settings.value.dicts[dictTab.value] = result.items;
      }
      dictRows.value = result.items.map(toEditable);
    }
    await settingsStore.load(true);
    ElMessage.success("字段字典已保存");
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
    // 两级字典可能只成功了一组，重新拉取以保持本地状态一致
    await load().catch(() => undefined);
  } finally {
    dictSaving.value = false;
  }
}

async function saveStages() {
  const message = validateRows(stageRows.value);
  if (message) {
    ElMessage.warning(message);
    return;
  }
  stageSaving.value = true;
  try {
    const result = await api.updateDict("stage", payloadOf(stageRows.value));
    if (settings.value) {
      settings.value.dicts.stage = result.items;
    }
    stageRows.value = result.items.map(toEditable);
    if (policyDirty.value) {
      const admins = [
        ...new Set(
          policyForm.admins.map((item) => item.trim()).filter(Boolean),
        ),
      ];
      const savedPolicy = await api.updateWorkflowPolicy({
        admins,
        allow_back: policyForm.allow_back,
        require_note: policyForm.require_note,
        stage_status_map: {
          ...(settings.value?.workflow_policy?.stage_status_map ?? {}),
        },
      });
      if (settings.value) settings.value.workflow_policy = savedPolicy;
    }
    await settingsStore.load(true);
    resetPolicy();
    ElMessage.success("流程设置已保存");
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
    await load().catch(() => undefined);
  } finally {
    stageSaving.value = false;
  }
}

async function saveFee() {
  if (feeForm.urgent_days >= feeForm.warning_days) {
    ElMessage.warning("紧急提醒阈值必须小于提前预警天数");
    return;
  }
  feeSaving.value = true;
  try {
    const rule = await api.updateAnnualFee({ ...feeForm });
    if (settings.value) {
      settings.value.annual_fee = rule;
    }
    resetFee();
    await settingsStore.load(true);
    ElMessage.success("年费预警规则已保存");
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    feeSaving.value = false;
  }
}

async function load() {
  loading.value = true;
  error.value = false;
  try {
    const data = await api.settings();
    settings.value = data;
    resetDict();
    resetColumns();
    stageRows.value = snapshot("stage");
    const rule = data.annual_fee;
    feeForm.enabled = rule.enabled;
    feeForm.warning_days = rule.warning_days;
    feeForm.urgent_days = rule.urgent_days;
    feeForm.include_overdue = rule.include_overdue;
    feeForm.notify_email = rule.notify_email;
    resetPolicy();
  } catch {
    settings.value = null;
    error.value = true;
  } finally {
    loading.value = false;
  }
}

// ---------------------------------------------------------------------------
// 流程模板
// ---------------------------------------------------------------------------

function openTemplateDialog(tpl?: WorkflowTemplate) {
  tplEditingId.value = tpl?.id ?? null;
  tplForm.name = tpl?.name ?? "";
  tplForm.description = tpl?.description ?? "";
  tplForm.stages = tpl ? [...(tpl.stages ?? [])] : [...systemStages.value];
  tplStageDraft.value = "";
  tplDialogVisible.value = true;
}

function appendTplStage() {
  const name = tplStageDraft.value.trim();
  if (!name) return;
  if (!tplForm.stages.includes(name)) tplForm.stages.push(name);
  tplStageDraft.value = "";
}

function removeTplStage(index: number) {
  tplForm.stages.splice(index, 1);
}

function moveTplStage(index: number, delta: number) {
  const target = index + delta;
  if (target < 0 || target >= tplForm.stages.length) return;
  const stages = tplForm.stages;
  [stages[index], stages[target]] = [stages[target], stages[index]];
}

const dragIndex = ref<number | null>(null);
const dragOverIndex = ref<number | null>(null);

function onStageDragStart(index: number, event: DragEvent) {
  dragIndex.value = index;
  dragOverIndex.value = index;
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", String(index));
  }
}

function onStageDragOver(index: number) {
  if (dragIndex.value === null) return;
  dragOverIndex.value = index;
}

function onStageDrop(index: number) {
  const from = dragIndex.value;
  if (from !== null && from !== index) {
    const [moved] = tplForm.stages.splice(from, 1);
    tplForm.stages.splice(index, 0, moved);
  }
  onStageDragEnd();
}

function onStageDragEnd() {
  dragIndex.value = null;
  dragOverIndex.value = null;
}

async function saveTemplate() {
  if (!tplForm.name.trim()) {
    ElMessage.warning("请填写模板名称");
    return;
  }
  if (!tplForm.stages.length) {
    ElMessage.warning("请至少追加一个阶段");
    return;
  }
  tplSaving.value = true;
  const payload = {
    name: tplForm.name.trim(),
    description: tplForm.description.trim(),
    stages: [...tplForm.stages],
  };
  try {
    if (tplEditingId.value) {
      await api.updateTemplate(tplEditingId.value, payload);
      ElMessage.success("模板已更新");
    } else {
      await api.createTemplate(payload);
      ElMessage.success("模板已创建");
    }
    tplDialogVisible.value = false;
    await reloadSettings();
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    tplSaving.value = false;
  }
}

async function removeTemplate(tpl: WorkflowTemplate) {
  try {
    await ElMessageBox.confirm(`确认删除模板「${tpl.name}」？`, "删除确认", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning",
    });
  } catch {
    return;
  }
  try {
    await api.deleteTemplate(tpl.id);
    ElMessage.success("模板已删除");
    await reloadSettings();
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "删除失败");
  }
}

async function reloadSettings() {
  const data = await api.settings();
  settings.value = data;
  resetDict();
  stageRows.value = snapshot("stage");
  void settingsStore.load(true);
}

onMounted(() => {
  void load();
  void settingsStore.load();
  window.addEventListener("scroll", onSettingsScroll, { passive: true });
  // 若 URL 带锚点，数据渲染后跳转过去
  const hash = window.location.hash.slice(1);
  if (hash && tocItems.some((item) => item.id === hash)) {
    window.setTimeout(() => jumpTo(hash), 400);
  }
});

onBeforeUnmount(() => {
  window.removeEventListener("scroll", onSettingsScroll);
});
</script>

<style scoped>
/* -------------------------------------------------------------------------
   系统设置：两栏布局 + 目录导航
   ------------------------------------------------------------------------- */
.page-meta {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.settings-layout {
  display: grid;
  grid-template-columns: 186px minmax(0, 1fr);
  align-items: start;
  gap: 20px;
}

.settings-toc {
  position: sticky;
  top: 84px;
  align-self: start;
  padding: 8px 10px 12px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface);
  box-shadow: var(--shadow);
}

.toc-nav {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.toc-group {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.toc-group-label {
  padding: 0 10px 5px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 600;
  letter-spacing: 0.8px;
}

.toc-link {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 7px 10px;
  border-radius: 8px;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
  line-height: 1.3;
  text-decoration: none;
  cursor: pointer;
  transition:
    background 0.14s ease,
    color 0.14s ease;
}

.toc-link:hover {
  background: var(--surface-soft);
  color: var(--ink);
}

.toc-link.active {
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}

.toc-link.active :deep(svg) {
  color: var(--primary);
}

.toc-foot {
  margin: 12px 4px 0;
  padding-top: 10px;
  border-top: 1px solid var(--line-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  text-align: center;
}

.settings-main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 20px;
}

.setting-card {
  scroll-margin-top: 84px;
}

/* 组件内部的独立卡片锚点（待推送内容 / 投递日志） */
.settings-main :deep(#sec-push),
.settings-main :deep(#sec-log) {
  scroll-margin-top: 84px;
}

.state-panel {
  display: flex;
  min-height: 220px;
  align-items: center;
  justify-content: center;
  gap: 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-sm);
}

.seg-tabs {
  display: flex;
  gap: 3px;
  width: fit-content;
  max-width: 100%;
  margin-bottom: 14px;
  padding: 3px;
  border-radius: 10px;
  background: var(--surface-soft);
  overflow-x: auto;
}

.seg-tab {
  flex: 1 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 6px 14px;
  white-space: nowrap;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition:
    background 0.16s ease,
    color 0.16s ease,
    box-shadow 0.16s ease;
}

/* 页签内图标：固定占位并与文字垂直居中，避免基线错位 */
.seg-tab :deep(svg) {
  flex: 0 0 auto;
  display: block;
  margin: 0;
  vertical-align: middle;
}

.seg-tab:hover {
  color: var(--ink);
}

.seg-tab.active {
  background: var(--surface);
  color: var(--primary);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(46, 91, 69, 0.14);
}

.row-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 10px;
}

.row-note {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.opt-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

/* 法律状态选项较多，双列平铺；按序号先左列后右列 */
.opt-list.two-col {
  display: block;
  columns: 2;
  column-gap: 14px;
}

.opt-list.two-col .opt-row {
  break-inside: avoid;
  margin-bottom: 6px;
}

/* 负责人页签：只读成员标签 */
.owner-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.owner-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.owner-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.owner-chip :deep(svg) {
  color: var(--primary);
}

.opt-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 10px;
  background: var(--surface-soft);
}

.opt-row:hover {
  background: var(--line);
}

.opt-index {
  flex: 0 0 20px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
  text-align: center;
}

.opt-name {
  flex: 1 1 160px;
  max-width: 260px;
}

/* 流程阶段行：名称列收窄、说明列加长，把空间让给更常编辑的说明 */
.stage-row .opt-name {
  flex: 0 1 124px;
  min-width: 104px;
  max-width: 146px;
}

.stage-hint {
  flex: 1 1 320px;
}

/* 列表字段：概览条 + 分组折叠 + 自适应双列紧凑卡片 */
.column-overview {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px 14px;
  margin-bottom: 14px;
  padding: 9px 12px;
  border: 1px solid var(--line-soft);
  border-radius: 10px;
  background: var(--surface-soft);
}

.column-stats {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.col-stat strong {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.col-stat.used strong {
  color: var(--primary);
}

.col-stat.custom strong {
  color: var(--beige-ink);
}

.col-stat-dot {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: var(--muted);
}

.column-tools {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.column-filters {
  display: inline-flex;
  gap: 2px;
  padding: 2px;
  border-radius: 8px;
  background: var(--line-soft);
}

.col-filter {
  padding: 4px 10px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  cursor: pointer;
  transition:
    background 0.14s ease,
    color 0.14s ease;
}

.col-filter:hover {
  color: var(--ink);
}

.col-filter.active {
  background: var(--surface);
  color: var(--primary);
  font-weight: 600;
  box-shadow: 0 1px 2px rgba(29, 33, 30, 0.06);
}

.column-search {
  width: 150px;
}

.column-search :deep(.el-input__wrapper) {
  box-shadow: 0 0 0 1px var(--line) inset;
}

.column-group + .column-group {
  margin-top: 14px;
}

.column-group-head {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 8px;
  padding: 0 2px 8px;
  border: 0;
  background: transparent;
  color: var(--ink);
  text-align: left;
  cursor: pointer;
}

.group-chevron {
  flex: 0 0 auto;
  color: var(--muted-strong);
  transition: transform 0.16s ease;
}

.group-chevron.collapsed {
  transform: rotate(-90deg);
}

.group-title {
  font-size: var(--fs-sm);
  font-weight: 600;
}

.group-count {
  display: inline-flex;
  min-width: 20px;
  height: 18px;
  align-items: center;
  justify-content: center;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-2xs);
  font-variant-numeric: tabular-nums;
}

.group-hint {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.column-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 8px;
}

.column-tile {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 6px;
  padding: 5px 8px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
  transition:
    border-color 0.14s ease,
    box-shadow 0.14s ease;
}

.column-tile:hover {
  border-color: rgba(46, 91, 69, 0.34);
  box-shadow: 0 2px 8px rgba(29, 33, 30, 0.05);
}

.column-tile.is-hidden {
  background: var(--surface-soft);
}

.column-tile.is-custom {
  border-left: 2px solid var(--beige-ink);
}

.column-tile .opt-index {
  flex: 0 0 20px;
  font-size: var(--fs-2xs);
}

.column-tile .col-label {
  flex: 1 1 90px;
  min-width: 84px;
}

.column-tile.is-hidden .col-label :deep(input) {
  color: var(--muted-strong);
}

.col-status {
  flex: 0 0 auto;
  padding: 1px 6px;
  border-radius: 999px;
  font-size: var(--fs-2xs);
  white-space: nowrap;
}

.col-status.is-on {
  background: var(--green);
  color: var(--green-ink);
}

.col-status.is-off {
  background: var(--gray);
  color: var(--gray-ink);
}

.column-tile .stage-move .icon-action {
  flex: 0 0 24px;
  width: 24px;
  height: 26px;
}

.column-tile > .icon-action {
  flex: 0 0 24px;
  width: 24px;
  height: 26px;
}

.column-empty {
  grid-column: 1 / -1;
  padding: 16px;
  border: 1px dashed var(--line);
  border-radius: 10px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

.field-swatch {
  display: inline-flex;
  flex: 0 0 26px;
  height: 26px;
  align-items: center;
  justify-content: center;
  border-radius: 7px;
}

.field-swatch.swatch-builtin {
  background: var(--primary-soft);
  color: var(--primary);
}

.field-swatch.swatch-custom {
  background: var(--beige);
  color: var(--beige-ink);
}

/* 固定列用醒目的橙色锁标识，替代行尾文字标签，保证卡片右端对齐 */
.field-swatch.swatch-fixed {
  background: #ffe9c9;
  color: #d96608;
  box-shadow: inset 0 0 0 1px rgba(217, 102, 8, 0.22);
}

.icon-action.danger:hover:not(:disabled) {
  color: #b4544a;
}

.stage-move {
  display: flex;
  flex: 0 0 auto;
  gap: 2px;
}

/* 移动箭头比普通图标略深、笔画更实，避免与左侧淡灰序号混淆 */
.stage-move .icon-action {
  color: var(--ink-2);
}

.stage-move .icon-action:first-child {
  transform: none;
}

.icon-action {
  display: grid;
  flex: 0 0 30px;
  width: 30px;
  height: 30px;
  align-items: center;
  justify-content: center;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  place-items: center;
  transition:
    background 0.14s ease,
    color 0.14s ease;
}

.icon-action:hover:not(:disabled) {
  background: var(--surface-soft);
  color: var(--ink-2);
}

.icon-action:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.icon-action:disabled {
  color: var(--muted-strong);
  cursor: not-allowed;
  opacity: 0.5;
}

.icon-action .flip {
  transform: rotate(180deg);
}

.opt-usage {
  flex: 0 0 auto;
  min-width: 76px;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--gray);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
  white-space: nowrap;
}

.opt-usage.used {
  background: var(--primary-soft);
  color: var(--primary);
}

.opt-empty {
  padding: 22px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

/* 全部公司：一级 + 二级树形结构 */
.company-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.company-group {
  padding: 8px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-soft);
}

.company-row {
  background: transparent;
}

.company-row:hover {
  background: transparent;
}

.child-count {
  background: transparent;
  color: var(--muted-strong);
  white-space: nowrap;
}

.center-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin: 6px 0 0 30px;
  padding: 0 0 0 12px;
  border-left: 2px solid var(--line);
  list-style: none;
}

.center-row {
  background: var(--surface);
}

.center-row:hover {
  background: var(--surface);
}

.child-index {
  color: var(--muted-strong);
  font-size: var(--fs-sm);
}

.center-empty {
  margin: 6px 0 0 42px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.orphan-block {
  margin-top: 14px;
  padding: 12px;
  border: 1px dashed var(--line);
  border-radius: 12px;
  background: var(--surface-soft);
}

.orphan-title {
  margin-bottom: 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.orphan-block .center-row {
  margin-bottom: 5px;
}

.orphan-select {
  flex: 0 0 150px;
}

.card-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

/* 流程模板：竖向模板卡片 + 内置流程横向参照 */
.tpl-head-side {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 10px;
}

.tpl-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(248px, 1fr));
  gap: 12px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.tpl-default,
.tpl-list > .opt-empty {
  grid-column: 1 / -1;
}

/* 系统内置：虚线横向参照条 */
.tpl-default {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 20px;
  padding: 12px 14px;
  border: 1px dashed rgba(46, 91, 69, 0.32);
  border-radius: var(--radius-md);
  background: var(--surface-soft);
}

.tpl-default-main {
  flex: 1 1 260px;
  min-width: 0;
}

.tpl-default-title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.tpl-default-pin {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: var(--gray);
  color: var(--gray-ink);
}

.tpl-default .tpl-desc {
  margin-top: 4px;
}

.tpl-chips {
  display: flex;
  flex-wrap: wrap;
  row-gap: 6px;
  max-width: 100%;
}

.tpl-chip {
  position: relative;
  padding: 3px 10px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.tpl-chip + .tpl-chip {
  margin-left: 18px;
}

.tpl-chip + .tpl-chip::before {
  content: "";
  position: absolute;
  left: -14px;
  top: 50%;
  width: 9px;
  height: 1px;
  transform: translateY(-50%);
  background: var(--muted);
}

.tpl-chip + .tpl-chip::after {
  content: "";
  position: absolute;
  left: -6px;
  top: 50%;
  width: 5px;
  height: 5px;
  border-top: 1px solid var(--muted);
  border-right: 1px solid var(--muted);
  transform: translateY(-50%) rotate(45deg);
}

/* 自建模板：竖向卡片，阶段自上而下步骤链 */
.tpl-card {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface);
  overflow: hidden;
  transition:
    transform 180ms ease,
    box-shadow 180ms ease,
    border-color 180ms ease;
  animation: tpl-card-in 320ms cubic-bezier(0.22, 1, 0.36, 1) backwards;
}

.tpl-list > .tpl-card:nth-child(2) {
  animation-delay: 40ms;
}

.tpl-list > .tpl-card:nth-child(3) {
  animation-delay: 80ms;
}

.tpl-list > .tpl-card:nth-child(4) {
  animation-delay: 120ms;
}

.tpl-card:hover {
  transform: translateY(-2px);
  border-color: rgba(46, 91, 69, 0.36);
  box-shadow: 0 6px 16px rgba(29, 33, 30, 0.08);
}

.tpl-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--line-soft);
  background: var(--surface-soft);
}

.tpl-card-head .tpl-name {
  flex: 1;
  min-width: 0;
}

.tpl-card-head .tpl-actions {
  flex-direction: column;
  align-items: stretch;
  gap: 6px;
}

.tpl-card-body {
  flex: 1;
  padding: 12px;
}

.tpl-steps {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
}

.tpl-step {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 0;
}

.tpl-step-dot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-2xs);
  font-weight: 600;
}

/* 步骤间竖向连线 */
.tpl-step:not(:last-child)::after {
  content: "";
  position: absolute;
  left: 11px;
  top: 27px;
  bottom: -4px;
  width: 1px;
  background: var(--line);
}

/* 末段为流程终点，用绿色收尾 */
.tpl-step:last-child .tpl-step-dot {
  background: var(--green);
  color: var(--green-ink);
}

.tpl-step-name {
  min-width: 0;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

@keyframes tpl-card-in {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.tpl-name {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}

.tpl-desc {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.tpl-actions {
  display: flex;
  flex: 0 0 auto;
  gap: 8px;
}

@media (prefers-reduced-motion: reduce) {
  .tpl-card {
    animation: none;
    transition: none;
  }

  .tpl-card:hover {
    transform: none;
  }
}

/* 创建列表字段对话框 */
.field-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 4px 2px 2px;
}

.field-form-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.field-form-label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.field-form-label em {
  color: #b4544a;
  font-style: normal;
}

.field-form-hint {
  margin: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.field-type-choice {
  display: flex;
  gap: 4px;
  padding: 3px;
  border-radius: 9px;
  background: var(--surface-soft);
}

.type-choice {
  flex: 1;
  padding: 7px 0;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition:
    background 0.16s ease,
    color 0.16s ease,
    box-shadow 0.16s ease;
}

.type-choice:hover {
  color: var(--ink);
}

.type-choice.active {
  background: var(--surface);
  color: var(--primary);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(46, 91, 69, 0.14);
}

.field-form-inline {
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--surface-soft);
}

.field-dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

/* 模板对话框 */
.tpl-form .field {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 16px;
}

.tpl-form .field > label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.tpl-edit-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.tpl-edit-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--surface-soft);
  cursor: grab;
  transition:
    box-shadow 0.15s ease,
    opacity 0.15s ease;
}

.tpl-edit-row.dragging {
  opacity: 0.45;
}

.tpl-edit-row.drop-target {
  box-shadow: inset 0 2px 0 var(--primary);
}

.drag-handle {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1;
  letter-spacing: -2px;
  cursor: grab;
  user-select: none;
}

.tpl-edit-name {
  flex: 1;
  font-size: var(--fs-xs);
}

.tpl-edit-move {
  display: flex;
  gap: 2px;
}

.tpl-add-select {
  width: 220px;
  margin-right: 10px;
}

.dialog-footer {
  display: flex;
  gap: 10px;
}

.btn-tiny {
  margin-left: auto;
  padding: 3px 9px;
  font-size: var(--fs-xs);
  line-height: 1.3;
  flex-shrink: 0;
}

/* 流转规则：单行紧凑条，两个开关并排 */
.rule-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 28px;
  margin-top: 16px;
  padding: 9px 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}

.rule-bar-label {
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 700;
}

.rule-item {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
}

.rule-text {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.rule-text strong {
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.rule-text em {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-style: normal;
}

/* 年费规则 */
.fee-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px 20px;
}

.fee-field {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.fee-label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.fee-desc {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.fee-card :deep(.el-switch__label) {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

/* 目录导航：中等屏收窄，窄屏改为横向粘性条 */
@media (max-width: 1280px) {
  .settings-layout {
    grid-template-columns: 160px minmax(0, 1fr);
    gap: 16px;
  }

  .toc-link {
    gap: 7px;
    padding: 7px 8px;
  }
}

@media (max-width: 1080px) {
  .settings-layout {
    display: block;
  }

  .settings-toc {
    position: sticky;
    top: 64px;
    z-index: 20;
    margin-bottom: 16px;
    padding: 8px;
    border-radius: 12px;
  }

  .toc-nav {
    flex-direction: row;
    gap: 10px;
    overflow-x: auto;
  }

  .toc-group {
    flex-direction: row;
    align-items: center;
    gap: 4px;
  }

  .toc-group-label {
    display: none;
  }

  .toc-link {
    flex: 0 0 auto;
    white-space: nowrap;
  }

  .toc-foot {
    display: none;
  }
}

@media (max-width: 900px) {
  .fee-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 620px) {
  .seg-tabs {
    width: 100%;
  }

  .seg-tab {
    flex: 0 0 auto;
    padding: 6px 12px;
  }

  .opt-list.two-col {
    columns: 1;
  }

  .opt-row {
    flex-wrap: wrap;
  }

  .opt-name,
  .stage-hint,
  .stage-row .opt-name {
    flex: 1 1 100%;
    max-width: none;
  }

  .opt-usage {
    order: 5;
  }

  .center-list,
  .center-empty {
    margin-left: 8px;
  }

  .orphan-select {
    flex: 1 1 100%;
  }

  .column-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .column-tools {
    width: 100%;
  }

  .column-search {
    flex: 1 1 120px;
    width: auto;
  }
}
</style>
