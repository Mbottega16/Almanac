import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  DISPLAY_STORAGE_KEY,
  CONTRAST_STORAGE_KEY,
  DYSLEXIA_STORAGE_KEY,
  HIGH_CONTRAST_CLASS,
  HIGH_CONTRAST_ALT_CLASS,
  DYSLEXIA_FONT_CLASS,
  DYSLEXIA_FONT_ALT_CLASS,
  DYSLEXIA_FONT_ALT2_CLASS,
  DEFAULT_DISPLAY_SETTINGS,
  loadDisplaySettings,
  saveDisplaySettings,
  applyDisplayClasses,
  toggleContrast,
  toggleDyslexia,
  initDisplay,
  type DisplaySettings,
} from "./displayTheme.ts";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const cssPath = path.resolve(__dirname, "index.css");
const cssContent = fs.readFileSync(cssPath, "utf-8");

function createMockStorage(initial: Record<string, string> = {}) {
  const store = new Map<string, string>(Object.entries(initial));
  return {
    getItem: (key: string) => store.get(key) ?? null,
    setItem: (key: string, value: string) => {
      store.set(key, String(value));
    },
    removeItem: (key: string) => {
      store.delete(key);
    },
    clear: () => store.clear(),
    get size() {
      return store.size;
    },
    get raw() {
      return Object.fromEntries(store);
    },
  };
}

function createMockElement() {
  const classes = new Set<string>();
  const dataset: Record<string, string> = {};
  return {
    classList: {
      add: (...tokens: string[]) => tokens.forEach((t) => classes.add(t)),
      remove: (...tokens: string[]) => tokens.forEach((t) => classes.delete(t)),
      toggle: (token: string, force?: boolean) => {
        const shouldAdd = force !== undefined ? force : !classes.has(token);
        if (shouldAdd) classes.add(token);
        else classes.delete(token);
        return classes.has(token);
      },
      contains: (token: string) => classes.has(token),
    },
    dataset,
    get className() {
      return Array.from(classes).join(" ");
    },
  };
}

// WCAG relative luminance & contrast ratio calculation helper
function getRelativeLuminance(hex: string): number {
  const cleanHex = hex.replace("#", "");
  const r = parseInt(cleanHex.substring(0, 2), 16) / 255;
  const g = parseInt(cleanHex.substring(2, 4), 16) / 255;
  const b = parseInt(cleanHex.substring(4, 6), 16) / 255;

  const toLinear = (c: number) =>
    c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);

  const rLin = toLinear(r);
  const gLin = toLinear(g);
  const bLin = toLinear(b);

  return 0.2126 * rLin + 0.7152 * gLin + 0.0722 * bLin;
}

