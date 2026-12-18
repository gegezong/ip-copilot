<template>
  <span class="tag" :class="`tag-${tone}`">{{ label }}</span>
</template>

<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{ status: string }>();

const TONES: Record<string, string> = {
  撰写中: "beige",
  审核中: "violet",
  待提交: "cyan",
  提交跟进: "blue",
  待答复: "violet",
  已授权: "green",
  已驳回: "red",
  已失效: "gray",
  申请中: "blue",
  已受理: "cyan",
  公开: "blue",
  实质审查: "violet",
  授权: "green",
  驳回: "red",
  视为撤回: "beige",
  主动撤回: "beige",
  放弃: "gray",
  未缴年费终止: "gray",
  期限届满终止: "gray",
  无效: "red",
  有效: "green",
  失效: "gray",
  被驳回: "red",
  未提交: "beige",
  待核实: "beige",
  待处理: "beige",
  处理中: "blue",
  已完成: "green",
  待复核: "violet",
  通过复核: "green",
  退回修改: "red",
  待定: "gray",
};

const tone = computed(() => TONES[props.status] ?? "gray");
const label = computed(() => props.status || "待定");
</script>
