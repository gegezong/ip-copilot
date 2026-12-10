<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    :stroke-width="strokeWidth"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path v-for="(path, index) in paths" :key="index" :d="path" />
  </svg>
</template>

<script setup lang="ts">
import { computed } from "vue";

const props = withDefaults(
  defineProps<{
    name: string;
    size?: number | string;
    strokeWidth?: number;
  }>(),
  { size: 18, strokeWidth: 1.7 },
);

const ICONS: Record<string, string[]> = {
  overview: ["M3 3h7v7H3z", "M14 3h7v7h-7z", "M3 14h7v7H3z", "M14 14h7v7h-7z"],
  cases: [
    "M7 3h7l4 4v14H7z",
    "M14 3v5h5",
    "M10 12h5",
    "M10 16h5",
  ],
  workflow: [
    "M4 5h6v5H4z",
    "M14 14h6v5h-6z",
    "M7 10v4a2 2 0 0 0 2 2h5",
  ],
  calendar: [
    "M4 5h16v15H4z",
    "M4 9h16",
    "M8 3v4",
    "M16 3v4",
  ],
  team: [
    "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z",
    "M2.5 20a6.5 6.5 0 0 1 13 0",
    "M17 4.5a3 3 0 0 1 0 5.8",
    "M18 14a5.5 5.5 0 0 1 3.5 5",
  ],
  sparkle: [
    "M12 3l1.7 4.6L18 9.3l-4.3 1.7L12 15.6l-1.7-4.6L6 9.3l4.3-1.7z",
    "M18.5 15.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z",
  ],
  review: [
    "M4 4h16v16H4z",
    "M8 12l2.5 2.5L16 9",
  ],
  search: [
    "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z",
    "M21 21l-4.3-4.3",
  ],
  bell: [
    "M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9z",
    "M10 21a2 2 0 0 0 4 0",
  ],
  "arrow-right": ["M5 12h14", "M13 6l6 6-6 6"],
  "arrow-up-right": ["M7 17L17 7", "M8 7h9v9"],
  "chevron-down": ["M6 9l6 6 6-6"],
  "chevron-left": ["M15 5l-7 7 7 7"],
  "chevron-right": ["M9 5l7 7-7 7"],
  plus: ["M12 5v14", "M5 12h14"],
  filter: ["M3 5h18", "M7 12h10", "M10 19h4"],
  menu: ["M4 6h16", "M4 12h16", "M4 18h16"],
  back: ["M19 12H5", "M11 6l-6 6 6 6"],
  doc: ["M7 3h7l4 4v14H7z", "M14 3v5h5", "M10 13h5", "M10 17h5"],
  clock: ["M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z", "M12 7v5l3 2"],
  check: ["M5 12l4 4L19 6"],
  panel: [
    "M4.1 4.6h15.8a2 2 0 0 1 2 2v10.8a2 2 0 0 1-2 2H4.1a2 2 0 0 1-2-2V6.6a2 2 0 0 1 2-2z",
    "M8.9 4.6v14.8",
  ],
  checkbox: [
    "M5 4h14a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z",
    "M8.5 12l2.5 2.5L15.8 9.3",
  ],
  close: ["M6 6l12 12", "M18 6L6 18"],
  download: ["M12 3v12", "M7 10l5 5 5-5", "M4 20h16"],
  upload: ["M12 16V4", "M7 9l5-5 5 5", "M4 20h16"],
  leaf: ["M5 19c0-8 5-14 14-14 0 9-6 14-14 14z", "M5 19c3-5 6-8 11-10"],
  folder: ["M3 6h6l2 2h10v11H3z"],
  user: ["M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z", "M4 21a8 8 0 0 1 16 0"],
  note: ["M5 4h14v16H5z", "M9 9h6", "M9 13h6", "M9 17h4"],
  grid: ["M4 4h6v6H4z", "M14 4h6v6h-6z", "M4 14h6v6H4z", "M14 14h6v6h-6z"],
  list: ["M4 6h16", "M4 12h16", "M4 18h16"],
  eye: [
    "M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6z",
    "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  ],
  trash: [
    "M4 7h16",
    "M10 11v6",
    "M14 11v6",
    "M6 7l1 13a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-13",
    "M9 7V4h6v3",
  ],
  pencil: [
    "M4 20h4l10.5-10.5a2.1 2.1 0 0 0-3-3L5 17v3z",
    "M15.5 6.5l3 3",
    "M11 13l2 2",
  ],
  settings: [
    "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    "M19.1 12a7.1 7.1 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7.3 7.3 0 0 0-2-1.2L14.2 3H9.8l-.4 2.6a7.3 7.3 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6a7.1 7.1 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a7.3 7.3 0 0 0 2 1.2l.4 2.6h4.4l.4-2.6a7.3 7.3 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2z",
  ],
};

const paths = computed(() => ICONS[props.name] ?? ICONS.doc);
</script>
