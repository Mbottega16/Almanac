import { registerHooks } from "node:module";
import fs from "node:fs";

registerHooks({
  resolve(specifier, context, nextResolve) {
    if (
      (specifier.startsWith("./") || specifier.startsWith("../")) &&
      !pathHasExtension(specifier)
    ) {
      for (const ext of [".ts", ".tsx", ".js", "/index.ts"]) {
        try {
          const testUrl = new URL(specifier + ext, context.parentURL);
          if (fs.existsSync(testUrl)) {
            return nextResolve(specifier + ext, context);
          }
        } catch {
          // ignore
        }
      }
    }
    return nextResolve(specifier, context);
  },
  load(url, context, nextLoad) {
    if (url.endsWith(".tsx")) {
      return nextLoad(url, { ...context, format: "module-typescript" });
    }
    return nextLoad(url, context);
  },
});

function pathHasExtension(p) {
  const lastSlash = p.lastIndexOf("/");
  const file = lastSlash >= 0 ? p.slice(lastSlash + 1) : p;
  return file.includes(".");
}
