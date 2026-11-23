/**
 * Display Theme & Typography Accessibility Service.
 * Manages WCAG AAA High Contrast mode and Dyslexia-Friendly typography.
 * Persists user preferences in localStorage and applies classes to document.documentElement.
 */

export const DISPLAY_STORAGE_KEY = "almanac.display";
export const CONTRAST_STORAGE_KEY = "almanac.high-contrast";
export const DYSLEXIA_STORAGE_KEY = "almanac.dyslexia-font";

export const HIGH_CONTRAST_CLASS = "high-contrast";
export const HIGH_CONTRAST_ALT_CLASS = "theme-high-contrast";
export const DYSLEXIA_FONT_CLASS = "dyslexia-font";
export const DYSLEXIA_FONT_ALT_CLASS = "dyslexic-font";
export const DYSLEXIA_FONT_ALT2_CLASS = "font-dyslexia";

export interface DisplaySettings {
  contrast: boolean;
  dyslexiaFont: boolean;
}

export const DEFAULT_DISPLAY_SETTINGS: DisplaySettings = {
  contrast: false,
  dyslexiaFont: false,
};

/**
 * Loads display settings from localStorage or fallback storage.
 * Reads either composite JSON or discrete toggle flags.
 * Resilient against missing, invalid, or throwing storage.
 */
export function loadDisplaySettings(
  storage?: Pick<Storage, "getItem">
): DisplaySettings {
  try {
    const s =
      storage ?? (typeof localStorage !== "undefined" ? localStorage : undefined);
    if (!s) return { ...DEFAULT_DISPLAY_SETTINGS };

    const raw = s.getItem(DISPLAY_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (typeof parsed === "object" && parsed !== null) {
        return {
          contrast: Boolean(parsed.contrast),
          dyslexiaFont: Boolean(parsed.dyslexiaFont ?? parsed.dyslexia),
        };
      }
    }

    // Fall back to discrete keys
    const contrastVal =
      s.getItem(CONTRAST_STORAGE_KEY) ?? s.getItem("high-contrast");
    const dyslexiaVal =
      s.getItem(DYSLEXIA_STORAGE_KEY) ?? s.getItem("dyslexia-font");

    return {
      contrast: contrastVal === "true" || contrastVal === "1",
      dyslexiaFont: dyslexiaVal === "true" || dyslexiaVal === "1",
    };
  } catch {
    return { ...DEFAULT_DISPLAY_SETTINGS };
  }
}

/**
 * Persists display settings to localStorage.
 * Updates both composite JSON and discrete flags for interoperability.
 */
export function saveDisplaySettings(
  settings: DisplaySettings,
  storage?: Pick<Storage, "setItem">
): void {
  try {
    const s =
      storage ?? (typeof localStorage !== "undefined" ? localStorage : undefined);
    if (!s) return;

    s.setItem(DISPLAY_STORAGE_KEY, JSON.stringify(settings));
    s.setItem(CONTRAST_STORAGE_KEY, String(settings.contrast));
    s.setItem(DYSLEXIA_STORAGE_KEY, String(settings.dyslexiaFont));
  } catch {
    // Quota exceeded, blocked or throwing storage
  }
}

/**
 * Applies or removes corresponding CSS classes and data attributes on document.documentElement.
 */
export function applyDisplayClasses(
  settings: DisplaySettings,
  rootElement?: HTMLElement | null
): void {
  const root =
    rootElement ??
    (typeof document !== "undefined" ? document.documentElement : null);
  if (!root) return;

  // Apply corresponding classes to document.documentElement
  root.classList.toggle(HIGH_CONTRAST_CLASS, settings.contrast);
  root.classList.toggle(HIGH_CONTRAST_ALT_CLASS, settings.contrast);

  root.classList.toggle(DYSLEXIA_FONT_CLASS, settings.dyslexiaFont);
  root.classList.toggle(DYSLEXIA_FONT_ALT_CLASS, settings.dyslexiaFont);
  root.classList.toggle(DYSLEXIA_FONT_ALT2_CLASS, settings.dyslexiaFont);

  // Maintain data attributes for backward compatibility with existing styles
  root.dataset.contrast = settings.contrast ? "high" : "";
  root.dataset.font = settings.dyslexiaFont ? "dyslexia" : "";
}

/**
 * Inverts the high contrast toggle state immutably.
 */
export function toggleContrast(settings: DisplaySettings): DisplaySettings {
  return { ...settings, contrast: !settings.contrast };
}

/**
 * Inverts the dyslexia font toggle state immutably.
 */
export function toggleDyslexia(settings: DisplaySettings): DisplaySettings {
  return { ...settings, dyslexiaFont: !settings.dyslexiaFont };
}

/**
 * Initializes display settings on app startup, reading from storage and applying to DOM.
 */
export function initDisplay(
  storage?: Pick<Storage, "getItem">,
  rootElement?: HTMLElement | null
): DisplaySettings {
  const settings = loadDisplaySettings(storage);
  applyDisplayClasses(settings, rootElement);
  return settings;
}