function getContrastRatio(hex1: string, hex2: string): number {
  const l1 = getRelativeLuminance(hex1);
  const l2 = getRelativeLuminance(hex2);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

test("loadDisplaySettings returns default when storage is empty", () => {
  const storage = createMockStorage();
  const settings = loadDisplaySettings(storage);
  assert.deepEqual(settings, DEFAULT_DISPLAY_SETTINGS);
  assert.equal(settings.contrast, false);
  assert.equal(settings.dyslexiaFont, false);
});

test("loadDisplaySettings parses valid composite JSON", () => {
  const storage = createMockStorage({
    [DISPLAY_STORAGE_KEY]: JSON.stringify({ contrast: true, dyslexiaFont: true }),
  });
  const settings = loadDisplaySettings(storage);
  assert.equal(settings.contrast, true);
  assert.equal(settings.dyslexiaFont, true);
});

test("loadDisplaySettings handles partial composite JSON", () => {
  const storage = createMockStorage({
    [DISPLAY_STORAGE_KEY]: JSON.stringify({ contrast: true }),
  });
  const settings = loadDisplaySettings(storage);
  assert.equal(settings.contrast, true);
  assert.equal(settings.dyslexiaFont, false);
});

test("loadDisplaySettings falls back to discrete keys", () => {
  const storage = createMockStorage({
    [CONTRAST_STORAGE_KEY]: "true",
    [DYSLEXIA_STORAGE_KEY]: "true",
  });
  const settings = loadDisplaySettings(storage);
  assert.equal(settings.contrast, true);
  assert.equal(settings.dyslexiaFont, true);
});

test("loadDisplaySettings handles corrupt JSON gracefully without throwing", () => {
  const storage = createMockStorage({
    [DISPLAY_STORAGE_KEY]: "{corrupt:json---",
  });
  const settings = loadDisplaySettings(storage);
  assert.deepEqual(settings, DEFAULT_DISPLAY_SETTINGS);
});

test("loadDisplaySettings handles throwing storage gracefully", () => {
  const badStorage = {
    getItem: () => {
      throw new Error("QuotaExceeded / SecurityError");
    },
  };
  const settings = loadDisplaySettings(badStorage);
  assert.deepEqual(settings, DEFAULT_DISPLAY_SETTINGS);
});

test("saveDisplaySettings writes both composite JSON and discrete keys", () => {
  const storage = createMockStorage();
  const settings: DisplaySettings = { contrast: true, dyslexiaFont: false };
  saveDisplaySettings(settings, storage);

  const rawJson = storage.getItem(DISPLAY_STORAGE_KEY);
  assert.ok(rawJson, "Composite JSON key was written");
  assert.deepEqual(JSON.parse(rawJson!), { contrast: true, dyslexiaFont: false });
  assert.equal(storage.getItem(CONTRAST_STORAGE_KEY), "true");
  assert.equal(storage.getItem(DYSLEXIA_STORAGE_KEY), "false");
});

test("saveDisplaySettings handles throwing storage gracefully", () => {
  const badStorage = {
    setItem: () => {
      throw new Error("QuotaExceeded");
    },
  };
  assert.doesNotThrow(() => {
    saveDisplaySettings({ contrast: true, dyslexiaFont: true }, badStorage);
  });
});

test("applyDisplayClasses toggles corresponding classes and dataset attributes on root element", () => {
  const mockEl = createMockElement();

  // Test turning ON
  applyDisplayClasses({ contrast: true, dyslexiaFont: true }, mockEl as any);
  assert.ok(mockEl.classList.contains(HIGH_CONTRAST_CLASS), "Has high-contrast class");
  assert.ok(mockEl.classList.contains(HIGH_CONTRAST_ALT_CLASS), "Has theme-high-contrast class");
  assert.ok(mockEl.classList.contains(DYSLEXIA_FONT_CLASS), "Has dyslexia-font class");
  assert.ok(mockEl.classList.contains(DYSLEXIA_FONT_ALT_CLASS), "Has dyslexic-font class");
  assert.ok(mockEl.classList.contains(DYSLEXIA_FONT_ALT2_CLASS), "Has font-dyslexia class");
  assert.equal(mockEl.dataset.contrast, "high");
  assert.equal(mockEl.dataset.font, "dyslexia");

  // Test turning OFF
  applyDisplayClasses({ contrast: false, dyslexiaFont: false }, mockEl as any);
  assert.ok(!mockEl.classList.contains(HIGH_CONTRAST_CLASS), "Removed high-contrast class");
  assert.ok(!mockEl.classList.contains(HIGH_CONTRAST_ALT_CLASS), "Removed theme-high-contrast class");
  assert.ok(!mockEl.classList.contains(DYSLEXIA_FONT_CLASS), "Removed dyslexia-font class");
  assert.ok(!mockEl.classList.contains(DYSLEXIA_FONT_ALT_CLASS), "Removed dyslexic-font class");
  assert.ok(!mockEl.classList.contains(DYSLEXIA_FONT_ALT2_CLASS), "Removed font-dyslexia class");
  assert.equal(mockEl.dataset.contrast, "");
  assert.equal(mockEl.dataset.font, "");
});

test("applyDisplayClasses handles null element gracefully", () => {
  assert.doesNotThrow(() => {
    applyDisplayClasses({ contrast: true, dyslexiaFont: true }, null);
  });
});

test("toggleContrast and toggleDyslexia toggle settings immutably", () => {
  const initial: DisplaySettings = { contrast: false, dyslexiaFont: false };
  const afterContrast = toggleContrast(initial);
  assert.equal(initial.contrast, false, "Initial remains untouched");
  assert.equal(afterContrast.contrast, true);
  assert.equal(afterContrast.dyslexiaFont, false);

  const afterDyslexia = toggleDyslexia(afterContrast);
  assert.equal(afterDyslexia.contrast, true);
  assert.equal(afterDyslexia.dyslexiaFont, true);
});

test("initDisplay loads stored settings and applies classes in one step", () => {
  const storage = createMockStorage({
    [DISPLAY_STORAGE_KEY]: JSON.stringify({ contrast: true, dyslexiaFont: true }),
  });
  const mockEl = createMockElement();
  const settings = initDisplay(storage, mockEl as any);

  assert.equal(settings.contrast, true);
  assert.equal(settings.dyslexiaFont, true);
  assert.ok(mockEl.classList.contains(HIGH_CONTRAST_CLASS));
  assert.ok(mockEl.classList.contains(DYSLEXIA_FONT_CLASS));
});

test("WCAG AAA high contrast color tokens meet 7.0:1 contrast requirement against white", () => {
  const white = "#ffffff";
  const tokens = {
    "--ink": "#000000",
    "--muted": "#222222",
    "--line": "#000000",
    "--accent": "#0000b0",
    "--free": "#004f24",
    "--paid": "#703000",
    "--freemium": "#2d1f9e",
    "--udl-engagement": "#8a0018",
    "--udl-representation": "#003880",
    "--udl-action_expression": "#004f24",
  };

  for (const [tokenName, hex] of Object.entries(tokens)) {
    const ratio = getContrastRatio(hex, white);
    assert.ok(
      ratio >= 7.0,
      `Token ${tokenName} (${hex}) contrast ratio against white is ${ratio.toFixed(2)}:1, which must be >= 7.0:1 for WCAG AAA`
    );
  }
});

test("index.css defines OpenDyslexic @font-face and typography rules", () => {
  assert.ok(cssContent.includes('@font-face'), "Stylesheet must include @font-face");
  assert.ok(cssContent.includes('font-family: "OpenDyslexic"'), "Defines OpenDyslexic @font-face");
  assert.ok(cssContent.includes("--font-dyslexia:"), "Defines --font-dyslexia custom property");
  assert.ok(cssContent.includes("html.dyslexia-font"), "Styles html.dyslexia-font selector");
  assert.ok(cssContent.includes("letter-spacing:"), "Configures letter-spacing for dyslexia readability");
  assert.ok(cssContent.includes("line-height:"), "Configures line-height for dyslexia readability");
});

test("index.css defines WCAG AAA High Contrast theme rules and overrides", () => {
  assert.ok(cssContent.includes("html.high-contrast"), "Styles html.high-contrast selector");
  assert.ok(cssContent.includes(":root.high-contrast"), "Styles :root.high-contrast selector");
  assert.ok(cssContent.includes("--accent: #0000b0"), "Defines AAA high-contrast accent token");
  assert.ok(cssContent.includes("--free: #004f24"), "Defines AAA high-contrast free token");
  assert.ok(cssContent.includes("--paid: #703000"), "Defines AAA high-contrast paid token");
  assert.ok(cssContent.includes("--freemium: #2d1f9e"), "Defines AAA high-contrast freemium token");
  assert.ok(cssContent.includes("--udl-engagement: #8a0018"), "Defines AAA high-contrast engagement token");
  assert.ok(cssContent.includes("--udl-representation: #003880"), "Defines AAA high-contrast representation token");
  assert.ok(cssContent.includes("--udl-action_expression: #004f24"), "Defines AAA high-contrast action_expression token");
  assert.ok(
    cssContent.includes(".almanac-shell") && cssContent.includes("html.high-contrast .almanac-shell"),
    "Explicitly overrides .almanac-shell tokens in high contrast mode"
  );
});
