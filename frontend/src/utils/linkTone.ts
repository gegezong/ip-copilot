import type { LinkTone } from "@/types/system";

export interface ToneChoice {
  value: LinkTone;
  label: string;
}

/** 分类配色预设：与主题色板一致，选中后使用 CSS 变量保证视觉统一 */
export const PRESET_TONES: ToneChoice[] = [
  { value: "green", label: "绿色" },
  { value: "blue", label: "蓝色" },
  { value: "amber", label: "琥珀色" },
  { value: "violet", label: "紫色" },
];

/** 色盘「更多颜色」预设：十六进制 ink 色，底色自动派生浅色 */
export const MORE_TONES: ToneChoice[] = [
  { value: "#2c7488", label: "青色" },
  { value: "#2f8a7a", label: "青绿" },
  { value: "#5e8a3a", label: "草绿" },
  { value: "#a8801a", label: "金黄" },
  { value: "#c8552e", label: "橙红" },
  { value: "#b4544a", label: "砖红" },
  { value: "#b84a7a", label: "玫红" },
  { value: "#9a4a9e", label: "紫红" },
  { value: "#6b5bd2", label: "靛紫" },
  { value: "#4a5bb5", label: "靛蓝" },
  { value: "#5b6b82", label: "灰蓝" },
  { value: "#8a6a4a", label: "棕色" },
];

const PRESET_VARS: Record<string, { soft: string; ink: string }> = {
  green: { soft: "var(--green)", ink: "var(--green-ink)" },
  blue: { soft: "var(--blue)", ink: "var(--blue-ink)" },
  amber: { soft: "var(--amber)", ink: "var(--amber-ink)" },
  violet: { soft: "var(--violet)", ink: "var(--violet-ink)" },
};

export function isHexTone(tone: string): tone is `#${string}` {
  return /^#[0-9a-fA-F]{6}$/.test(tone);
}

function hexToRgb(hex: string): [number, number, number] {
  const value = hex.slice(1);
  return [
    parseInt(value.slice(0, 2), 16),
    parseInt(value.slice(2, 4), 16),
    parseInt(value.slice(4, 6), 16),
  ];
}

/** 前景 ink 色：预设用主题变量，自定义色直接使用所选颜色 */
export function toneInk(tone: string): string {
  const preset = PRESET_VARS[tone];
  if (preset) return preset.ink;
  return isHexTone(tone) ? tone.toLowerCase() : "var(--green-ink)";
}

/** 浅色底：预设用主题变量，自定义色按 86% 白色混合派生 */
export function toneSoft(tone: string): string {
  const preset = PRESET_VARS[tone];
  if (preset) return preset.soft;
  if (!isHexTone(tone)) return "var(--green)";
  const [r, g, b] = hexToRgb(tone);
  const mix = (channel: number) =>
    Math.round(channel + (255 - channel) * 0.86);
  return `rgb(${mix(r)}, ${mix(g)}, ${mix(b)})`;
}

export function toneLabel(tone: string): string {
  return (
    PRESET_TONES.find((item) => item.value === tone)?.label ??
    MORE_TONES.find(
      (item) => item.value.toLowerCase() === tone.toLowerCase(),
    )?.label ??
    (isHexTone(tone) ? "自定义颜色" : "绿色")
  );
}
